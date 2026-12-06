"""Socket.IO ``/client`` namespace handlers (tasks 5.7, 9.1).

Wires the connect / disconnect / heartbeat lifecycle for Client_App
connections plus the operator-only command guards (Req 13.4) and the
inbound message dispatch for ``login_request`` / ``order_request`` /
``support_request`` / ``logout_request`` / ``command_ack`` (Req 7.1,
7.2, 7.3, 7.4, 7.6, 7.7, 7.8).

Lifecycle
---------
* ``on_connect(sid, environ, auth)``: extract ``machine_token`` from the
  ``auth`` payload, verify it via :class:`AuthService`, resolve the source
  IP to a ``MAMAY`` via :class:`VPNDetector` (creating a pending row when
  unknown), bind the socket to ``room machine:<MAMAY>`` and notify
  :class:`PresenceTracker`. Connections without a valid token are
  rejected and logged as ``CONNECTION_REJECTED`` (Req 4.7, 10.3, 13.4).
* ``on_heartbeat(sid)``: update the per-sid last-heartbeat timestamp.
* ``on_disconnect(sid)``: notify :class:`PresenceTracker` that the
  machine's connection has dropped (Req 4.5).
* :meth:`check_stale` (and the optional watchdog task) implement the
  45-second silence timeout: any sid whose last heartbeat was more than
  ``HEARTBEAT_TIMEOUT`` seconds ago is force-disconnected and reported
  to :class:`PresenceTracker` as offline (Req 4.5).

Inbound message dispatch (task 9.1)
-----------------------------------
* ``login_request`` -> :class:`AuthService` -> :class:`SessionManager`
  -> reply ``login_response``. On ``DepositRequiredError`` the reply
  carries ``ok=false, reason='deposit_required'`` (Req 7.4).
* ``order_request`` -> :class:`OrderService.create` -> reply
  ``order_response`` (Req 7.6).
* ``support_request`` -> :class:`SupportService.submit` -> reply
  ``support_ack`` (Req 7.7).
* ``logout_request`` -> :class:`SessionManager.end` -> reply
  ``logout_response`` with the final cost and invoice id (Req 7.8).
* ``command_ack`` -> :meth:`LockController.resolve_ack` (Req 5.2).
* On any decode/validation failure the namespace writes an
  ``INVALID_MESSAGE`` row through :class:`LogService` and drops the
  message (Req 4.4).

Operator-only commands
----------------------
The five commands ``lock``, ``unlock``, ``force_logout``,
``force_fullscreen`` and ``notification`` are routed exclusively through
the ``/operator`` namespace. If any of them arrives on ``/client`` we log
an ``UNAUTHORIZED_COMMAND`` row and drop the message without dispatching
(Req 13.4).

Validates: Requirements 4.2, 4.4, 4.5, 4.6, 4.7, 7.1, 7.2, 7.3, 7.4,
7.6, 7.7, 7.8, 10.3, 13.4.
"""
from __future__ import annotations

import asyncio
import logging
import time
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple

try:  # pragma: no cover - import-time dependency check
    import socketio as _socketio
    _AsyncNamespaceBase = _socketio.AsyncNamespace
except Exception:  # pragma: no cover
    _socketio = None

    class _AsyncNamespaceBase:  # type: ignore[no-redef]
        """Fallback base used when python-socketio is missing.

        Mirrors the tiny surface :class:`ClientNamespace` relies on so
        unit tests remain importable in environments without the
        dependency. Real deployments always have python-socketio.
        """

        def __init__(self, namespace: Optional[str] = None) -> None:
            self.namespace = namespace
            self.server = None

        async def disconnect(self, sid: str) -> None:  # pragma: no cover
            return None


# Late-bound imports to keep the namespace importable even when the
# downstream services are not installed (e.g. lightweight unit tests
# that only exercise the lifecycle handlers from task 5.7).
try:  # pragma: no cover - import guarded for environments without shared deps
    from shared.protocol.codec import validate_data as _validate_data
    from shared.protocol.errors import ProtocolError as _ProtocolError
