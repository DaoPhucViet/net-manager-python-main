"""Property test for force-logout terminating the session before emission.

Covers task 8.3 of the game-cafe-system-revamp spec.

**Property 6: Force-logout terminates session**

For any active session, ``LockController.force_logout(mamay, reason)``
calls :meth:`SessionManager.force_end_for_machine(mamay, reason)`
*before* the ``force_logout`` realtime message is emitted to the target
client.  This guarantees that billing is finalised in
``PHIENCHOI``/``HOADON`` even when the client never acks the kick
(Req 5.4, 5.5, 6.6).

Hypothesis generates a sequence of independent ``force_logout`` calls
parameterised by ``mamay`` and ``reason``.  The test reuses the
``FakeRealtimeServer``/``FakeSessionManager`` doubles from
``tests/unit/test_lock_controller.py`` so the property exercises the
exact same wiring as the unit suite.

Each example asserts:

1. ``force_end_for_machine`` was invoked with the expected
   ``(mamay, reason)`` for every call;
2. exactly one ``force_logout`` event was emitted per call to the
   correct machine room with the matching ``reason``;
3. the finalise step strictly preceded its corresponding emit in the
   global event timeline (the core ordering invariant).

**Validates: Requirements 5.4, 5.5, 6.6**
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Tuple

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.lock_controller import LockController

from tests.unit.test_lock_controller import (
    FakeLogService,
    FakeRealtimeServer,
    FakeSessionManager,
)


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Recording doubles - subclass the unit-test fakes to capture a single
# global event timeline so the ordering invariant can be checked.
# ---------------------------------------------------------------------------


class RecordingRealtimeServer(FakeRealtimeServer):
    """Adds a shared event timeline to :class:`FakeRealtimeServer`."""

    def __init__(self, timeline: List[Tuple[str, Dict[str, Any]]]) -> None:
        super().__init__()
        self._timeline = timeline

    async def emit_to_machine(self, mamay: int, event: str, data: dict) -> None:
        # Record the emit on the shared timeline *before* delegating so
        # the timeline reflects the moment the producer surrendered the
        # message to the transport.
        self._timeline.append(
            (
                "emit",
                {"mamay": int(mamay), "event": event, "data": dict(data)},
            )
        )
        await super().emit_to_machine(mamay, event, data)


class RecordingSessionManager(FakeSessionManager):
    """Adds a shared event timeline to :class:`FakeSessionManager`."""

    def __init__(self, timeline: List[Tuple[str, Dict[str, Any]]]) -> None:
        super().__init__()
        self._timeline = timeline

    async def force_end_for_machine(self, mamay: int, reason: str):
        self._timeline.append(
            ("finalise", {"mamay": int(mamay), "reason": str(reason)})
        )
        return await super().force_end_for_machine(mamay, reason)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run(coro):
    """Run ``coro`` on a fresh loop so each Hypothesis example is isolated."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------


# ``MAMAY`` is a SQL Server ``INT IDENTITY``; constraining the universe
# keeps the search space useful while still exploring multi-machine
# scenarios.
_mamay_strategy = st.integers(min_value=1, max_value=64)

# Reason is operator-supplied free text; keep it printable and bounded.
_reason_strategy = st.sampled_from(
    [
        "operator",
        "out_of_balance",
        "manual",
        "policy",
        "shift_change",
    ]
)


@st.composite
def _force_logout_calls(draw: st.DrawFn) -> List[Tuple[int, str]]:
    """Generate 1..6 ``(mamay, reason)`` tuples to drive ``force_logout``."""
    size = draw(st.integers(min_value=1, max_value=6))
    return [
        (draw(_mamay_strategy), draw(_reason_strategy)) for _ in range(size)
    ]


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------


