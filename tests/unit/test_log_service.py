"""Unit tests for :class:`server.app.services.log_service.LogService`.

Validates:

* Actor validation - missing ``type``/``id``/``name``, unknown actor type,
  empty name, wrong type for ``id``.
* JSON payload structure - ``NOIDUNG`` is a JSON document with
  ``{"actor": {...}, "details": {...}}`` and round-trips through
  ``json.loads``.
* Forwarding to the repository - ``HANHDONG``, ``DOITUONG``, ``MADOITUONG``
  and ``THOIGIAN`` are passed through unchanged; ``THOIGIAN`` is a UTC-aware
  ``datetime``.

Requirements: 10.1, 10.2.
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, List, Mapping, Optional, Tuple

import pytest

from server.app.services.log_service import LogService


pytestmark = pytest.mark.unit


class _FakeNhatkyHethongRepo:
    """Records every ``insert`` call and returns scripted ids."""

    def __init__(self, return_ids: Optional[List[int]] = None) -> None:
        self._ids = list(return_ids or [1])
        self.calls: List[dict[str, Any]] = []

    async def insert(
        self,
        hanhdong: str,
        doituong: Optional[str],
        madoituong: Optional[int],
        thoigian: datetime,
        noidung: Optional[str],
    ) -> Optional[int]:
        self.calls.append(
            {
                "hanhdong": hanhdong,
                "doituong": doituong,
                "madoituong": madoituong,
                "thoigian": thoigian,
                "noidung": noidung,
            }
        )
        if not self._ids:
            return None
        return self._ids.pop(0)


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------


class TestAppendHappyPath:
    def test_append_writes_action_target_and_returns_id(self) -> None:
        repo = _FakeNhatkyHethongRepo([42])
        service = LogService(repo)

        new_id = _run(
            service.append(
                action="SESSION_START",
                target_type="PHIENCHOI",
                target_id=7,
                actor={"type": "CUSTOMER", "id": 12, "name": "Nguyen Van A"},
                details={"mamay": 3, "dongiagio": "10000"},
            )
        )

        assert new_id == 42
        assert len(repo.calls) == 1
        call = repo.calls[0]
        assert call["hanhdong"] == "SESSION_START"
        assert call["doituong"] == "PHIENCHOI"
        assert call["madoituong"] == 7

    def test_noidung_is_json_with_actor_and_details(self) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        _run(
            service.append(
                action="DEPOSIT",
                target_type="KHACHHANG",
                target_id=12,
                actor={"type": "OPERATOR", "id": 1, "name": "Admin"},
                details={"amount": 50000, "method": "cash"},
            )
        )

        payload = json.loads(repo.calls[0]["noidung"])
        assert payload == {
            "actor": {"type": "OPERATOR", "id": 1, "name": "Admin"},
            "details": {"amount": 50000, "method": "cash"},
        }

    def test_details_default_to_empty_object(self) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        _run(
            service.append(
                action="CONNECTION_REJECTED",
                target_type="REALTIME_CHANNEL",
                target_id=None,
                actor={"type": "SYSTEM", "id": None, "name": "rt-server"},
            )
        )

        payload = json.loads(repo.calls[0]["noidung"])
        assert payload["actor"] == {
            "type": "SYSTEM",
            "id": None,
            "name": "rt-server",
        }
        assert payload["details"] == {}

    def test_thoigian_is_utc_datetime(self) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        before = datetime.now(timezone.utc)
        _run(
            service.append(
                action="SESSION_END",
                target_type="PHIENCHOI",
                target_id=99,
                actor={"type": "SYSTEM", "id": None, "name": "billing"},
            )
        )
        after = datetime.now(timezone.utc)

        thoigian = repo.calls[0]["thoigian"]
        assert isinstance(thoigian, datetime)
        assert thoigian.tzinfo is not None
        assert before <= thoigian <= after

    def test_target_type_and_id_may_be_none(self) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        _run(
            service.append(
                action="STARTUP",
                target_type=None,
                target_id=None,
                actor={"type": "SYSTEM", "id": None, "name": "server"},
            )
        )

        call = repo.calls[0]
        assert call["doituong"] is None
        assert call["madoituong"] is None


# ---------------------------------------------------------------------------
# Validation - actor
# ---------------------------------------------------------------------------


class TestActorValidation:
    @pytest.mark.parametrize(
        "missing_field",
        ["type", "id", "name"],
    )
    def test_missing_actor_field_raises_value_error(self, missing_field: str) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)
        actor = {"type": "OPERATOR", "id": 1, "name": "Admin"}
        actor.pop(missing_field)

        with pytest.raises(ValueError, match=missing_field):
            _run(
                service.append(
                    action="X",
                    target_type=None,
                    target_id=None,
                    actor=actor,
                )
            )
        assert repo.calls == []

    def test_unknown_actor_type_raises(self) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        with pytest.raises(ValueError, match="actor.type"):
            _run(
                service.append(
                    action="X",
                    target_type=None,
                    target_id=None,
                    actor={"type": "ROOT", "id": 1, "name": "x"},
                )
            )

    def test_empty_actor_name_raises(self) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        with pytest.raises(ValueError, match="actor.name"):
            _run(
                service.append(
                    action="X",
                    target_type=None,
                    target_id=None,
                    actor={"type": "OPERATOR", "id": 1, "name": "  "},
                )
            )

    def test_actor_id_wrong_type_raises(self) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        with pytest.raises(ValueError, match="actor.id"):
            _run(
                service.append(
                    action="X",
                    target_type=None,
                    target_id=None,
                    actor={"type": "OPERATOR", "id": "1", "name": "Admin"},
                )
            )

    @pytest.mark.parametrize("actor_type", ["OPERATOR", "CUSTOMER"])
    def test_operator_and_customer_require_id(self, actor_type: str) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        with pytest.raises(ValueError, match="actor.id is required"):
            _run(
                service.append(
                    action="X",
                    target_type=None,
                    target_id=None,
                    actor={"type": actor_type, "id": None, "name": "Anon"},
                )
            )

    def test_system_actor_may_have_none_id(self) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        _run(
            service.append(
                action="X",
                target_type=None,
                target_id=None,
                actor={"type": "SYSTEM", "id": None, "name": "server"},
            )
        )
        assert len(repo.calls) == 1

    def test_actor_must_be_mapping(self) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        with pytest.raises(ValueError, match="actor"):
            _run(
                service.append(
                    action="X",
                    target_type=None,
                    target_id=None,
                    actor=("OPERATOR", 1, "Admin"),  # type: ignore[arg-type]
                )
            )


# ---------------------------------------------------------------------------
# Validation - action and details
# ---------------------------------------------------------------------------


class TestOtherValidation:
    @pytest.mark.parametrize("bad_action", ["", "   "])
    def test_empty_action_rejected(self, bad_action: str) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        with pytest.raises(ValueError, match="action"):
            _run(
                service.append(
                    action=bad_action,
                    target_type=None,
                    target_id=None,
                    actor={"type": "SYSTEM", "id": None, "name": "x"},
                )
            )

    def test_details_must_be_mapping_when_provided(self) -> None:
        repo = _FakeNhatkyHethongRepo()
        service = LogService(repo)

        with pytest.raises(ValueError, match="details"):
            _run(
                service.append(
                    action="X",
                    target_type=None,
                    target_id=None,
                    actor={"type": "SYSTEM", "id": None, "name": "x"},
                    details=["not", "a", "mapping"],  # type: ignore[arg-type]
                )
            )