except Exception:  # pragma: no cover
    _validate_data = None  # type: ignore[assignment]

    class _ProtocolError(ValueError):  # type: ignore[no-redef]
        """Fallback used only when the shared protocol module is missing."""


# Default namespace name; the spec mandates ``/client``.
DEFAULT_NAMESPACE: str = "/client"

# Operator-only events that must be rejected on the ``/client`` namespace
# (design.md - "Operator-only commands"; Req 13.4).
OPERATOR_ONLY_EVENTS: Tuple[str, ...] = (
    "lock",
    "unlock",
    "force_logout",
    "force_fullscreen",
    "notification",
)


class ClientNamespace(_AsyncNamespaceBase):
    """Async Socket.IO namespace for Client_App connections.

    Parameters
    ----------
    auth_service:
        Service exposing ``verify_machine_token(token) -> int | None``.
    vpn_detector:
        Service exposing ``resolve_ip``, ``upsert_pending`` and ``bind``.
    presence_tracker:
        Service exposing ``on_connect(mamay)`` / ``on_disconnect(mamay)``.
    log_service:
        Service exposing ``append(action, target_type, target_id, actor,
        details)``.
    namespace:
        Override only useful in tests; defaults to ``/client``.
    heartbeat_timeout:
        Number of seconds of silence after which a connection is treated
        as lost. Defaults to 45 (Req 4.5).
    time_func:
        Monotonic time source; defaults to :func:`time.monotonic`. Tests
        inject a controllable clock so the watchdog logic can be exercised
        deterministically.
    logger:
        Optional :mod:`logging` logger.
    """

    HEARTBEAT_INTERVAL: int = 15  # seconds (Req 4.5)
    HEARTBEAT_TIMEOUT: int = 45   # seconds (Req 4.5)

    def __init__(
        self,
        auth_service: Any,
        vpn_detector: Any,
        presence_tracker: Any,
        log_service: Any,
        *,
        session_manager: Optional[Any] = None,
        order_service: Optional[Any] = None,
        support_service: Optional[Any] = None,
        lock_controller: Optional[Any] = None,
        realtime_server: Optional[Any] = None,
        namespace: str = DEFAULT_NAMESPACE,
        heartbeat_timeout: Optional[int] = None,
        time_func: Optional[Any] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        super().__init__(namespace)
        self._auth = auth_service
        self._vpn = vpn_detector
        self._presence = presence_tracker
        self._log = log_service
        # Task 9.1 collaborators. Each one is optional so unit tests
        # for the lifecycle handlers (task 5.7) can construct the
        # namespace without wiring the full services graph.
        self._sessions_mgr = session_manager
        self._order_service = order_service
        self._support_service = support_service
        self._lock_controller = lock_controller
        self._rt = realtime_server
        self._timeout: int = int(
            heartbeat_timeout if heartbeat_timeout is not None else self.HEARTBEAT_TIMEOUT
        )
        self._time = time_func or time.monotonic
        self._log_logger = logger or logging.getLogger(__name__)

        # Per-sid bookkeeping:
        #   sid -> {"mamay": int, "ip": str, "last_heartbeat": float,
        #           "makhachhang": int | None, "maphien": int | None}
        self._sessions: Dict[str, Dict[str, Any]] = {}

        # Optional watchdog task started via :meth:`start_watchdog`.
        self._watchdog_task: Optional[asyncio.Task] = None

    # ------------------------------------------------------------------
    # Public introspection helpers (used by tests and the operator
    # namespace to look up per-sid context).
    # ------------------------------------------------------------------
    def session_for(self, sid: str) -> Optional[Dict[str, Any]]:
        """Return the in-memory session dict for ``sid`` or ``None``."""
        sess = self._sessions.get(sid)
        return None if sess is None else dict(sess)

    def mamay_for(self, sid: str) -> Optional[int]:
        """Return the resolved ``MAMAY`` for ``sid`` or ``None``."""
        sess = self._sessions.get(sid)
        return None if sess is None else int(sess["mamay"])

    @property
    def active_sids(self) -> Tuple[str, ...]:
        """Snapshot of every currently-tracked sid."""
        return tuple(self._sessions.keys())

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------
    async def on_connect(self, sid: str, environ: Any, auth: Any = None) -> bool:
        """Authenticate and bind a Client_App connection.

        Returns ``True`` on success and ``False`` to refuse the
        connection. The python-socketio runtime translates ``False`` /
        :class:`socketio.exceptions.ConnectionRefusedError` into a
        ``connect_error`` event on the client side.
        """
        token = self._extract_token(auth)
        ip = self._extract_ip(environ)
        print(f"[DEBUG] on_connect called: sid={sid}, ip={ip}, token={'YES' if token else 'NO'}")

        mamay: Optional[int] = None
        try:
            mamay = await self._auth.verify_machine_token(token)
        except Exception:
            self._log_logger.exception(
                "client_namespace: verify_machine_token raised for sid=%s ip=%s",
                sid,
                ip,
            )
            mamay = None

        if mamay is None:
            await self._safe_log(
                action="CONNECTION_REJECTED",
                target_type="REALTIME_CHANNEL",
                target_id=None,
                actor={"type": "SYSTEM", "id": None, "name": "client_namespace"},
                details={
                    "ip": ip,
                    "reason": "invalid_machine_token" if token else "missing_machine_token",
                    "sid": sid,
                },
            )
            return False

        # Resolve the source IP. When unknown, ask VPNDetector to create a
        # pending registration row so the operator can confirm it later.
        resolved: Optional[int] = None
        try:
            resolved = await self._vpn.resolve_ip(ip)
        except Exception:
            self._log_logger.exception(
                "client_namespace: resolve_ip raised for ip=%s", ip
            )
            resolved = None
        if resolved is None and ip:
            try:
                await self._vpn.upsert_pending(ip, self._default_name_for(ip))
            except Exception:
                self._log_logger.exception(
                    "client_namespace: upsert_pending raised for ip=%s", ip
                )

        # Bind the socket to room ``machine:<MAMAY>`` (delegates to
        # RealtimeServer.bind_machine via VPNDetector.bind) and notify the
        # presence tracker.
        try:
            await self._vpn.bind(sid, ip, mamay)
        except Exception:
            self._log_logger.exception(
                "client_namespace: vpn.bind raised for sid=%s mamay=%s",
                sid,
                mamay,
            )

        try:
            await self._presence.on_connect(int(mamay))
        except Exception:
            self._log_logger.exception(
                "client_namespace: presence.on_connect raised for mamay=%s", mamay
            )

        self._sessions[sid] = {
            "mamay": int(mamay),
            "ip": ip,
            "last_heartbeat": self._time(),
            "makhachhang": None,
            "maphien": None,
        }
        return True

    async def on_disconnect(self, sid: str) -> None:
        """Forget ``sid`` and notify :class:`PresenceTracker`."""
        sess = self._sessions.pop(sid, None)
        if sess is None:
            return
        try:
            await self._presence.on_disconnect(int(sess["mamay"]))
        except Exception:
            self._log_logger.exception(
                "client_namespace: presence.on_disconnect raised for mamay=%s",
                sess["mamay"],
            )

    async def on_heartbeat(self, sid: str, data: Any = None) -> None:
        """Refresh the last-heartbeat timestamp for ``sid``."""
        sess = self._sessions.get(sid)
        if sess is None:
            return
        sess["last_heartbeat"] = self._time()

    # ------------------------------------------------------------------
    # Operator-only command guards (Req 13.4)
    # ------------------------------------------------------------------
    async def on_lock(self, sid: str, data: Any = None) -> None:
        await self._reject_operator_event(sid, "lock", data)

    async def on_unlock(self, sid: str, data: Any = None) -> None:
        await self._reject_operator_event(sid, "unlock", data)

    async def on_force_logout(self, sid: str, data: Any = None) -> None:
        await self._reject_operator_event(sid, "force_logout", data)

    async def on_force_fullscreen(self, sid: str, data: Any = None) -> None:
        await self._reject_operator_event(sid, "force_fullscreen", data)

    async def on_notification(self, sid: str, data: Any = None) -> None:
        await self._reject_operator_event(sid, "notification", data)

    async def _reject_operator_event(
        self, sid: str, event: str, data: Any
    ) -> None:
        """Log ``UNAUTHORIZED_COMMAND`` and drop ``event``."""
        sess = self._sessions.get(sid) or {}
        await self._safe_log(
            action="UNAUTHORIZED_COMMAND",
            target_type="REALTIME_CHANNEL",
            target_id=sess.get("mamay"),
            actor={"type": "SYSTEM", "id": None, "name": "client_namespace"},
            details={
                "event": event,
                "sid": sid,
                "ip": sess.get("ip"),
                "namespace": self.namespace,
            },
        )

    # ------------------------------------------------------------------
    # Inbound message dispatch (task 9.1, Req 7.1-7.8, 4.4, 5.2)
    # ------------------------------------------------------------------
    async def on_login_request(self, sid: str, data: Any = None) -> None:
        """Handle ``login_request`` -> reply ``login_response``.

        Verifies the customer credentials via :class:`AuthService`. On
        success and ``SODU > 0`` starts a session via
        :class:`SessionManager` and replies with ``ok=true`` plus the
        frozen ``dongiagio`` (Req 7.3). On ``SODU <= 0`` replies
        ``ok=false, reason='deposit_required'`` (Req 7.4). On invalid
        credentials replies ``ok=false`` with the auth-service reason
        (Req 7.2).
        """
        sess = self._sessions.get(sid)
        if sess is None:
            return  # sid not tracked - ignore
        payload = await self._validate_inbound(sid, "login_request", data)
        if payload is None:
            return

        username = str(payload.get("username", ""))
        password = str(payload.get("password", ""))

        try:
            auth_result = await self._auth.verify_customer(username, password)
        except Exception:
            self._log_logger.exception(
                "client_namespace: verify_customer raised for sid=%s", sid
            )
            await self._reply(sid, "login_response", {
                "ok": False,
                "reason": "internal_error",
            })
            return

        if not getattr(auth_result, "ok", False):
            reason = getattr(auth_result, "reason", None) or "invalid_credentials"
            await self._reply(sid, "login_response", {
                "ok": False,
                "reason": str(reason),
            })
            return

        makhachhang = int(getattr(auth_result, "makhachhang"))
        hoten = getattr(auth_result, "hoten", None) or ""
        mamay = int(sess["mamay"])

        # Start the session. ``SessionManager.start`` re-reads SODU and
        # raises ``DepositRequiredError`` when balance is non-positive
        # (Req 7.4); other domain errors are surfaced as a generic
        # failure reason on the reply.
        if self._sessions_mgr is None:
            await self._reply(sid, "login_response", {
                "ok": False,
                "reason": "session_manager_unavailable",
            })
            return

        try:
            start = await self._sessions_mgr.start(makhachhang, mamay)
        except Exception as exc:
            reason = self._classify_session_start_error(exc)
            self._log_logger.info(
                "client_namespace: session start failed for sid=%s reason=%s",
                sid,
                reason,
            )
            await self._reply(sid, "login_response", {
                "ok": False,
                "reason": reason,
            })
            return

        # Track the customer / session in the per-sid bookkeeping so
        # ``logout_request`` can find the active session (Req 7.8).
        sess["makhachhang"] = makhachhang
        sess["maphien"] = int(getattr(start, "maphien"))

        # Bind the customer room so ``balance_update`` / ``notification``
        # fan-outs reach this client (Req 6.4, 6.1).
        if self._rt is not None:
            try:
                await self._rt.bind_customer(makhachhang, sid)
            except Exception:
                self._log_logger.exception(
                    "client_namespace: bind_customer failed for sid=%s", sid
                )

        reply: Dict[str, Any] = {
            "ok": True,
            "maphien": int(getattr(start, "maphien")),
            "dongiagio": _decimal_to_number(getattr(start, "dongiagio")),
            "sodu": _decimal_to_number(getattr(start, "sodu")),
        }
        if hoten:
            reply["hoten"] = str(hoten)
        await self._reply(sid, "login_response", reply)

    async def on_order_request(self, sid: str, data: Any = None) -> None:
        """Handle ``order_request`` -> reply ``order_response`` (Req 7.6)."""
        sess = self._sessions.get(sid)
        if sess is None:
            return
        if self._order_service is None:
            return
        payload = await self._validate_inbound(sid, "order_request", data)
        if payload is None:
            return

        makhachhang = sess.get("makhachhang")
        maphien = sess.get("maphien")
        if not makhachhang:
            # Not logged in - drop the message; the client will only
            # send ``order_request`` once it sees ``login_response``.
            return

        items = payload.get("items") or []
        try:
            result = await self._order_service.create(
                int(makhachhang), int(maphien) if maphien else None, items
            )
        except Exception as exc:
            self._log_logger.info(
                "client_namespace: order_service.create failed: %s", exc
            )
            return

        await self._reply(sid, "order_response", {
            "madondichvu": int(getattr(result, "madondichvu")),
            "total": _decimal_to_number(getattr(result, "total")),
            "status": str(getattr(result, "status", "ĐÃ GỌI")),
        })

    async def on_support_request(self, sid: str, data: Any = None) -> None:
        """Handle ``support_request`` -> reply ``support_ack`` (Req 7.7)."""
        sess = self._sessions.get(sid)
        if sess is None:
            return
        if self._support_service is None:
            return
        payload = await self._validate_inbound(sid, "support_request", data)
        if payload is None:
            return

        makhachhang = sess.get("makhachhang")
        if not makhachhang:
            return

        body = str(payload.get("body", ""))
        try:
            ticket_id = await self._support_service.submit(
                int(makhachhang), int(sess["mamay"]), body
            )
        except Exception as exc:
            self._log_logger.info(
                "client_namespace: support_service.submit failed: %s", exc
            )
            return

        await self._reply(sid, "support_ack", {"ticket_id": str(ticket_id)})

    async def on_logout_request(self, sid: str, data: Any = None) -> None:
        """Handle ``logout_request`` -> reply ``logout_response`` (Req 7.8)."""
        sess = self._sessions.get(sid)
        if sess is None:
            return
        # ``logout_request`` carries no payload but the schema mandates
        # an empty object; validate when possible to catch malformed
        # clients early (Req 4.4).
        await self._validate_inbound(sid, "logout_request", data)

        maphien = sess.get("maphien")
        if maphien is None or self._sessions_mgr is None:
            return

        try:
            final_cost = await self._sessions_mgr.end(int(maphien), reason="logout_request")
        except Exception as exc:
            self._log_logger.info(
                "client_namespace: session_manager.end failed: %s", exc
            )
            return

        mahoadon: Optional[int] = None
        last_invoice = getattr(self._sessions_mgr, "last_invoice_for_session", None)
        if callable(last_invoice):
            try:
                mahoadon = last_invoice(int(maphien))
            except Exception:
                mahoadon = None

        # Drop per-sid customer/session bookkeeping so subsequent
        # messages (other than a fresh ``login_request``) are ignored.
        sess["makhachhang"] = None
        sess["maphien"] = None

        reply: Dict[str, Any] = {
            "final_cost": _decimal_to_number(final_cost),
            # ``mahoadon`` is required by the schema; when the repository
            # did not surface an id we fall back to ``0`` so the reply
            # is still well-formed and the client can render it.
            "mahoadon": int(mahoadon) if mahoadon is not None else 0,
        }
        await self._reply(sid, "logout_response", reply)

    async def on_command_ack(self, sid: str, data: Any = None) -> None:
        """Handle ``command_ack`` -> resolve the lock-controller future (Req 5.2)."""
        if sid not in self._sessions:
            return
        if self._lock_controller is None:
            return
        payload = await self._validate_inbound(sid, "command_ack", data)
        if payload is None:
            return
        command_id = payload.get("command_id")
        status = payload.get("status", "ok")
        if not isinstance(command_id, str) or not command_id:
            return
        try:
            self._lock_controller.resolve_ack(str(command_id), str(status))
        except Exception:
            self._log_logger.exception(
                "client_namespace: lock_controller.resolve_ack raised"
            )

    # ------------------------------------------------------------------
    # Helpers for inbound dispatch
    # ------------------------------------------------------------------
    async def _validate_inbound(
        self, sid: str, msg_type: str, data: Any
    ) -> Optional[Dict[str, Any]]:
        """Validate ``data`` against the JSON Schema for ``msg_type``.

        Returns the validated payload on success, or ``None`` after
        writing an ``INVALID_MESSAGE`` log row when validation fails
        (Req 4.4). The caller MUST treat ``None`` as "drop the message".
        """
        if _validate_data is None:
            # Shared protocol module is unavailable - fall back to a
            # permissive ``dict`` coercion so unit tests that do not
            # exercise the full stack still work.
            if data is None:
                return {}
            if isinstance(data, dict):
                return dict(data)
            return None
        try:
            return _validate_data(msg_type, data)
        except _ProtocolError as exc:
            sess = self._sessions.get(sid) or {}
            await self._safe_log(
                action="INVALID_MESSAGE",
                target_type="REALTIME_CHANNEL",
                target_id=sess.get("mamay"),
                actor={"type": "SYSTEM", "id": None, "name": "client_namespace"},
                details={
                    "sid": sid,
                    "type": msg_type,
                    "reason": str(exc),
                },
            )
            return None

    async def _reply(self, sid: str, event: str, data: Dict[str, Any]) -> None:
        """Emit ``event`` to ``sid`` only.

        Tries the underlying :class:`socketio.AsyncServer` first; falls
        back to ``RealtimeServer.emit_to_machine`` (one-to-one is good
        enough because each ``MAMAY`` has at most one connected sid).
        """
        # Preferred path: ``self.emit`` is provided by
        # :class:`socketio.AsyncNamespace` and routes the event to the
        # exact ``sid`` via the ``room=sid`` shortcut.
        try:
            emit = getattr(self, "emit", None)
            if callable(emit):
                await emit(event, data, room=sid)  # type: ignore[misc]
                return
        except Exception:
            self._log_logger.exception(
                "client_namespace: emit %s to sid=%s failed", event, sid
            )
        # Fallback for environments without the python-socketio runtime
        # (e.g. unit tests that only wire ``RealtimeServer``).
        sess = self._sessions.get(sid)
        if sess is None or self._rt is None:
            return
        try:
            await self._rt.emit_to_machine(int(sess["mamay"]), event, data)
        except Exception:
            self._log_logger.exception(
                "client_namespace: realtime emit %s failed", event
            )

    @staticmethod
    def _classify_session_start_error(exc: BaseException) -> str:
        """Map ``SessionManager.start`` exceptions to a reply ``reason``."""
        # Importing inline keeps the module importable when the session
        # manager is missing (e.g. minimal unit tests).
        try:
            from server.app.services.session_manager import (
                DepositRequiredError,
                MachineBusyError,
                PriceMissingError,
                CustomerNotFoundError,
                MachineNotFoundError,
            )
        except Exception:
            DepositRequiredError = MachineBusyError = PriceMissingError = (
                CustomerNotFoundError
            ) = MachineNotFoundError = ()  # type: ignore[assignment]
        if DepositRequiredError and isinstance(exc, DepositRequiredError):
            return "deposit_required"
        if MachineBusyError and isinstance(exc, MachineBusyError):
            return "machine_busy"
        if PriceMissingError and isinstance(exc, PriceMissingError):
            return "price_missing"
        if CustomerNotFoundError and isinstance(exc, CustomerNotFoundError):
            return "user_not_found"
        if MachineNotFoundError and isinstance(exc, MachineNotFoundError):
            return "machine_not_found"
        return "internal_error"

    # ------------------------------------------------------------------
    # Heartbeat watchdog
    # ------------------------------------------------------------------
    async def check_stale(self, now: Optional[float] = None) -> Tuple[str, ...]:
        """Force-disconnect every sid whose heartbeat is older than the timeout.

        Returns the tuple of sids that were evicted. Exposed as a public
        helper so tests can drive the watchdog deterministically without
        spinning up an asyncio scheduler.
        """
        current = now if now is not None else self._time()
        stale: list[str] = []
        for sid, sess in list(self._sessions.items()):
            if current - sess["last_heartbeat"] > self._timeout:
                stale.append(sid)

        for sid in stale:
            sess = self._sessions.pop(sid, None)
            if sess is None:
                continue
            try:
                await self._presence.on_disconnect(int(sess["mamay"]))
            except Exception:
                self._log_logger.exception(
                    "client_namespace: presence.on_disconnect raised during watchdog"
                )
            await self._force_disconnect(sid)
        return tuple(stale)

    async def _force_disconnect(self, sid: str) -> None:
        """Best-effort socket disconnect; never raises."""
        try:
            await self.disconnect(sid)  # type: ignore[misc]
        except Exception:
            # ``disconnect`` requires ``self.server`` to be wired by the
            # Socket.IO runtime. In tests / off-runtime calls we simply
            # ignore the failure - the sid has already been evicted from
            # bookkeeping, and PresenceTracker has been notified.
            self._log_logger.debug(
                "client_namespace: disconnect(%s) failed; ignoring",
                sid,
                exc_info=True,
            )

    def start_watchdog(
        self, interval: float = 5.0
    ) -> "asyncio.Task[None]":
        """Schedule :meth:`_watchdog_loop` on the running event loop.

        The watchdog wakes every ``interval`` seconds and calls
        :meth:`check_stale`. ``interval`` defaults to 5 seconds so the
        45-second timeout is honoured within at most one extra tick.
        """
        if self._watchdog_task is not None and not self._watchdog_task.done():
            return self._watchdog_task
        loop = asyncio.get_event_loop()
        self._watchdog_task = loop.create_task(self._watchdog_loop(interval))
        return self._watchdog_task

    async def stop_watchdog(self) -> None:
        """Cancel the watchdog task if it is running."""
        task = self._watchdog_task
        if task is None:
            return
        self._watchdog_task = None
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):
            pass

    async def _watchdog_loop(self, interval: float) -> None:
        try:
            while True:
                await asyncio.sleep(interval)
                await self.check_stale()
        except asyncio.CancelledError:
            raise

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_token(auth: Any) -> Optional[str]:
        """Extract ``machine_token`` from the auth payload safely."""
        if not isinstance(auth, dict):
            return None
        token = auth.get("machine_token")
        if not isinstance(token, str):
            return None
        token = token.strip()
        return token or None

    @staticmethod
    def _extract_ip(environ: Any) -> str:
        """Extract the source IP from the WSGI ``environ`` dict.

        Falls back to an empty string when ``environ`` is ``None`` or
        does not contain ``REMOTE_ADDR``.
        """
        if not isinstance(environ, dict):
            return ""
        ip = environ.get("REMOTE_ADDR")
        return str(ip) if ip else ""

    @staticmethod
    def _default_name_for(ip: str) -> str:
        """Return the placeholder ``TENMAY`` used for pending registrations."""
        return f"PENDING-{ip}" if ip else "PENDING"

    async def _safe_log(self, **kwargs: Any) -> None:
        """Append a log row, swallowing exceptions so the connect path is robust."""
        try:
            await self._log.append(**kwargs)
        except Exception:
            self._log_logger.exception(
                "client_namespace: log_service.append raised for action=%s",
                kwargs.get("action"),
            )


__all__ = ["ClientNamespace", "OPERATOR_ONLY_EVENTS", "DEFAULT_NAMESPACE"]


def _decimal_to_number(value: Any) -> float:
    """Convert ``Decimal`` / numeric values to a JSON-Schema-friendly number.

    The ``login_response``, ``order_response`` and ``logout_response``
    schemas declare numeric fields as ``"type": "number"``; jsonschema
    treats ``Decimal`` as non-numeric, so we coerce explicitly. Values
    that are already ``int`` / ``float`` pass through unchanged.
    """
    if value is None:
        return 0.0
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (int, float)):
        return value
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
