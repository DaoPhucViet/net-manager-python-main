"""Unit tests for ``server.app.services.presence_tracker.PresenceTracker``
(task 5.5).

Covers the documented status transition table plus the sticky operator
states (``BẢO TRÌ``, ``KHÓA``) and verifies that ``machine_status`` events
are emitted on every status change but suppressed when the resolved status
does not move.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List

import pytest

from server.app.services.presence_tracker import PresenceTracker


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class FakeRealtimeServer:
    """Records ``emit_to_operators`` calls so tests can assert on broadcasts."""

    def __init__(self) -> None:
        self.emits: List[Dict[str, Any]] = []

    async def emit_to_operators(self, event: str, data: dict) -> None:
        self.emits.append({"event": event, "data": dict(data)})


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
def tracker(realtime: FakeRealtimeServer) -> PresenceTracker:
    return PresenceTracker(realtime_server=realtime)


# ---------------------------------------------------------------------------
# status() — base transition table
# ---------------------------------------------------------------------------
class TestStatusTable:
    def test_unknown_machine_is_offline(self, tracker: PresenceTracker) -> None:
        assert tracker.status(42) == "OFFLINE"

    def test_offline_then_connect_yields_trong(
        self, tracker: PresenceTracker
    ) -> None:
        _run(tracker.on_connect(1))
        assert tracker.status(1) == "TRỐNG"

    def test_connect_with_active_session_yields_dang_su_dung(
        self, tracker: PresenceTracker
    ) -> None:
        _run(tracker.on_connect(1))
        _run(tracker.on_session_start(1))
        assert tracker.status(1) == "ĐANG SỬ DỤNG"

    def test_disconnect_yields_offline_regardless_of_session(
        self, tracker: PresenceTracker
    ) -> None:
        _run(tracker.on_connect(1))
        _run(tracker.on_session_start(1))
        _run(tracker.on_disconnect(1))
        assert tracker.status(1) == "OFFLINE"

    def test_session_end_returns_to_trong_while_online(
        self, tracker: PresenceTracker
    ) -> None:
        _run(tracker.on_connect(1))
        _run(tracker.on_session_start(1))
        _run(tracker.on_session_end(1))
        assert tracker.status(1) == "TRỐNG"


# ---------------------------------------------------------------------------
# Sticky operator states (BẢO TRÌ / KHÓA)
# ---------------------------------------------------------------------------
class TestStickyStates:
    def test_maintenance_takes_priority_over_session(
        self, tracker: PresenceTracker
    ) -> None:
        _run(tracker.on_connect(1))
        _run(tracker.on_session_start(1))
        _run(tracker.set_maintenance(1, True))
        assert tracker.status(1) == "BẢO TRÌ"

    def test_lock_takes_priority_over_session(
        self, tracker: PresenceTracker
    ) -> None:
        _run(tracker.on_connect(1))
        _run(tracker.on_session_start(1))
        _run(tracker.set_locked(1, True))
        assert tracker.status(1) == "KHÓA"

    def test_offline_overrides_sticky_states(
        self, tracker: PresenceTracker
    ) -> None:
        _run(tracker.on_connect(1))
        _run(tracker.set_maintenance(1, True))
        _run(tracker.on_disconnect(1))
        assert tracker.status(1) == "OFFLINE"

    def test_clearing_maintenance_returns_to_base_status(
        self, tracker: PresenceTracker
    ) -> None:
        _run(tracker.on_connect(1))
        _run(tracker.set_maintenance(1, True))
        _run(tracker.set_maintenance(1, False))
        assert tracker.status(1) == "TRỐNG"

    def test_maintenance_outranks_lock_when_both_set(
        self, tracker: PresenceTracker
    ) -> None:
        # The transition table doesn't define a precedence between BẢO TRÌ
        # and KHÓA when both are set; the implementation surfaces BẢO TRÌ
        # first (treated as the more severe out-of-service signal).
        _run(tracker.on_connect(1))
        _run(tracker.set_locked(1, True))
        _run(tracker.set_maintenance(1, True))
        assert tracker.status(1) == "BẢO TRÌ"


# ---------------------------------------------------------------------------
# machine_status emit behaviour
# ---------------------------------------------------------------------------
class TestEmits:
    def test_emits_machine_status_on_first_connect(
        self, tracker: PresenceTracker, realtime: FakeRealtimeServer
    ) -> None:
        _run(tracker.on_connect(7))
        assert realtime.emits == [
            {"event": "machine_status", "data": {"mamay": 7, "status": "TRỐNG"}}
        ]

    def test_repeat_connect_does_not_emit(
        self, tracker: PresenceTracker, realtime: FakeRealtimeServer
    ) -> None:
        _run(tracker.on_connect(7))
        _run(tracker.on_connect(7))
        assert len(realtime.emits) == 1

    def test_emits_full_lifecycle_transitions(
        self, tracker: PresenceTracker, realtime: FakeRealtimeServer
    ) -> None:
        _run(tracker.on_connect(3))         # OFFLINE -> TRỐNG
        _run(tracker.on_session_start(3))   # TRỐNG -> ĐANG SỬ DỤNG
        _run(tracker.on_session_end(3))     # ĐANG SỬ DỤNG -> TRỐNG
        _run(tracker.on_disconnect(3))      # TRỐNG -> OFFLINE

        statuses = [e["data"]["status"] for e in realtime.emits]
        mamays = {e["data"]["mamay"] for e in realtime.emits}
        events = {e["event"] for e in realtime.emits}
        assert statuses == ["TRỐNG", "ĐANG SỬ DỤNG", "TRỐNG", "OFFLINE"]
        assert mamays == {3}
        assert events == {"machine_status"}

    def test_session_start_while_offline_does_not_emit(
        self, tracker: PresenceTracker, realtime: FakeRealtimeServer
    ) -> None:
        # Resolved status stays OFFLINE because the connection isn't alive.
        _run(tracker.on_session_start(9))
        assert realtime.emits == []
        assert tracker.status(9) == "OFFLINE"

    def test_redundant_disconnect_does_not_re_emit_offline(
        self, tracker: PresenceTracker, realtime: FakeRealtimeServer
    ) -> None:
        _run(tracker.on_connect(2))
        _run(tracker.on_disconnect(2))
        before = len(realtime.emits)
        _run(tracker.on_disconnect(2))
        assert len(realtime.emits) == before

    def test_set_maintenance_emits_and_clears(
        self, tracker: PresenceTracker, realtime: FakeRealtimeServer
    ) -> None:
        _run(tracker.on_connect(5))
        _run(tracker.set_maintenance(5, True))
        _run(tracker.set_maintenance(5, False))
        statuses = [e["data"]["status"] for e in realtime.emits]
        assert statuses == ["TRỐNG", "BẢO TRÌ", "TRỐNG"]

    def test_independent_machines_tracked_separately(
        self, tracker: PresenceTracker, realtime: FakeRealtimeServer
    ) -> None:
        _run(tracker.on_connect(1))
        _run(tracker.on_connect(2))
        _run(tracker.on_session_start(2))
        _run(tracker.on_disconnect(1))

        per_machine = {(e["data"]["mamay"], e["data"]["status"]) for e in realtime.emits}
        assert (1, "TRỐNG") in per_machine
        assert (1, "OFFLINE") in per_machine
        assert (2, "TRỐNG") in per_machine
        assert (2, "ĐANG SỬ DỤNG") in per_machine


# ---------------------------------------------------------------------------
# Construction
# ---------------------------------------------------------------------------
class TestConstruction:
    def test_status_works_without_realtime_server(self) -> None:
        # Tracker should still derive statuses when no emitter is wired up.
        bare = PresenceTracker(realtime_server=None)
        _run(bare.on_connect(1))
        _run(bare.on_session_start(1))
        assert bare.status(1) == "ĐANG SỬ DỤNG"
