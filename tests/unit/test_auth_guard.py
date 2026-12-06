"""Unit tests for ``server.app.controllers.auth_guard``.

Covers Requirement 13.5: management pages may only render when the supplied
``auth_state`` represents a valid operator session.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

import importlib.util
import sys
from pathlib import Path

import pytest

# Importing ``server.app.controllers`` would execute its ``__init__.py`` which
# pulls every page controller into scope (transitively importing PyQt6). The
# guard module is a pure function with no Qt dependency, so we load it
# directly from its file path to keep these tests Qt-free.
_GUARD_PATH = (
    Path(__file__).resolve().parents[2]
    / "server"
    / "app"
    / "controllers"
    / "auth_guard.py"
)
_spec = importlib.util.spec_from_file_location("_auth_guard_under_test", _GUARD_PATH)
assert _spec is not None and _spec.loader is not None
_auth_guard = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _auth_guard
_spec.loader.exec_module(_auth_guard)
guard = _auth_guard.guard


# ---------------------------------------------------------------------------
# Authenticated cases
# ---------------------------------------------------------------------------


class TestAuthenticated:
    def test_dict_with_operator_id(self) -> None:
        assert guard("machines", {"operator_id": 7}) == "authenticated"

    def test_dict_with_manv(self) -> None:
        # QLQG schema uses MANV for nhân viên identifier.
        assert guard("customers", {"MANV": 42, "name": "Alice"}) == "authenticated"

    def test_dict_with_ma_nhan_vien(self) -> None:
        assert guard("revenue", {"ma_nhan_vien": 1}) == "authenticated"

    def test_dict_with_plain_id(self) -> None:
        assert guard("sessions", {"id": 99}) == "authenticated"

    def test_dataclass_with_operator_id(self) -> None:
        @dataclass
        class OperatorAuth:
            operator_id: int
            name: str

        assert guard("services", OperatorAuth(operator_id=3, name="Bob")) == "authenticated"

    def test_simple_namespace(self) -> None:
        ns = SimpleNamespace(operator_id=11, role="admin")
        assert guard("activity", ns) == "authenticated"

    def test_string_operator_id(self) -> None:
        # Some deployments may use UUIDs / login names as the identifier.
        assert guard("machines", {"operator_id": "op-001"}) == "authenticated"

    def test_field_priority_prefers_specific(self) -> None:
        # ``operator_id`` wins over an ambiguous ``id`` collision.
        state = {"operator_id": 5, "id": 0}
        assert guard("machines", state) == "authenticated"


# ---------------------------------------------------------------------------
# Unauthenticated cases
# ---------------------------------------------------------------------------


class TestUnauthenticated:
    def test_none(self) -> None:
        assert guard("machines", None) == "unauthenticated"

    def test_empty_dict(self) -> None:
        assert guard("machines", {}) == "unauthenticated"

    def test_dict_missing_operator_id(self) -> None:
        assert guard("machines", {"name": "Alice"}) == "unauthenticated"

    def test_dict_with_none_operator_id(self) -> None:
        assert guard("machines", {"operator_id": None}) == "unauthenticated"

    def test_dict_with_empty_string_operator_id(self) -> None:
        assert guard("machines", {"operator_id": ""}) == "unauthenticated"

    def test_dict_with_whitespace_operator_id(self) -> None:
        assert guard("machines", {"operator_id": "   "}) == "unauthenticated"

    def test_dict_with_zero_operator_id(self) -> None:
        # Operator ids are 1-based in QLQG; treat 0 as missing.
        assert guard("machines", {"operator_id": 0}) == "unauthenticated"

    def test_dict_with_bool_true_is_rejected(self) -> None:
        # ``True`` must not masquerade as an operator id.
        assert guard("machines", {"operator_id": True}) == "unauthenticated"

    def test_dataclass_with_none_operator_id(self) -> None:
        @dataclass
        class OperatorAuth:
            operator_id: int | None

        assert guard("machines", OperatorAuth(operator_id=None)) == "unauthenticated"

    def test_dataclass_without_operator_field(self) -> None:
        @dataclass
        class Stranger:
            name: str

        assert guard("machines", Stranger(name="x")) == "unauthenticated"

    def test_simple_namespace_without_operator_id(self) -> None:
        assert guard("machines", SimpleNamespace(role="admin")) == "unauthenticated"

    def test_falsy_string_auth_state(self) -> None:
        # The auth_state itself being falsy short-circuits to unauthenticated.
        assert guard("machines", "") == "unauthenticated"

    def test_falsy_zero_auth_state(self) -> None:
        assert guard("machines", 0) == "unauthenticated"


# ---------------------------------------------------------------------------
# Page argument behaviour
# ---------------------------------------------------------------------------


class TestPageArgument:
    @pytest.mark.parametrize(
        "page",
        [
            "machines",
            "customers",
            "sessions",
            "revenue",
            "activity",
            "services",
            "configuration",
            "analytics",
            "",  # empty string is informational, must not affect the verdict
            "unknown-page",
        ],
    )
    def test_page_is_informational_and_does_not_change_authenticated_result(
        self, page: str
    ) -> None:
        assert guard(page, {"operator_id": 1}) == "authenticated"

    @pytest.mark.parametrize(
        "page",
        ["machines", "customers", "", "unknown-page"],
    )
    def test_page_is_informational_and_does_not_change_unauthenticated_result(
        self, page: str
    ) -> None:
        assert guard(page, None) == "unauthenticated"


# ---------------------------------------------------------------------------
# Return type contract
# ---------------------------------------------------------------------------


class TestReturnContract:
    def test_returns_only_one_of_two_literals(self) -> None:
        for state in [None, {}, {"operator_id": 1}, {"operator_id": None}]:
            assert guard("machines", state) in {"authenticated", "unauthenticated"}
