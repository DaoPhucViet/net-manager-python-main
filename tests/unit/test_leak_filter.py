"""Unit tests for the no-leak filter (task 8.9, Req 13.3).

These tests exercise the structural ``assert_no_leak`` guard and verify
that ``RealtimeServer.emit_to_machine`` / ``emit_to_customer`` route every
outbound payload through it.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List

import pytest

from server.app.socket.leak_filter import (
    ALLOWED_BANGGIA_FIELDS_PER_EVENT,
    BANGGIA_COLUMNS,
    LeakError,
    PRICE_SHAPED_FIELDS,
    assert_no_leak,
)
from server.app.socket.server import RealtimeServer


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class _RecordingSio:
    """Minimal stand-in capturing every ``emit`` call."""

    def __init__(self) -> None:
        self.emits: List[Dict[str, Any]] = []

    def attach(self, app: Any) -> None:  # pragma: no cover - trivial
        pass

    def register_namespace(self, ns: Any) -> None:  # pragma: no cover - trivial
        pass

    async def enter_room(self, sid: str, room: str, namespace: str) -> None:
        pass

    async def leave_room(self, sid: str, room: str, namespace: str) -> None:
        pass

    async def emit(
        self,
        event: str,
        data: Any = None,
        *,
        room: Any = None,
        namespace: str = "/",
    ) -> None:
        self.emits.append(
            {"event": event, "data": data, "room": room, "namespace": namespace}
        )


def _make_server() -> tuple[RealtimeServer, _RecordingSio]:
    sio = _RecordingSio()
    rt = RealtimeServer(host="0.0.0.0", port=9999, sio=sio, app=object())
    return rt, sio


# ---------------------------------------------------------------------------
# assert_no_leak — pure function tests
# ---------------------------------------------------------------------------
class TestAssertNoLeakPure:
    def test_none_payload_passes(self) -> None:
        assert_no_leak("notification", None)

    def test_empty_dict_passes(self) -> None:
        assert_no_leak("notification", {})

    def test_login_response_with_dongiagio_is_allowed(self) -> None:
        assert_no_leak(
            "login_response",
            {
                "ok": True,
                "maphien": 1,
                "dongiagio": 6000,
                "sodu": 50000,
                "hoten": "Nguyen",
            },
        )

    def test_playtime_update_with_remaining_balance_is_allowed(self) -> None:
        assert_no_leak(
            "playtime_update",
            {
                "maphien": 1,
                "elapsed_minutes": 12,
                "remaining_balance": 35000,
            },
        )

    @pytest.mark.parametrize(
        "field",
        sorted(BANGGIA_COLUMNS - {"dongiagio"}),
    )
    def test_login_response_rejects_other_banggia_columns(self, field: str) -> None:
        with pytest.raises(LeakError) as excinfo:
            assert_no_leak("login_response", {"ok": True, field: "x"})
        assert field in str(excinfo.value)

    def test_playtime_update_rejects_dongiagio(self) -> None:
        # ``dongiagio`` is allowed *only* in ``login_response`` — leaking
        # the rate inside a per-tick payload is exactly the misuse the
        # guard exists to prevent.
        with pytest.raises(LeakError):
            assert_no_leak(
                "playtime_update",
                {"maphien": 1, "remaining_balance": 1000, "dongiagio": 6000},
            )

    def test_notification_rejects_any_banggia_column(self) -> None:
        with pytest.raises(LeakError):
            assert_no_leak("notification", {"title": "x", "dongiagio": 6000})

    def test_balance_update_rejects_dongiagio(self) -> None:
        with pytest.raises(LeakError):
            assert_no_leak(
                "balance_update",
                {"makhachhang": 1, "new_sodu": 10, "dongiagio": 6000},
            )

    def test_case_insensitive_keys(self) -> None:
        # Using upper-case column name (as it appears in SQL) must not
        # bypass the guard.
        with pytest.raises(LeakError):
            assert_no_leak("notification", {"DONGIAGIO": 6000})

    def test_nested_dict_is_walked(self) -> None:
        with pytest.raises(LeakError):
            assert_no_leak(
                "notification",
                {"meta": {"price": {"dongiagio": 6000}}},
            )

    def test_list_of_dicts_is_walked(self) -> None:
        with pytest.raises(LeakError):
            assert_no_leak(
                "notification",
                {"items": [{"name": "a"}, {"loaimay": "VIP"}]},
            )

    def test_unknown_event_treated_as_no_allowlist(self) -> None:
        # An event we have not catalogued has no allowed price fields —
        # safer default is to reject any price-shaped key.
        with pytest.raises(LeakError):
            assert_no_leak("brand_new_event", {"dongiagio": 1})

    def test_remaining_balance_outside_playtime_update_is_rejected(self) -> None:
        with pytest.raises(LeakError):
            assert_no_leak(
                "balance_update",
                {"makhachhang": 1, "remaining_balance": 50},
            )

    def test_scalar_payload_passes(self) -> None:
        # A bare string cannot leak BANGGIA rows; the guard accepts it.
        assert_no_leak("notification", "hello")
        assert_no_leak("notification", 42)


# ---------------------------------------------------------------------------
# RealtimeServer integration: emits route through the guard
# ---------------------------------------------------------------------------
class TestRealtimeServerGuard:
    def test_emit_to_machine_allows_clean_payload(self) -> None:
        rt, sio = _make_server()
        asyncio.run(
            rt.emit_to_machine(
                1,
                "playtime_update",
                {"maphien": 1, "elapsed_minutes": 5, "remaining_balance": 10000},
            )
        )
        assert len(sio.emits) == 1
        assert sio.emits[0]["event"] == "playtime_update"

    def test_emit_to_machine_blocks_banggia_leak(self) -> None:
        rt, sio = _make_server()
        with pytest.raises(LeakError):
            asyncio.run(
                rt.emit_to_machine(
                    1,
                    "notification",
                    {"title": "x", "dongiagio": 6000},
                )
            )
        # Crucially, nothing was emitted.
        assert sio.emits == []

    def test_emit_to_customer_allows_login_response_dongiagio(self) -> None:
        rt, sio = _make_server()
        asyncio.run(
            rt.emit_to_customer(
                1,
                "login_response",
                {"ok": True, "maphien": 1, "dongiagio": 6000, "sodu": 50000},
            )
        )
        assert len(sio.emits) == 1
        assert sio.emits[0]["data"]["dongiagio"] == 6000

    def test_emit_to_customer_blocks_banggia_leak(self) -> None:
        rt, sio = _make_server()
        with pytest.raises(LeakError):
            asyncio.run(
                rt.emit_to_customer(
                    1,
                    "balance_update",
                    {"makhachhang": 1, "new_sodu": 1, "dongiagio": 6000},
                )
            )
        assert sio.emits == []

    def test_emit_to_operators_does_not_apply_guard(self) -> None:
        # Operators legitimately receive BANGGIA-shaped payloads — the
        # guard must NOT touch the operator namespace.
        rt, sio = _make_server()
        asyncio.run(
            rt.emit_to_operators(
                "machine_status",
                {"mamay": 1, "dongiagio": 6000, "loaimay": "VIP"},
            )
        )
        assert len(sio.emits) == 1
        assert sio.emits[0]["namespace"] == RealtimeServer.OPERATOR_NAMESPACE


# ---------------------------------------------------------------------------
# Catalogue invariants
# ---------------------------------------------------------------------------
class TestCatalogueInvariants:
    def test_allowlist_keys_are_subset_of_price_shaped_fields(self) -> None:
        for event, allowed in ALLOWED_BANGGIA_FIELDS_PER_EVENT.items():
            assert allowed.issubset(PRICE_SHAPED_FIELDS), (
                f"{event} allow-list contains unknown field"
            )

    def test_dongiagio_is_only_allowed_in_login_response(self) -> None:
        events_allowing_dongiagio = {
            event
            for event, allowed in ALLOWED_BANGGIA_FIELDS_PER_EVENT.items()
            if "dongiagio" in allowed
        }
        assert events_allowing_dongiagio == {"login_response"}

    def test_remaining_balance_is_only_allowed_in_playtime_update(self) -> None:
        events_allowing_rb = {
            event
            for event, allowed in ALLOWED_BANGGIA_FIELDS_PER_EVENT.items()
            if "remaining_balance" in allowed
        }
        assert events_allowing_rb == {"playtime_update"}
