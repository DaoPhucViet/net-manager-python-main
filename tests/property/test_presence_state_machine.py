"""Property-based tests for the presence tracker state machine.

Implements **Property 18: Presence state machine** from the
``game-cafe-system-revamp`` design document.

Validates: Requirements 8.5, 8.6

The property states that for any sequence of presence events
(``connect``, ``disconnect``, ``session_start``, ``session_end``,
``set_maintenance``, ``set_locked``) on a registered machine,
``PresenceTracker.status(MAMAY)`` matches the documented transition table:

    | connection | active session | status         |
    | ---------- | -------------- | -------------- |
    | offline    | *              | OFFLINE        |
    | online     | no             | TRỐNG          |
    | online     | yes            | ĐANG SỬ DỤNG   |

Plus the two sticky operator-controlled overlays:

    | online + maintenance flag set | BẢO TRÌ |
    | online + locked flag set      | KHÓA   |

When both maintenance and locked are set, ``BẢO TRÌ`` wins (matches the
implementation: maintenance is checked before locked).

In addition, a ``machine_status`` event must be emitted to the operator
namespace exactly when the resolved status transitions, and the emitted
status must equal the new status.

The test is driven by ``hypothesis.stateful.RuleBasedStateMachine``: each
rule mutates an in-memory ``PresenceTracker`` and an in-test reference
oracle implementing the transition table, and an invariant verifies that
``tracker.status()`` matches ``oracle.status()`` at every step.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Tuple

import pytest
from hypothesis import HealthCheck, settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    rule,
)

from server.app.services.presence_tracker import PresenceTracker, Status


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class _RecordingRealtimeServer:
    """Records ``emit_to_operators`` calls so the invariant can inspect them."""

    def __init__(self) -> None:
        self.emits: List[Dict[str, Any]] = []

    async def emit_to_operators(self, event: str, data: dict) -> None:
        self.emits.append({"event": event, "data": dict(data)})


# ---------------------------------------------------------------------------
# Reference oracle implementing the documented transition table
# ---------------------------------------------------------------------------
class _OracleState:
    """Per-machine flags mirroring ``PresenceTracker._MachineState``."""

    __slots__ = ("connection_alive", "has_active_session", "maintenance", "locked")

    def __init__(self) -> None:
        self.connection_alive: bool = False
        self.has_active_session: bool = False
        self.maintenance: bool = False
        self.locked: bool = False


class _Oracle:
    """In-test reference implementation of the transition table."""

    def __init__(self) -> None:
        self._states: Dict[int, _OracleState] = {}

    def _state(self, mamay: int) -> _OracleState:
        s = self._states.get(mamay)
        if s is None:
            s = _OracleState()
            self._states[mamay] = s
        return s

    # Mutators ---------------------------------------------------------
    def on_connect(self, mamay: int) -> None:
        self._state(mamay).connection_alive = True

    def on_disconnect(self, mamay: int) -> None:
        self._state(mamay).connection_alive = False

    def on_session_start(self, mamay: int) -> None:
        self._state(mamay).has_active_session = True

    def on_session_end(self, mamay: int) -> None:
        self._state(mamay).has_active_session = False

    def set_maintenance(self, mamay: int, on: bool) -> None:
        self._state(mamay).maintenance = bool(on)

    def set_locked(self, mamay: int, on: bool) -> None:
        self._state(mamay).locked = bool(on)

    # Resolver ---------------------------------------------------------
    def status(self, mamay: int) -> Status:
        s = self._states.get(mamay)
        if s is None or not s.connection_alive:
            return "OFFLINE"
        if s.maintenance:
            return "BẢO TRÌ"
        if s.locked:
            return "KHÓA"
        if s.has_active_session:
            return "ĐANG SỬ DỤNG"
        return "TRỐNG"


# ---------------------------------------------------------------------------
# Helper: drive coroutines on a single event loop owned by the state machine.
# ---------------------------------------------------------------------------
def _run(loop: asyncio.AbstractEventLoop, coro) -> Any:
    return loop.run_until_complete(coro)


# A small fixed pool of machine identifiers keeps the state space bounded
# while still allowing interesting interleavings between machines.
_MACHINE_IDS: Tuple[int, ...] = (1, 2, 3)
_machines = st.sampled_from(_MACHINE_IDS)
_flags = st.booleans()


# ---------------------------------------------------------------------------
# State machine
# ---------------------------------------------------------------------------
class PresenceStateMachine(RuleBasedStateMachine):
    """Drives ``PresenceTracker`` and verifies it against the oracle."""

    @initialize()
    def setup(self) -> None:
        # A dedicated event loop so async rules share state across calls.
        self._loop = asyncio.new_event_loop()
        self._realtime = _RecordingRealtimeServer()
        self.tracker = PresenceTracker(realtime_server=self._realtime)
        self.oracle = _Oracle()
        # Tracks the last resolved status so the invariant can detect
        # transitions and assert the matching emit was produced.
        self._last_status: Dict[int, Status] = {m: "OFFLINE" for m in _MACHINE_IDS}
        # Number of emits already accounted for; new emits beyond this index
        # correspond to the most recent rule invocation.
        self._emit_cursor: int = 0

    def teardown(self) -> None:  # pragma: no cover - exercised by hypothesis
        loop = getattr(self, "_loop", None)
        if loop is not None:
            loop.close()

    # ------------------------------------------------------------------
    # Rules
    # ------------------------------------------------------------------
    @rule(mamay=_machines)
    def connect(self, mamay: int) -> None:
        _run(self._loop, self.tracker.on_connect(mamay))
        self.oracle.on_connect(mamay)
        self._check_after_event(mamay)

    @rule(mamay=_machines)
    def disconnect(self, mamay: int) -> None:
        _run(self._loop, self.tracker.on_disconnect(mamay))
        self.oracle.on_disconnect(mamay)
        self._check_after_event(mamay)

    @rule(mamay=_machines)
    def session_start(self, mamay: int) -> None:
        _run(self._loop, self.tracker.on_session_start(mamay))
        self.oracle.on_session_start(mamay)
        self._check_after_event(mamay)

    @rule(mamay=_machines)
    def session_end(self, mamay: int) -> None:
        _run(self._loop, self.tracker.on_session_end(mamay))
        self.oracle.on_session_end(mamay)
        self._check_after_event(mamay)

    @rule(mamay=_machines, on=_flags)
    def set_maintenance(self, mamay: int, on: bool) -> None:
        _run(self._loop, self.tracker.set_maintenance(mamay, on))
        self.oracle.set_maintenance(mamay, on)
        self._check_after_event(mamay)

    @rule(mamay=_machines, on=_flags)
    def set_locked(self, mamay: int, on: bool) -> None:
        _run(self._loop, self.tracker.set_locked(mamay, on))
        self.oracle.set_locked(mamay, on)
        self._check_after_event(mamay)

    # ------------------------------------------------------------------
    # Invariants
    # ------------------------------------------------------------------
    @invariant()
    def status_matches_oracle_for_every_machine(self) -> None:
        # The state machine's @initialize fires lazily, so guard against rules
        # that hypothesis might attempt to invoke before setup.
        if not hasattr(self, "tracker"):
            return
        for mamay in _MACHINE_IDS:
            assert self.tracker.status(mamay) == self.oracle.status(mamay), (
                f"tracker/oracle mismatch for mamay={mamay}: "
                f"tracker={self.tracker.status(mamay)} "
                f"oracle={self.oracle.status(mamay)}"
            )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _check_after_event(self, mamay: int) -> None:
        """Verify status equality and emit semantics after a single rule.

        After every rule we expect:

        * ``tracker.status(mamay) == oracle.status(mamay)``
        * If the resolved status changed since the previous rule for this
          ``mamay``, exactly one new ``machine_status`` emit must be present
          carrying ``{"mamay": mamay, "status": <new_status>}``.
        * If the resolved status did **not** change, no new emits for this
          ``mamay`` must be appended.
        """
        new_emits = self._realtime.emits[self._emit_cursor:]
        self._emit_cursor = len(self._realtime.emits)

        new_status = self.tracker.status(mamay)
        previous = self._last_status[mamay]

        # Same-machine emits are the only ones a single rule may produce.
        same_machine_emits = [
            e for e in new_emits if e["data"].get("mamay") == int(mamay)
        ]

        if previous != new_status:
            assert len(same_machine_emits) == 1, (
                f"expected exactly one machine_status emit for mamay={mamay} "
                f"on transition {previous} -> {new_status}, got "
                f"{same_machine_emits!r}"
            )
            emitted = same_machine_emits[0]
            assert emitted["event"] == PresenceTracker.EVENT
            assert emitted["data"]["status"] == new_status
        else:
            assert same_machine_emits == [], (
                f"unexpected emit on no-op transition for mamay={mamay} "
                f"(status stayed {new_status}): {same_machine_emits!r}"
            )

        # Rules acting on a single ``mamay`` must never broadcast for any
        # other machine.
        other_machine_emits = [
            e for e in new_emits if e["data"].get("mamay") != int(mamay)
        ]
        assert other_machine_emits == [], (
            f"rule on mamay={mamay} produced unrelated emits: "
            f"{other_machine_emits!r}"
        )

        self._last_status[mamay] = new_status


# Hypothesis discovers the test by name; we tune settings to keep runs fast
# while still exploring enough interleavings to expose ordering bugs.
PresenceStateMachine.TestCase.settings = settings(
    max_examples=50,
    stateful_step_count=40,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)


TestPresenceStateMachine = PresenceStateMachine.TestCase
