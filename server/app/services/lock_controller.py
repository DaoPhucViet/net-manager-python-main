"""Operator-issued remote command controller.

This module hosts :class:`LockController`, which sends the four
operator-only remote commands defined by the design's "Realtime message
catalogue" to a single client over the ``/client`` namespace and waits
for the matching ``command_ack`` from that client.

Each method:

1. Generates a unique ``command_id`` via :func:`secrets.token_hex` so
   that an in-flight ``unlock`` cannot be acked by the previous
   ``lock`` attempt and vice-versa.
2. Registers an :class:`asyncio.Future` under ``self._pending[command_id]``
   that the namespace dispatcher resolves when a ``command_ack`` with the
   matching id arrives.
3. Emits the event to ``room machine:<mamay>`` with the ``command_id``
   embedded in the payload.
4. Awaits the future with a 5-second timeout. On
   :class:`asyncio.TimeoutError` the controller writes a
   ``COMMAND_TIMEOUT`` row through :class:`LogService` and returns a
   :class:`CommandResult` with ``status='timeout'`` so the dashboard
   surfaces the failure to the operator (Req 5.7).

``force_logout`` additionally calls
:meth:`SessionManager.force_end_for_machine` *before* the message is
sent so billing is finalised even if the client never acks (Req 5.4,
5.5, 6.6). The session manager is optional / lazily injected because
``LockController`` is constructed during the wiring phase before
``SessionManager`` is available.

Requirements
------------
* 5.1 - ``lock`` is delivered to the targeted client within 1 second.
* 5.2 - the client acknowledges every command via ``command_ack``.
* 5.3 - ``unlock`` clears an active lock on the targeted client.
* 5.4, 5.5 - ``force_logout`` ends the session before the lock-screen
  command is sent so the customer's balance is finalised.
* 5.6 - ``force_fullscreen`` re-asserts fullscreen.
* 5.7 - missing acks within 5 seconds are recorded as ``COMMAND_TIMEOUT``.
"""
from __future__ import annotations

import asyncio
import secrets
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, Mapping, Optional


# Default ack timeout. Lifted into a constant so unit tests can shorten
# it without poking module internals (the constructor accepts an
# override).
DEFAULT_ACK_TIMEOUT_SECONDS: float = 5.0


@dataclass(frozen=True)
class CommandResult:
    """Outcome of a remote command issued by :class:`LockController`."""

    status: str  # "ok" | "error" | "timeout"
    command_id: str


