"""SocketClient - asynchronous Socket.IO wrapper for Client_App.

Implements task 10.2 of the ``game-cafe-system-revamp`` spec:

* Wrap :class:`socketio.AsyncClient` and expose Qt signals for every
  inbound realtime event used by the client (``playtime_update``,
  ``balance_update``, ``notification``, ``lock``, ``unlock``,
  ``force_logout``, ``force_fullscreen``) plus a connection
  ``connection_changed`` signal.
* Authenticate the connection with the per-machine token loaded from
  the token file pointed to by :class:`client.config.settings.ClientConfig`
  (Req 4.7 / 12.2).  The class refuses to start when the token is
  missing by raising :class:`MachineTokenMissingError`; ``client/main.py``
  translates that exception into ``sys.exit(2)``.
* Reconnect on failure using the exponential backoff schedule
  ``delay(n) = clamp(2 * 2**(n-1), 2, 30)`` defined in task 5.7
  (Req 4.6).  The helper :func:`reconnect_delay` is exported so the
  server-side reconnect logic and the property test in task 5.8 can
  reuse the exact same formula.

Design notes
------------

* Signal payloads are plain ``dict`` objects.  The server publishes
  every realtime message as a JSON object whose ``data`` field carries
  the type-specific payload; we forward that ``data`` payload to the
  Qt slots verbatim so the controllers in ``client/app/controllers/``
  can mutate ``ClientState`` through its ``apply_*`` methods without
  any extra unpacking.
* ``connection_changed`` emits one of the ``CONNECTION_*`` strings
  defined in :mod:`client.app.models.client_state`.  This keeps the
  Qt-side state machine in sync with the value the lock screen renders.
* The Qt import tries ``PyQt5`` first (mandated by the design and the
  server-side ``requirements.txt``) and silently falls back to
  ``PyQt6`` when only PyQt6 is installed.  Both bindings expose the
  exact same ``QObject`` / ``pyqtSignal`` API that we use.  When no Qt
  binding is available (e.g. in headless CI) we substitute a minimal
  in-process signal shim so unit tests can still exercise the wrapper.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from pathlib import Path
from typing import Any, Awaitable, Callable, Mapping, Optional, Union

import socketio

from client.config.settings import validate_token_file


# ---------------------------------------------------------------------------
# Qt compatibility shim
# ---------------------------------------------------------------------------
# The design document and the server-side ``requirements.txt`` pin PyQt5.
# The legacy client code base still imports PyQt6 in places and headless
# CI installs neither.  We therefore probe the bindings in priority order
# and fall back to a tiny stub that exposes only the API surface this
# module needs (``QObject`` constructor + class-level ``pyqtSignal``).
try:  # pragma: no cover - import probing exercised indirectly by tests
    from PyQt5.QtCore import QObject, pyqtSignal  # type: ignore
    _QT_BINDING = "PyQt5"
except Exception:  # pragma: no cover
    try:
        from PyQt6.QtCore import QObject, pyqtSignal  # type: ignore
        _QT_BINDING = "PyQt6"
    except Exception:
        _QT_BINDING = "stub"

        class _BoundStubSignal:
            """Minimal Qt-style signal used when no Qt binding is installed."""

            __slots__ = ("_handlers",)

            def __init__(self) -> None:
                self._handlers: list[Callable[..., Any]] = []

            def connect(self, slot: Callable[..., Any]) -> None:
                self._handlers.append(slot)

            def disconnect(self, slot: Optional[Callable[..., Any]] = None) -> None:
                if slot is None:
                    self._handlers.clear()
                    return
                try:
                    self._handlers.remove(slot)
                except ValueError:
                    pass

            def emit(self, *args: Any) -> None:
                for handler in list(self._handlers):
                    handler(*args)

        class pyqtSignal:  # type: ignore[no-redef]
            """Descriptor-based stub mimicking ``PyQt5.QtCore.pyqtSignal``."""

            def __init__(self, *types: Any) -> None:  # noqa: ARG002 - types ignored
                self._types = types
                self._attr_name: Optional[str] = None

            def __set_name__(self, owner: type, name: str) -> None:  # noqa: D401
                self._attr_name = f"__stub_signal_{name}"

            def __get__(self, instance: Any, owner: type) -> Any:
                if instance is None:
                    return self
                attr = self._attr_name or f"__stub_signal_{id(self)}"
                bound = instance.__dict__.get(attr)
                if bound is None:
                    bound = _BoundStubSignal()
                    instance.__dict__[attr] = bound
                return bound

        class QObject:  # type: ignore[no-redef]
            """Minimal QObject stand-in supporting the no-arg constructor."""

            def __init__(self, *args: Any, **kwargs: Any) -> None:  # noqa: ARG002
                pass


# ---------------------------------------------------------------------------
# Public errors and helpers
# ---------------------------------------------------------------------------


class MachineTokenMissingError(RuntimeError):
    """Raised when the per-machine token file is missing or unreadable.

    ``client/main.py`` catches this exception, prints a diagnostic and
    exits with status code 2 (Req 12.2).  The class lives here so that
    every consumer of :class:`SocketClient` shares one symbol.
    """


# Connection-status strings emitted on the ``connection_changed`` signal.
# These mirror the constants in :mod:`client.app.models.client_state` so
# that controllers can pass them straight to ``ClientState.apply_connection_change``.
CONNECTION_DISCONNECTED = "disconnected"
CONNECTION_CONNECTING = "connecting"
CONNECTION_CONNECTED = "connected"
CONNECTION_ERROR = "error"


_MIN_RECONNECT_DELAY = 2
_MAX_RECONNECT_DELAY = 30


def reconnect_delay(attempt: int) -> int:
    """Return the reconnect backoff delay (seconds) for ``attempt`` (1-based).

    Implements ``delay(n) = clamp(2 * 2**(n-1), 2, 30)`` as specified in
    task 5.7 / Req 4.6.  Attempt numbers below 1 are treated as 1 so that
    the helper is total over all integers.
    """
    if attempt < 1:
        attempt = 1
    raw = 2 * (2 ** (attempt - 1))
    if raw < _MIN_RECONNECT_DELAY:
        return _MIN_RECONNECT_DELAY
    if raw > _MAX_RECONNECT_DELAY:
        return _MAX_RECONNECT_DELAY
    return raw


# ---------------------------------------------------------------------------
# Realtime event -> Qt signal mapping
# ---------------------------------------------------------------------------

# Inbound events the client cares about.  Each entry maps the wire-level
# event name (matching the realtime message catalogue in design.md) to the
# attribute name of the ``SocketClient`` Qt signal that fires for it.
_EVENT_TO_SIGNAL: dict[str, str] = {
    "playtime_update": "playtime_update",
    "balance_update": "balance_update",
    "notification": "notification",
    "lock": "lock_command",
    "unlock": "unlock_command",
    "force_logout": "force_logout",
    "force_fullscreen": "force_fullscreen",
    "login_response": "login_response",
    "logout_response": "logout_response",
}


# ---------------------------------------------------------------------------
# SocketClient
# ---------------------------------------------------------------------------


_SioFactory = Callable[..., "socketio.AsyncClient"]


class SocketClient(QObject):
    """Async Socket.IO wrapper exposing Qt signals for every inbound event.

    Parameters
    ----------
    host:
        Server host (typically the operator machine's Radmin VPN IP).
    port:
        Realtime channel TCP port (default ``9999``).
    machine_token:
        Plain-text token issued by ``Auth_Service.issue_machine_token`` and
        previously written to the local token file.  May not be ``None`` or
        empty; pass through :meth:`from_token_file` to load from disk and
        get the standard "missing file -> exit code 2" semantics.
    namespace:
        Socket.IO namespace, defaults to ``"/client"`` per the design.
    client_factory:
        Optional override used by tests to inject a fake
        :class:`socketio.AsyncClient`.  When ``None``, the real
        ``socketio.AsyncClient`` is constructed with reconnection turned
        off (we drive reconnects ourselves with :func:`reconnect_delay`).
    """

    # Qt signals - one per inbound realtime event the client renders, plus
    # ``connection_changed`` for the lock-screen status indicator.
    playtime_update = pyqtSignal(dict)
    balance_update = pyqtSignal(dict)
    notification = pyqtSignal(dict)
    lock_command = pyqtSignal(dict)
    unlock_command = pyqtSignal(dict)
    force_logout = pyqtSignal(dict)
    force_fullscreen = pyqtSignal(dict)
    login_response = pyqtSignal(dict)
    logout_response = pyqtSignal(dict)
    connection_changed = pyqtSignal(str)

    def __init__(
        self,
        host: str,
        port: Union[int, str],
        machine_token: str,
        *,
        namespace: str = "/client",
        client_factory: Optional[_SioFactory] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        super().__init__()

        if not machine_token or not str(machine_token).strip():
            raise MachineTokenMissingError(
                "machine_token is required; client refuses to start without one"
            )

        if not host:
            raise ValueError("host is required")
        try:
            port_int = int(port)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"port must be an integer, got {port!r}") from exc

        self._host: str = str(host)
        self._port: int = port_int
        self._token: str = str(machine_token).strip()
        self._namespace: str = namespace
        self._log: logging.Logger = logger or logging.getLogger(__name__)

        # Reconnection state.
        self._stopped: bool = False
        self._attempt: int = 0
        self._connection_status: str = CONNECTION_DISCONNECTED
        self._run_task: Optional[asyncio.Task[None]] = None

        # Build the underlying Socket.IO client.  Reconnection is disabled
        # because we own the backoff (Req 4.6) so the schedule is auditable
        # and matches the property test in task 5.8.
        factory: _SioFactory = client_factory or (
            lambda: socketio.AsyncClient(reconnection=False)
        )
        self._sio = factory()
        self._register_handlers()

    # ------------------------------------------------------------------
    # Construction helpers
    # ------------------------------------------------------------------

    @classmethod
    def from_token_file(
        cls,
        host: str,
        port: Union[int, str],
        token_path: Union[str, Path, None],
        **kwargs: Any,
    ) -> "SocketClient":
        """Build a :class:`SocketClient` reading the token from ``token_path``.

        Validates the file using
        :func:`client.config.settings.validate_token_file`.  When the file
        is missing or unreadable, raises :class:`MachineTokenMissingError`
        so ``client/main.py`` can map the failure to exit code 2.
        """
        result = validate_token_file(token_path)
        if not result.ok:
            raise MachineTokenMissingError(
                result.error or f"Machine token file is invalid: {token_path!r}"
            )
        token = Path(str(token_path)).read_text(encoding="utf-8").strip()
        if not token:
            raise MachineTokenMissingError(
                f"Machine token file is empty: {token_path!r}"
            )
        return cls(host=host, port=port, machine_token=token, **kwargs)

    # ------------------------------------------------------------------
    # Public properties
    # ------------------------------------------------------------------

    @property
    def url(self) -> str:
        """Connection URL derived from ``host`` and ``port``."""
        return f"http://{self._host}:{self._port}"

    @property
    def namespace(self) -> str:
        return self._namespace

    @property
    def connection_status(self) -> str:
        return self._connection_status

    @property
    def reconnect_attempts(self) -> int:
        return self._attempt

    # ------------------------------------------------------------------
    # Handler registration
    # ------------------------------------------------------------------

    def _register_handlers(self) -> None:
        """Wire Socket.IO event handlers to Qt signal emissions."""
        ns = self._namespace

        async def _on_connect() -> None:
            self._attempt = 0
            self._set_status(CONNECTION_CONNECTED)

        async def _on_disconnect(*_args: Any, **_kwargs: Any) -> None:
            self._set_status(CONNECTION_DISCONNECTED)

        async def _on_connect_error(*args: Any) -> None:
            # python-socketio passes the rejection reason here; we surface
            # the failure as ``CONNECTION_ERROR`` so the lock screen can
            # render a warning while the run loop schedules the next
            # backoff window.
            self._log.warning("Realtime connection error: %s", args)
            self._set_status(CONNECTION_ERROR)

        self._sio.on("connect", _on_connect, namespace=ns)
        self._sio.on("disconnect", _on_disconnect, namespace=ns)
        self._sio.on("connect_error", _on_connect_error, namespace=ns)

        for event_name, signal_name in _EVENT_TO_SIGNAL.items():
            self._sio.on(
                event_name,
                self._make_event_dispatcher(signal_name),
                namespace=ns,
            )

    def _make_event_dispatcher(self, signal_name: str) -> Callable[..., Awaitable[None]]:
        """Return an async handler that re-emits ``data`` via the Qt signal."""

        async def _dispatch(data: Any = None) -> None:
            payload: Mapping[str, Any]
            if data is None:
                payload = {}
            elif isinstance(data, Mapping):
                payload = dict(data)
            else:
                # Defensive: unexpected payload shape.  We still surface it
                # so the controller can log and ignore.
                payload = {"value": data}
            signal = getattr(self, signal_name)
            signal.emit(dict(payload))

        return _dispatch

    def _set_status(self, status: str) -> None:
        if self._connection_status == status:
            return
        self._connection_status = status
        self.connection_changed.emit(status)

    # ------------------------------------------------------------------
    # Send helpers (used by AppController)
    # ------------------------------------------------------------------

    async def emit(self, event: str, data: Optional[Mapping[str, Any]] = None) -> None:
        """Forward an outbound event to the server on the bound namespace."""
        await self._sio.emit(event, data=dict(data or {}), namespace=self._namespace)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def connect(self) -> None:
        """Open the realtime connection.

        Sends ``auth={"machine_token": <token>}`` so the server-side
        ``connect`` hook in ``client_namespace.py`` can verify the token
        and bind the connection to ``room machine:<MAMAY>`` (Req 4.7).
        Any error short-circuits to :meth:`run`'s backoff loop when the
        caller used :meth:`run` / :meth:`start_async`.
        """
        self._set_status(CONNECTION_CONNECTING)
        await self._sio.connect(
            self.url,
            namespaces=[self._namespace],
            auth={"machine_token": self._token},
        )

    async def disconnect(self) -> None:
        """Tear down the connection and stop the run loop."""
        self._stopped = True
        try:
            await self._sio.disconnect()
        except Exception:  # noqa: BLE001 - disconnect failures are informational
            self._log.debug("disconnect() raised; ignoring", exc_info=True)
        self._set_status(CONNECTION_DISCONNECTED)

    async def run(self) -> None:
        """Connect-and-wait loop with exponential backoff (Req 4.6).

        The first connection attempt happens immediately.  On any failure
        we wait :func:`reconnect_delay` seconds, then retry.  After the
        underlying ``wait()`` returns (server-side disconnect, network
        outage, ...) we increment the attempt counter and back off again
        until :meth:`disconnect` is called or the task is cancelled.
        """
        self._stopped = False
        while not self._stopped:
            self._attempt += 1
            try:
                await self.connect()
            except Exception as exc:  # noqa: BLE001 - need to catch every transport error
                self._log.warning(
                    "Realtime connect attempt %d failed: %s", self._attempt, exc
                )
                self._set_status(CONNECTION_ERROR)
                if self._stopped:
                    break
                await self._sleep(reconnect_delay(self._attempt))
                continue

            # Reset the attempt counter only after wait() returns; if the
            # connection drops mid-session we want backoff to start at the
            # base delay (2s) rather than immediately retrying.
            try:
                await self._sio.wait()
            except asyncio.CancelledError:
                raise
            except Exception:
                self._log.debug("wait() raised; treating as disconnect", exc_info=True)

            if self._stopped:
                break

            self._set_status(CONNECTION_DISCONNECTED)
            self._attempt += 1
            await self._sleep(reconnect_delay(self._attempt))

    async def _sleep(self, seconds: float) -> None:
        """Sleep helper - factored out so tests can patch easily."""
        await asyncio.sleep(seconds)

    def start_async(
        self,
        loop: Optional[asyncio.AbstractEventLoop] = None,
    ) -> "asyncio.Task[None]":
        """Schedule :meth:`run` on ``loop`` and return the resulting task.

        Designed for the qasync-driven Qt main loop in ``client/main.py``::

            qloop = qasync.QEventLoop(app)
            asyncio.set_event_loop(qloop)
            client.start_async()  # picks up the running qasync loop

        When called outside a running loop we use
        :func:`asyncio.get_event_loop` so the scheduling semantics match
        ``asyncio.ensure_future`` on the current thread.
        """
        if loop is None:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = asyncio.get_event_loop()
        if self._run_task is not None and not self._run_task.done():
            return self._run_task
        coro = self.run()
        # ``loop.create_task`` requires the loop to be running on the
        # current thread; ``ensure_future`` delegates to the right loop
        # without that constraint, which makes the helper friendlier for
        # qasync setups where the loop is constructed but not yet started.
        if inspect.iscoroutine(coro):
            self._run_task = asyncio.ensure_future(coro, loop=loop)
        else:  # pragma: no cover - defensive: run() is always a coroutine
            self._run_task = loop.create_task(coro)
        return self._run_task


__all__ = [
    "CONNECTION_CONNECTED",
    "CONNECTION_CONNECTING",
    "CONNECTION_DISCONNECTED",
    "CONNECTION_ERROR",
    "MachineTokenMissingError",
    "SocketClient",
    "reconnect_delay",
]
