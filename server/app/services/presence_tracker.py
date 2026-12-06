"""Presence tracker for client machines (task 5.5).

Tracks ``(connection_alive, has_active_session)`` per ``MAMAY`` together with
two sticky operator-controlled flags (``maintenance``, ``locked``) and derives
the displayed status using the documented transition table:

    | connection | active session | status         |
    | ---------- | -------------- | -------------- |
    | offline    | *              | OFFLINE        |
    | online     | no             | TRỐNG          |
    | online     | yes            | ĐANG SỬ DỤNG   |

``BẢO TRÌ`` and ``KHÓA`` are sticky states layered on top of the table: while
the machine is online and the operator has explicitly set the corresponding
flag, the status returned is ``BẢO TRÌ`` (maintenance) or ``KHÓA`` (locked)
regardless of the active-session bit. When the underlying connection drops,
the machine reverts to ``OFFLINE`` so the operator grid never reports a
maintenance/locked machine that is not actually reachable.

Every method that may change a machine's status emits a ``machine_status``
event to the operator namespace via ``RealtimeServer.emit_to_operators``.
The emit only fires when the resolved status actually transitions, so callers
can call ``on_connect`` / ``on_session_start`` etc. idempotently.

Validates: Requirements 8.5, 8.6.
"""
from __future__ import annotations

from typing import Awaitable, Callable, Dict, Literal, Optional, Protocol


Status = Literal["TRỐNG", "ĐANG SỬ DỤNG", "BẢO TRÌ", "KHÓA", "OFFLINE"]


class _OperatorEmitter(Protocol):
    """Protocol satisfied by ``RealtimeServer`` (or a test fake)."""

    async def emit_to_operators(self, event: str, data: dict) -> None:  # pragma: no cover - protocol
        ...


class _MachineState:
    """Per-machine bookkeeping. Defaults reflect a never-seen machine."""

    __slots__ = (
        "connection_alive",
        "has_active_session",
        "maintenance",
        "locked",
    )

    def __init__(self) -> None:
        self.connection_alive: bool = False
        self.has_active_session: bool = False
        self.maintenance: bool = False
        self.locked: bool = False


class PresenceTracker:
    """In-memory presence tracker that broadcasts status changes to operators.

    The tracker is independent from the persistent ``MAYTRAM.TRANGTHAI`` field;
    callers that need to mirror the derived status to the database do so on the
    layer above (e.g. ``MachineRegistry``).

    Parameters
    ----------
    realtime_server:
        Object exposing ``emit_to_operators(event, data)``. Required so the
        tracker can broadcast ``machine_status`` events. ``None`` is accepted
        for tests that only assert on ``status(mamay)`` and do not care about
        emits — in that case status changes are computed but not broadcast.
    """

    EVENT: str = "machine_status"

    def __init__(self, realtime_server: Optional[_OperatorEmitter] = None) -> None:
        self._realtime = realtime_server
        self._states: Dict[int, _MachineState] = {}
        # Last emitted status per MAMAY so we only fire on real transitions.
        self._last_status: Dict[int, Status] = {}

    # ------------------------------------------------------------------
    # Status derivation
    # ------------------------------------------------------------------
    def status(self, mamay: int) -> Status:
        """Resolve the displayed status for ``mamay`` from the tracked flags.

        Unknown machines (never observed) are reported as ``OFFLINE`` because
        no connection has ever been established for them.
        """
        state = self._states.get(int(mamay))
        if state is None or not state.connection_alive:
            return "OFFLINE"
        # Sticky operator-set states layered above the base transition table.
        if state.maintenance:
            return "BẢO TRÌ"
        if state.locked:
            return "KHÓA"
        if state.has_active_session:
            return "ĐANG SỬ DỤNG"
        return "TRỐNG"

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------
    async def on_connect(self, mamay: int) -> None:
        """Mark ``mamay`` as having a live realtime connection."""
        await self._mutate(mamay, connection_alive=True)

    async def on_disconnect(self, mamay: int) -> None:
        """Mark ``mamay`` as having lost its realtime connection."""
        await self._mutate(mamay, connection_alive=False)

    async def on_session_start(self, mamay: int) -> None:
        """Record that ``mamay`` now hosts an active session."""
        await self._mutate(mamay, has_active_session=True)

    async def on_session_end(self, mamay: int) -> None:
        """Record that the active session on ``mamay`` has ended."""
        await self._mutate(mamay, has_active_session=False)

    async def set_maintenance(self, mamay: int, on: bool) -> None:
        """Toggle the operator-controlled maintenance flag for ``mamay``."""
        await self._mutate(mamay, maintenance=bool(on))

    async def set_locked(self, mamay: int, on: bool) -> None:
        """Toggle the operator-controlled lock flag for ``mamay``."""
        await self._mutate(mamay, locked=bool(on))

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    async def _mutate(self, mamay: int, **changes: bool) -> None:
        """Apply ``changes`` to ``mamay``'s state and emit on transitions."""
        if mamay is None:
            return
        key = int(mamay)
        state = self._states.get(key)
        if state is None:
            state = _MachineState()
            self._states[key] = state

        for name, value in changes.items():
            # ``setattr`` would silently accept typos; restrict to known slots.
            if name not in _MachineState.__slots__:  # pragma: no cover - defensive
                raise AttributeError(f"unknown presence field: {name!r}")
            setattr(state, name, bool(value))

        new_status = self.status(key)
        # ``status()`` reports OFFLINE for never-seen machines, so a brand-new
        # entry whose first resolved status is OFFLINE has not transitioned and
        # must not produce a spurious ``machine_status`` broadcast.
        previous: Status = self._last_status.get(key, "OFFLINE")
        if previous == new_status:
            return
        self._last_status[key] = new_status
        await self._emit_status(key, new_status)

    async def _emit_status(self, mamay: int, status: Status) -> None:
        """Broadcast the resolved status to the operator namespace."""
        if self._realtime is None:
            return
        await self._realtime.emit_to_operators(
            self.EVENT,
            {"mamay": int(mamay), "status": status},
        )


__all__ = ["PresenceTracker", "Status"]
