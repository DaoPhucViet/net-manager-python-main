"""Unit tests for ``server.app.services.notification_service.NotificationService``
(task 8.4).

The service is exercised against a :class:`FakeRealtimeServer` so the tests
stay free of network and Socket.IO machinery. They cover the two contracts
called out in the task:

* ``push(machines, title, body, severity)`` emits one ``notification`` per
  online machine in the target set and to none outside it.
* ``push_balance_update(makhachhang, new_sodu)`` emits exactly one
  ``balance_update`` per call into the customer fan-out room.
"""
from __future__ import annotations

import asyncio
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Set

import pytest

from server.app.services.notification_service import NotificationService


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class FakeRealtimeServer:
    """Records emit calls and tracks which machines are 'online'."""

    def __init__(self, online: Iterable[int] = ()) -> None:
        self._online: Set[int] = {int(m) for m in online}
        self.machine_emits: List[Dict[str, Any]] = []
        self.customer_emits: List[Dict[str, Any]] = []

    # --- Presence -----------------------------------------------------
    def set_online(self, mamay: int) -> None:
        self._online.add(int(mamay))

    def set_offline(self, mamay: int) -> None:
        self._online.discard(int(mamay))

    def is_online(self, mamay: int) -> bool:
        try:
            return int(mamay) in self._online
        except (TypeError, ValueError):
            return False

    # --- Emits --------------------------------------------------------
    async def emit_to_machine(self, mamay: int, event: str, data: dict) -> None:
        self.machine_emits.append(
            {"mamay": int(mamay), "event": event, "data": dict(data)}
        )

    async def emit_to_customer(
        self, makhachhang: int, event: str, data: dict
    ) -> None:
        self.customer_emits.append(
            {"makhachhang": int(makhachhang), "event": event, "data": dict(data)}
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _run(coro):
    """Drive an async coroutine on a fresh event loop."""
    return asyncio.run(coro)


@pytest.fixture
def realtime() -> FakeRealtimeServer:
    return FakeRealtimeServer()


@pytest.fixture
def service(realtime: FakeRealtimeServer) -> NotificationService:
    return NotificationService(realtime)


# ---------------------------------------------------------------------------
# Construction
# ---------------------------------------------------------------------------
class TestConstruction:
    def test_requires_realtime_server(self) -> None:
        with pytest.raises(ValueError):
            NotificationService(None)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# push() — Req 6.1, 6.2
# ---------------------------------------------------------------------------
class TestPush:
    def test_emits_one_notification_per_online_target(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        for m in (1, 2, 3):
            realtime.set_online(m)
        _run(service.push([1, 2, 3], "Hello", "World"))

        targets = [e["mamay"] for e in realtime.machine_emits]
        events = {e["event"] for e in realtime.machine_emits}
        assert sorted(targets) == [1, 2, 3]
        assert events == {"notification"}

    def test_skips_offline_targets(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        # Only machine 2 is online.
        realtime.set_online(2)
        _run(service.push([1, 2, 3], "Hi", "Body"))

        targets = [e["mamay"] for e in realtime.machine_emits]
        assert targets == [2]

    def test_does_not_emit_outside_target_set(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        # Machine 99 is online but is NOT in the operator's target set —
        # it must not receive a notification.
        for m in (1, 2, 99):
            realtime.set_online(m)
        _run(service.push([1, 2], "T", "B"))

        targets = {e["mamay"] for e in realtime.machine_emits}
        assert 99 not in targets
        assert targets == {1, 2}

    def test_payload_contains_title_body_severity(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        realtime.set_online(7)
        _run(service.push([7], "Title-A", "Body-A", severity="warning"))

        assert len(realtime.machine_emits) == 1
        data = realtime.machine_emits[0]["data"]
        assert data["title"] == "Title-A"
        assert data["body"] == "Body-A"
        assert data["severity"] == "warning"
        assert "ts" in data and isinstance(data["ts"], str)

    def test_default_severity_is_info(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        realtime.set_online(5)
        _run(service.push([5], "T", "B"))
        assert realtime.machine_emits[0]["data"]["severity"] == "info"

    def test_rejects_unknown_severity(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        realtime.set_online(1)
        with pytest.raises(ValueError):
            _run(service.push([1], "T", "B", severity="critical"))  # type: ignore[arg-type]
        assert realtime.machine_emits == []

    def test_deduplicates_target_ids(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        realtime.set_online(4)
        _run(service.push([4, 4, 4], "T", "B"))
        # One emit even when the operator passes the same id repeatedly.
        assert [e["mamay"] for e in realtime.machine_emits] == [4]

    def test_empty_targets_emits_nothing(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        _run(service.push([], "T", "B"))
        assert realtime.machine_emits == []

    def test_all_offline_emits_nothing(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        # Targets exist but none are online → silent skip.
        _run(service.push([1, 2, 3], "T", "B"))
        assert realtime.machine_emits == []

    def test_string_machine_ids_are_normalised(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        realtime.set_online(8)
        _run(service.push(["8"], "T", "B"))
        assert [e["mamay"] for e in realtime.machine_emits] == [8]

    def test_unparseable_ids_are_skipped(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        realtime.set_online(2)
        _run(service.push([None, "abc", 2], "T", "B"))
        assert [e["mamay"] for e in realtime.machine_emits] == [2]

    def test_payload_is_a_fresh_copy_per_target(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        # Mutating one delivered payload must not affect the others.
        realtime.set_online(1)
        realtime.set_online(2)
        _run(service.push([1, 2], "T", "B"))
        first = realtime.machine_emits[0]["data"]
        second = realtime.machine_emits[1]["data"]
        first["title"] = "MUTATED"
        assert second["title"] == "T"


# ---------------------------------------------------------------------------
# push_balance_update() — Req 6.4
# ---------------------------------------------------------------------------
class TestPushBalanceUpdate:
    def test_emits_exactly_one_balance_update_event(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        _run(service.push_balance_update(42, Decimal("12345.00")))
        assert len(realtime.customer_emits) == 1
        emit = realtime.customer_emits[0]
        assert emit["event"] == "balance_update"
        assert emit["makhachhang"] == 42

    def test_payload_includes_makhachhang_and_new_sodu(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        _run(service.push_balance_update(7, Decimal("100.50")))
        data = realtime.customer_emits[0]["data"]
        assert data["makhachhang"] == 7
        # Decimal serialised as string to preserve precision on the wire.
        assert data["new_sodu"] == "100.50"
        assert "ts" in data

    def test_handles_int_balance(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        _run(service.push_balance_update(7, 1000))
        assert realtime.customer_emits[0]["data"]["new_sodu"] == "1000"

    def test_each_change_produces_one_event(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        # Sequence of three balance changes -> three events, one per change.
        _run(service.push_balance_update(1, Decimal("10")))
        _run(service.push_balance_update(1, Decimal("20")))
        _run(service.push_balance_update(1, Decimal("5")))
        assert len(realtime.customer_emits) == 3
        balances = [e["data"]["new_sodu"] for e in realtime.customer_emits]
        assert balances == ["10", "20", "5"]

    def test_isolates_per_customer(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        _run(service.push_balance_update(1, Decimal("100")))
        _run(service.push_balance_update(2, Decimal("200")))
        rooms = [e["makhachhang"] for e in realtime.customer_emits]
        # The fake records emit_to_customer calls — one per customer id —
        # which is what RealtimeServer routes to room customer:<id>.
        assert rooms == [1, 2]

    def test_does_not_emit_to_machine(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        _run(service.push_balance_update(1, Decimal("0")))
        assert realtime.machine_emits == []

    def test_rejects_none_makhachhang(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        with pytest.raises(ValueError):
            _run(service.push_balance_update(None, Decimal("1")))  # type: ignore[arg-type]
        assert realtime.customer_emits == []

    def test_rejects_invalid_makhachhang(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        with pytest.raises(ValueError):
            _run(service.push_balance_update("abc", Decimal("1")))  # type: ignore[arg-type]
        assert realtime.customer_emits == []

    def test_optional_delta_and_cause_in_payload(
        self, service: NotificationService, realtime: FakeRealtimeServer
    ) -> None:
        _run(
            service.push_balance_update(
                3, Decimal("80.00"), delta=Decimal("-20.00"), cause="deduction"
            )
        )
        data = realtime.customer_emits[0]["data"]
        assert data["delta"] == "-20.00"
        assert data["cause"] == "deduction"
