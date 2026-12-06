"""Socket.IO ``/operator`` namespace handlers (task 9.2).

Receives operator-only commands from the ``Server_Dashboard`` connections
and dispatches them to :class:`LockController` / :class:`NotificationService`.
The five accepted events are:

* ``lock``              -> ``LockController.lock(mamay, reason, message)``
* ``unlock``            -> ``LockController.unlock(mamay)``
* ``force_logout``      -> ``LockController.force_logout(mamay, reason)``
* ``force_fullscreen``  -> ``LockController.force_fullscreen(mamay)``
* ``notification``      -> ``NotificationService.push(machines, title, body, severity)``

Every handler validates the inbound payload locally and replies to the
emitting sid via a ``command_response`` event. Two response shapes are
used:

* success::

    {"event": "<event>", "ok": True, "status": "ok"|"timeout"|...,
     "command_id": "<hex>"}

* error::

    {"event": "<event>", "ok": False, "error": "<reason>"}

The namespace owns no realtime broadcast itself - ``pending_registration``
and ``machine_status`` events on ``/operator`` are emitted from
:class:`VPNDetector` and :class:`PresenceTracker` via
``RealtimeServer.emit_to_operators`` (already wired in earlier tasks).
This handler module simply receives operator-issued commands and routes
them to the matching service.

A fallback :class:`AsyncNamespace` base class is provided when
``python-socketio`` is missing so the unit tests remain importable in
constrained environments. This mirrors the same pattern used by
:mod:`server.app.socket.client_namespace` (task 5.7).

Validates: Requirements 5.1, 5.3, 5.4, 5.6, 6.1, 8.3, 8.5, 8.6, 13.4.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Iterable, Mapping, Optional, Tuple


try:  # pragma: no cover - import-time dependency check
    import socketio as _socketio
    _AsyncNamespaceBase = _socketio.AsyncNamespace
except Exception:  # pragma: no cover
    _socketio = None

    class _AsyncNamespaceBase:  # type: ignore[no-redef]
        """Fallback base used when python-socketio is missing.

        Mirrors the tiny surface :class:`OperatorNamespace` relies on so
        unit tests remain importable in environments without the
        dependency. Real deployments always have python-socketio.
        """

        def __init__(self, namespace: Optional[str] = None) -> None:
            self.namespace = namespace
            self.server = None

        async def emit(  # pragma: no cover - fallback only
            self,
            event: str,
            data: Any = None,
            to: Optional[str] = None,
            room: Optional[str] = None,
            namespace: Optional[str] = None,
            **_: Any,
        ) -> None:
            return None


# Default namespace name; the spec mandates ``/operator``.
DEFAULT_NAMESPACE: str = "/operator"

# Events accepted on the ``/operator`` namespace (task 9.2). Mirrors the
# operator-only command catalogue from design.md and the rejection set
# enforced on ``/client`` by :mod:`client_namespace`.
OPERATOR_COMMAND_EVENTS: Tuple[str, ...] = (
    "lock",
    "unlock",
    "force_logout",
    "force_fullscreen",
    "notification",
)

# Severity values accepted on ``notification``; mirrors
# :data:`NotificationService._ALLOWED_SEVERITIES`.
_ALLOWED_SEVERITIES: frozenset = frozenset({"info", "warning", "error"})

# Response event the dashboard listens on for command outcomes.
COMMAND_RESPONSE_EVENT: str = "command_response"


class OperatorNamespace(_AsyncNamespaceBase):
    """Async Socket.IO namespace for ``Server_Dashboard`` connections.

    Parameters
    ----------
    lock_controller:
        :class:`LockController` instance exposing ``lock``, ``unlock``,
        ``force_logout`` and ``force_fullscreen`` coroutines.
    notification_service:
        :class:`NotificationService` instance exposing
        ``push(machines, title, body, severity)``.
    machine_registry:
        :class:`MachineRegistry` instance. Currently used only for future
        operator-side admin commands (e.g. ``confirm_pending``); kept on
        the constructor so the dispatcher can grow without breaking
        wiring.
    log_service:
        Service exposing ``append(action, target_type, target_id, actor,
        details)``. Used by the namespace itself for diagnostic logs;
        downstream services log their own audit rows.
    namespace:
        Override only useful in tests; defaults to ``/operator``.
    logger:
        Optional :mod:`logging` logger.
    """

    def __init__(
        self,
        lock_controller: Any,
        notification_service: Any,
        machine_registry: Any,
        log_service: Any,
        *,
        namespace: str = DEFAULT_NAMESPACE,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        super().__init__(namespace)
        if lock_controller is None:
            raise ValueError("lock_controller is required")
        if notification_service is None:
            raise ValueError("notification_service is required")
        if log_service is None:
            raise ValueError("log_service is required")
        self._lock = lock_controller
        self._notify = notification_service
        self._registry = machine_registry
        self._log = log_service
        self._log_logger = logger or logging.getLogger(__name__)

    # ------------------------------------------------------------------
    # Connection lifecycle - lightweight; operator auth is handled at the
    # server boundary (Req 13.5) and is out of scope for this task.
    # ------------------------------------------------------------------
    async def on_connect(self, sid: str, environ: Any, auth: Any = None) -> bool:
        """Accept the operator connection.

        We do not authenticate here because the dashboard process runs on
        the same host as the server and connects over loopback. Stronger
        guards (operator login, signed token) can be added later without
        changing the dispatch surface.
        """
        return True

    async def on_disconnect(self, sid: str) -> None:
        """No bookkeeping is required for operator sockets."""
        return None

    # ------------------------------------------------------------------
    # Command handlers
    # ------------------------------------------------------------------
    async def on_lock(self, sid: str, data: Any = None) -> None:
        """Dispatch a ``lock`` command (Req 5.1)."""
        payload = self._coerce_payload(data)
        mamay = self._extract_mamay(payload)
        if mamay is None:
            await self._reply_error(sid, "lock", "mamay is required")
            return
        reason = self._coerce_str(payload.get("reason"), default="manual")
        message = self._coerce_str(payload.get("message"), default="")
        await self._dispatch_command(
            sid=sid,
            event="lock",
            coro=self._lock.lock(int(mamay), reason=reason, message=message),
            mamay=int(mamay),
        )

    async def on_unlock(self, sid: str, data: Any = None) -> None:
        """Dispatch an ``unlock`` command (Req 5.3)."""
        payload = self._coerce_payload(data)
        mamay = self._extract_mamay(payload)
        if mamay is None:
            await self._reply_error(sid, "unlock", "mamay is required")
            return
        await self._dispatch_command(
            sid=sid,
            event="unlock",
            coro=self._lock.unlock(int(mamay)),
            mamay=int(mamay),
        )

    async def on_force_logout(self, sid: str, data: Any = None) -> None:
        """Dispatch a ``force_logout`` command (Req 5.4)."""
        payload = self._coerce_payload(data)
        mamay = self._extract_mamay(payload)
        if mamay is None:
            await self._reply_error(sid, "force_logout", "mamay is required")
            return
        reason = self._coerce_str(payload.get("reason"), default="operator")
        await self._dispatch_command(
            sid=sid,
            event="force_logout",
            coro=self._lock.force_logout(int(mamay), reason=reason),
            mamay=int(mamay),
        )

    async def on_force_fullscreen(self, sid: str, data: Any = None) -> None:
        """Dispatch a ``force_fullscreen`` command (Req 5.6)."""
        payload = self._coerce_payload(data)
        mamay = self._extract_mamay(payload)
        if mamay is None:
            await self._reply_error(sid, "force_fullscreen", "mamay is required")
            return
        await self._dispatch_command(
            sid=sid,
            event="force_fullscreen",
            coro=self._lock.force_fullscreen(int(mamay)),
            mamay=int(mamay),
        )

    async def on_notification(self, sid: str, data: Any = None) -> None:
        """Dispatch a ``notification`` to the targeted machines (Req 6.1)."""
        payload = self._coerce_payload(data)
        machines = self._extract_machines(payload.get("machines"))
        if not machines:
            await self._reply_error(
                sid, "notification", "machines must be a non-empty list of ids"
            )
            return
        title = self._coerce_str(payload.get("title"), default=None)
        body = self._coerce_str(payload.get("body"), default=None)
        if title is None or body is None:
            await self._reply_error(
                sid, "notification", "title and body are required"
            )
            return
        severity_raw = payload.get("severity", "info")
        severity = self._coerce_str(severity_raw, default="info") or "info"
        if severity not in _ALLOWED_SEVERITIES:
            await self._reply_error(
                sid,
                "notification",
                f"severity must be one of {sorted(_ALLOWED_SEVERITIES)!r}",
            )
            return

        try:
            await self._notify.push(
                machines=machines, title=title, body=body, severity=severity
            )
        except Exception as exc:
            self._log_logger.exception(
                "operator_namespace: notification push raised for sid=%s", sid
            )
            await self._safe_log(
                action="OPERATOR_COMMAND_FAILED",
                target_type="REALTIME_CHANNEL",
                target_id=None,
                actor=_system_actor(),
                details={
                    "event": "notification",
                    "sid": sid,
                    "machines": list(machines),
                    "error": str(exc),
                    "error_type": type(exc).__name__,
                },
            )
            await self._reply_error(sid, "notification", "internal_error")
            return

        await self._reply_success(
            sid,
            event="notification",
            extras={
                "machines": list(machines),
                "delivered": len(machines),
            },
        )

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    async def _dispatch_command(
        self,
        *,
        sid: str,
        event: str,
        coro: Any,
        mamay: int,
    ) -> None:
        """Await a :class:`LockController` coroutine and reply to ``sid``."""
        try:
            result = await coro
        except Exception as exc:
            self._log_logger.exception(
                "operator_namespace: %s raised for sid=%s mamay=%s",
                event,
                sid,
                mamay,
            )
            await self._safe_log(
                action="OPERATOR_COMMAND_FAILED",
                target_type="MAYTRAM",
                target_id=mamay,
                actor=_system_actor(),
                details={
                    "event": event,
                    "sid": sid,
                    "error": str(exc),
                    "error_type": type(exc).__name__,
                },
            )
            await self._reply_error(sid, event, "internal_error")
            return

        status = getattr(result, "status", "ok")
        command_id = getattr(result, "command_id", None)
        await self._reply_success(
            sid,
            event=event,
            extras={
                "mamay": mamay,
                "status": status,
                "command_id": command_id,
            },
        )

    async def _reply_success(
        self,
        sid: str,
        *,
        event: str,
        extras: Optional[Mapping[str, Any]] = None,
    ) -> None:
        """Emit a ``command_response`` success envelope back to ``sid``."""
        payload: Dict[str, Any] = {"event": event, "ok": True}
        if extras:
            for key, value in extras.items():
                if value is None:
                    continue
                payload[key] = value
        await self._safe_emit(sid, payload)

    async def _reply_error(
        self, sid: str, event: str, error: str
    ) -> None:
        """Emit a ``command_response`` error envelope back to ``sid``."""
        await self._safe_emit(
            sid,
            {"event": event, "ok": False, "error": error},
        )

    async def _safe_emit(self, sid: str, payload: Mapping[str, Any]) -> None:
        """Emit ``command_response`` to ``sid``; swallow runtime errors."""
        try:
            await self.emit(  # type: ignore[misc]
                COMMAND_RESPONSE_EVENT,
                dict(payload),
                to=sid,
                namespace=self.namespace,
            )
        except TypeError:
            # Older socketio versions expect ``room=`` instead of ``to=``;
            # the fallback base class also accepts both. Try the legacy
            # form before giving up.
            try:
                await self.emit(  # type: ignore[misc]
                    COMMAND_RESPONSE_EVENT,
                    dict(payload),
                    room=sid,
                    namespace=self.namespace,
                )
            except Exception:
                self._log_logger.debug(
                    "operator_namespace: emit(%s) failed; ignoring",
                    sid,
                    exc_info=True,
                )
        except Exception:
            self._log_logger.debug(
                "operator_namespace: emit(%s) failed; ignoring",
                sid,
                exc_info=True,
            )

    async def _safe_log(self, **kwargs: Any) -> None:
        """Append a log row, swallowing exceptions so dispatch is robust."""
        try:
            await self._log.append(**kwargs)
        except Exception:
            self._log_logger.exception(
                "operator_namespace: log_service.append raised for action=%s",
                kwargs.get("action"),
            )

    # ------------------------------------------------------------------
    # Payload parsing helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _coerce_payload(data: Any) -> Dict[str, Any]:
        """Return ``data`` as a dict; non-dict payloads collapse to ``{}``."""
        if isinstance(data, dict):
            return data
        return {}

    @staticmethod
    def _extract_mamay(payload: Mapping[str, Any]) -> Optional[int]:
        """Return ``payload['mamay']`` coerced to ``int`` or ``None``."""
        raw = payload.get("mamay")
        if raw is None:
            return None
        if isinstance(raw, bool):
            # ``bool`` is an ``int`` subclass but never a valid MAMAY.
            return None
        try:
            value = int(raw)
        except (TypeError, ValueError):
            return None
        if value <= 0:
            return None
        return value

    @staticmethod
    def _extract_machines(raw: Any) -> Tuple[int, ...]:
        """Return a deduplicated tuple of positive ints from ``raw``.

        Accepts a list / tuple / set of ids; rejects anything else by
        returning an empty tuple. Order is preserved relative to the
        first appearance of each id (de-duplicated).
        """
        if not isinstance(raw, (list, tuple, set, frozenset)):
            return ()
        seen: set = set()
        ordered: list = []
        # Iterate deterministically for set inputs so test assertions are
        # stable; sets in Python have unspecified iteration order.
        items: Iterable[Any] = (
            sorted(raw) if isinstance(raw, (set, frozenset)) else raw
        )
        for value in items:
            if isinstance(value, bool):
                continue
            try:
                mamay = int(value)
            except (TypeError, ValueError):
                continue
            if mamay <= 0 or mamay in seen:
                continue
            seen.add(mamay)
            ordered.append(mamay)
        return tuple(ordered)

    @staticmethod
    def _coerce_str(value: Any, *, default: Optional[str]) -> Optional[str]:
        """Return ``value`` as a str or ``default`` when missing/empty."""
        if value is None:
            return default
        if not isinstance(value, str):
            value = str(value)
        return value if value != "" else default


def _system_actor() -> Dict[str, Any]:
    """Audit-log actor used for namespace-initiated rows."""
    return {"type": "SYSTEM", "id": None, "name": "operator_namespace"}


__all__ = [
    "OperatorNamespace",
    "OPERATOR_COMMAND_EVENTS",
    "COMMAND_RESPONSE_EVENT",
    "DEFAULT_NAMESPACE",
]