class LockController:
    """Send remote commands to a single client and await ``command_ack``.

    The constructor accepts the :class:`RealtimeServer`, the shared
    :class:`LogService`, and an optional :class:`SessionManager`. The
    session manager is optional because the wiring order is

    ``RealtimeServer -> LogService -> LockController -> SessionManager``

    and ``SessionManager`` itself depends on ``LockController`` for
    operator-initiated termination. Use :meth:`set_session_manager`
    to inject it after construction.
    """

    def __init__(
        self,
        realtime_server: Any,
        log_service: Any,
        session_manager: Optional[Any] = None,
        *,
        ack_timeout_seconds: float = DEFAULT_ACK_TIMEOUT_SECONDS,
        loop: Optional[asyncio.AbstractEventLoop] = None,
    ) -> None:
        self._rt = realtime_server
        self._log = log_service
        self._session_manager = session_manager
        self._timeout = float(ack_timeout_seconds)
        self._loop = loop
        # ``command_id -> Future[str]`` where the resolved value is the
        # ``status`` field of the matching ``command_ack`` payload.
        self._pending: Dict[str, asyncio.Future[str]] = {}

    # ------------------------------------------------------------------
    # Wiring helpers
    # ------------------------------------------------------------------
    def set_session_manager(self, session_manager: Any) -> None:
        """Inject the session manager after construction."""
        self._session_manager = session_manager

    @property
    def pending_command_ids(self) -> tuple[str, ...]:
        """Snapshot of the in-flight command ids (for diagnostics/tests)."""
        return tuple(self._pending.keys())

    # ------------------------------------------------------------------
    # Ack dispatch
    # ------------------------------------------------------------------
    def resolve_ack(self, command_id: str, status: str) -> bool:
        """Resolve the future registered for ``command_id``.

        Called by the ``/client`` namespace's ``command_ack`` handler
        (and by the operator namespace dispatcher in tests). Returns
        ``True`` when an in-flight future was resolved by this call,
        ``False`` when the id is unknown or already resolved.
        """
        if not isinstance(command_id, str) or not command_id:
            return False
        future = self._pending.get(command_id)
        if future is None or future.done():
            return False
        # ``set_result`` must run on the loop the future was created on;
        # ``call_soon_threadsafe`` is unnecessary here because the
        # namespace handler runs on the same asyncio loop.
        future.set_result(status if isinstance(status, str) else "error")
        return True

    # ------------------------------------------------------------------
    # Public API - the four remote commands
    # ------------------------------------------------------------------
    async def lock(
        self, mamay: int, reason: str = "manual", message: str = ""
    ) -> CommandResult:
        """Lock the workstation (Req 5.1, 5.2)."""
        return await self._dispatch(
            mamay=mamay,
            event="lock",
            data={"reason": reason, "message": message},
        )

    async def unlock(self, mamay: int) -> CommandResult:
        """Clear an active lock (Req 5.3)."""
        return await self._dispatch(mamay=mamay, event="unlock", data={})

    async def force_logout(
        self, mamay: int, reason: str = "operator"
    ) -> CommandResult:
        """Terminate the active session and return the client to the lock screen.

        Billing is finalised by :class:`SessionManager` *before* the
        ``force_logout`` message is emitted so the customer is charged
        even when the client never acks (Req 5.4, 5.5, 6.6).
        """
        if self._session_manager is not None:
            try:
                await self._session_manager.force_end_for_machine(int(mamay), reason)
            except Exception as exc:  # pragma: no cover - logged below
                # Finalise failures must not block the lock-screen push;
                # the operator still needs the client kicked. Surface
                # the failure as an audit trail entry so on-call can
                # investigate the inconsistency.
                await self._log.append(
                    action="FORCE_LOGOUT_FINALISE_FAILED",
                    target_type="MAYTRAM",
                    target_id=int(mamay),
                    actor=_system_actor(),
                    details={
                        "reason": reason,
                        "error": str(exc),
                        "error_type": type(exc).__name__,
                    },
                )
        return await self._dispatch(
            mamay=mamay,
            event="force_logout",
            data={"reason": reason},
        )

    async def force_fullscreen(self, mamay: int) -> CommandResult:
        """Re-assert fullscreen on the targeted client (Req 5.6)."""
        return await self._dispatch(
            mamay=mamay, event="force_fullscreen", data={}
        )

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    async def _dispatch(
        self,
        *,
        mamay: int,
        event: str,
        data: Mapping[str, Any],
    ) -> CommandResult:
        """Send ``event`` to the machine room and await its ``command_ack``."""
        if mamay is None:
            raise ValueError("mamay is required")
        mamay_int = int(mamay)
        command_id = secrets.token_hex(8)

        loop = self._loop or asyncio.get_event_loop()
        future: asyncio.Future[str] = loop.create_future()
        self._pending[command_id] = future

        payload: Dict[str, Any] = dict(data)
        payload["command_id"] = command_id

        try:
            await self._rt.emit_to_machine(mamay_int, event, payload)
            try:
                status = await asyncio.wait_for(future, timeout=self._timeout)
            except asyncio.TimeoutError:
                await self._log.append(
                    action="COMMAND_TIMEOUT",
                    target_type="MAYTRAM",
                    target_id=mamay_int,
                    actor=_system_actor(),
                    details={
                        "event": event,
                        "command_id": command_id,
                        "timeout_seconds": self._timeout,
                    },
                )
                return CommandResult(status="timeout", command_id=command_id)
            return CommandResult(status=status, command_id=command_id)
        finally:
            # Always clear the pending entry so a late ack cannot resolve
            # a future that nobody is awaiting any more.
            self._pending.pop(command_id, None)


def _system_actor() -> Dict[str, Any]:
    """Audit-log actor used for controller-initiated rows."""
    return {"type": "SYSTEM", "id": None, "name": "lock_controller"}


__all__ = [
    "CommandResult",
    "DEFAULT_ACK_TIMEOUT_SECONDS",
    "LockController",
]