@settings(
    max_examples=150,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(calls=_force_logout_calls())
def test_force_logout_finalises_session_before_emit(
    calls: List[Tuple[int, str]],
) -> None:
    """Property 6: force-logout finalises billing before emission.

    Validates: Requirements 5.4, 5.5, 6.6.
    """
    timeline: List[Tuple[str, Dict[str, Any]]] = []
    rt = RecordingRealtimeServer(timeline)
    sess = RecordingSessionManager(timeline)
    log = FakeLogService()
    ctrl = LockController(
        realtime_server=rt,
        log_service=log,
        session_manager=sess,
        ack_timeout_seconds=5.0,
    )

    # Wire the fake transport to ack each command synchronously after
    # the emit so ``force_logout`` returns without timing out.  The ack
    # itself is *not* part of the ordering invariant under test; the
    # invariant only constrains finalise vs emit.
    def _ack(mamay: int, event: str, data: Dict[str, Any]) -> None:
        ctrl.resolve_ack(data["command_id"], "ok")

    rt.on_emit(_ack)

    # ---- Drive every generated call through the controller ------------
    for mamay, reason in calls:
        result = _run(ctrl.force_logout(mamay, reason=reason))
        assert result.status == "ok", (
            "force_logout must succeed when the client acks promptly"
        )

    # ---- Per-call invariants ------------------------------------------
    # 1. Every call invokes force_end_for_machine with the same
    #    (mamay, reason) tuple in the same order.
    expected = [(int(m), str(r)) for m, r in calls]
    assert sess.calls == expected, (
        "SessionManager.force_end_for_machine must be invoked once per "
        "force_logout with the matching (mamay, reason)"
    )

    # 2. Every call emits exactly one ``force_logout`` event to the
    #    correct machine room with the matching reason.
    force_logout_emits = [
        (mamay, event, payload)
        for mamay, event, payload in rt.emits
        if event == "force_logout"
    ]
    assert len(force_logout_emits) == len(calls), (
        "Exactly one force_logout event must be emitted per call"
    )
    for (expected_mamay, expected_reason), (
        emit_mamay,
        _emit_event,
        emit_payload,
    ) in zip(expected, force_logout_emits):
        assert emit_mamay == expected_mamay
        assert emit_payload["reason"] == expected_reason
        assert isinstance(emit_payload.get("command_id"), str)
        assert emit_payload["command_id"] != ""

    # ---- Core ordering invariant --------------------------------------
    # The shared timeline must contain a strictly alternating
    # finalise -> emit pattern: each call appends a ``finalise`` entry
    # before its ``emit`` entry, and no emit may appear before its
    # paired finalise.
    finalise_events = [e for e in timeline if e[0] == "finalise"]
    emit_events = [
        e
        for e in timeline
        if e[0] == "emit" and e[1]["event"] == "force_logout"
    ]
    assert len(finalise_events) == len(calls)
    assert len(emit_events) == len(calls)

    # For each call ``i``, the i-th finalise must precede the i-th emit
    # in the global timeline.  Track positions in ``timeline`` to verify.
    finalise_positions = [
        idx for idx, (kind, _) in enumerate(timeline) if kind == "finalise"
    ]
    emit_positions = [
        idx
        for idx, (kind, payload) in enumerate(timeline)
        if kind == "emit" and payload["event"] == "force_logout"
    ]
    for i, (finalise_idx, emit_idx) in enumerate(
        zip(finalise_positions, emit_positions)
    ):
        assert finalise_idx < emit_idx, (
            f"Call {i}: SessionManager.force_end_for_machine "
            f"(timeline idx {finalise_idx}) must precede the "
            f"force_logout emit (timeline idx {emit_idx})"
        )

        # The matching pair must reference the same (mamay, reason).
        finalise_payload = timeline[finalise_idx][1]
        emit_payload = timeline[emit_idx][1]
        assert finalise_payload["mamay"] == emit_payload["mamay"]
        assert finalise_payload["reason"] == emit_payload["data"]["reason"]

    # ---- Cross-call ordering ------------------------------------------
    # No emit_i may appear before finalise_i in the timeline (already
    # checked pairwise above) and no finalise_{i+1} may appear before
    # emit_i because each ``force_logout`` is awaited sequentially.
    for i in range(len(calls) - 1):
        assert emit_positions[i] < finalise_positions[i + 1], (
            "Sequential force_logout calls must complete (emit) before "
            "the next finalise begins"
        )


# ---------------------------------------------------------------------------
# Targeted example: a single call with the most common reason.  Acts as
# a fast smoke variant so a regression is easy to triage when the
# property test reports a counterexample.
# ---------------------------------------------------------------------------


@pytest.mark.property
def test_force_logout_finalises_before_emit_single_call() -> None:
    """A single ``force_logout`` call orders finalise strictly before emit."""
    timeline: List[Tuple[str, Dict[str, Any]]] = []
    rt = RecordingRealtimeServer(timeline)
    sess = RecordingSessionManager(timeline)
    log = FakeLogService()
    ctrl = LockController(
        realtime_server=rt,
        log_service=log,
        session_manager=sess,
        ack_timeout_seconds=5.0,
    )

    def _ack(mamay: int, event: str, data: Dict[str, Any]) -> None:
        ctrl.resolve_ack(data["command_id"], "ok")

    rt.on_emit(_ack)

    result = _run(ctrl.force_logout(42, reason="out_of_balance"))

    assert result.status == "ok"
    kinds = [k for k, _ in timeline]
    assert kinds == ["finalise", "emit"]
    assert timeline[0][1] == {"mamay": 42, "reason": "out_of_balance"}
    assert timeline[1][1]["event"] == "force_logout"
    assert timeline[1][1]["mamay"] == 42
    assert timeline[1][1]["data"]["reason"] == "out_of_balance"
