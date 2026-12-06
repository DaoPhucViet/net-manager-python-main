"""AppController - Client-side wiring between socket, state and views.

Implements task 10.11 of the ``game-cafe-system-revamp`` spec.

Responsibilities
----------------

1. Connect every Qt signal exposed by :class:`client.app.socket.client.SocketClient`
   to the matching :class:`client.app.models.client_state.ClientState`
   mutation method and the matching view slot:

   * ``playtime_update``      -> ``state.apply_playtime_update`` + ``panel.update_from_state``
   * ``balance_update``       -> ``state.apply_balance_update``  + ``panel.update_from_state``
   * ``notification``         -> show toast (relayed via :pyattr:`toast_requested`)
   * ``lock_command``         -> ``state.apply_lock``            + show lock screen
   * ``unlock_command``       -> ``state.apply_unlock``          + show panel / lock screen
   * ``force_logout``         -> ``state.apply_force_logout``    + ``lock_screen.show()``
   * ``force_fullscreen``     -> ``lock_screen.apply_force_fullscreen``
   * ``connection_changed``   -> ``state.apply_connection_change`` + ``lock_screen.update_from_state``

2. Wire view-emitted signals to outbound socket events:

   * ``lock_screen.login_requested``   -> open the login dialog
   * ``login_dialog.submit_clicked``   -> ``socket.emit('login_request', ...)``
   * ``panel.logout_clicked``          -> ``socket.emit('logout_request')``
   * ``panel.order_clicked``           -> ``socket.emit('order_request', ...)``
   * ``panel.support_clicked``         -> ``socket.emit('support_request', ...)``

3. Refuse to leave the lock screen unless ``panel.has_logout_button()`` is
   ``True`` (Req 2.5 note).  The controller raises
   :class:`AppControllerWiringError` at construction time when the panel
   cannot guarantee a wired logout button so the application fails fast.

4. Fan a ``force_logout`` push out to the ClientState mutation, the
   login-dialog dismissal and the lock-screen presentation in a single
   synchronous tick so the view transition completes well within the
   2-second budget mandated by Req 5.5 / Req 6.6.

Qt binding
----------

The design pins PyQt5 (see ``server/requirements.txt``).  The stub
``QObject`` / ``pyqtSignal`` shim from
:mod:`client.app.socket.client` is used as a fall-back so unit tests
run on headless CI without any Qt binding installed.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from typing import Any, Iterable, Mapping, Optional

# Re-use the same Qt-binding probe as the socket client so the controller
# works under PyQt5 (preferred), PyQt6 (legacy) and the headless stub.
try:  # pragma: no cover - import probing exercised indirectly by tests
    from PyQt5.QtCore import QObject, pyqtSignal  # type: ignore

    _QT_BINDING = "PyQt5"
except Exception:  # pragma: no cover
    try:
        from PyQt6.QtCore import QObject, pyqtSignal  # type: ignore

        _QT_BINDING = "PyQt6"
    except Exception:
        # Re-export the lightweight stub baked into the socket client so
        # both modules agree on the public surface (``QObject`` +
        # ``pyqtSignal``).  Importing from there avoids duplicating the
        # shim definition here.
        from client.app.socket.client import QObject, pyqtSignal  # type: ignore

        _QT_BINDING = "stub"


from client.app.models.client_state import ClientState


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class AppControllerWiringError(RuntimeError):
    """Raised when the controller cannot guarantee a safe wiring.

    The most important wiring invariant is that the in-session panel
    exposes a logout button (Req 2.5 note); without it the customer
    could not end the session and the controller therefore refuses to
    leave the lock screen.
    """


# ---------------------------------------------------------------------------
# Outbound event names
# ---------------------------------------------------------------------------

# Outbound message types sent from view actions.  Match the realtime
# message catalogue in ``design.md``.
_LOGIN_REQUEST = "login_request"
_LOGOUT_REQUEST = "logout_request"
_ORDER_REQUEST = "order_request"
_SUPPORT_REQUEST = "support_request"


# ---------------------------------------------------------------------------
# AppController
# ---------------------------------------------------------------------------


class AppController(QObject):
    """Bridge between :class:`SocketClient`, :class:`ClientState` and the views.

    Parameters
    ----------
    state:
        Shared :class:`ClientState` instance.  Mutated by inbound socket
        signals; never mutated locally based on user input.
    socket:
        :class:`SocketClient` (or a compatible stub in tests).  Provides
        the eight Qt signals enumerated above.
    lock_screen:
        Fullscreen :class:`LockScreenView` shown while no customer is
        logged in.
    panel:
        :class:`InSessionPanelView` shown while a customer is logged in.
    login_dialog:
        :class:`LoginDialog` launched from the lock screen.
    """

    # Optional relay signal for toast widgets / status bars.  Carries the
    # raw ``notification`` payload so the renderer chooses the layout.
    toast_requested = pyqtSignal(dict)

    def __init__(
        self,
        state: ClientState,
        socket: Any,
        lock_screen: Any,
        panel: Any,
        login_dialog: Any,
        *,
        parent: Optional[QObject] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        super().__init__(parent) if parent is not None else super().__init__()

        if state is None:
            raise ValueError("AppController requires a ClientState")
        if socket is None:
            raise ValueError("AppController requires a SocketClient-compatible socket")
        if lock_screen is None:
            raise ValueError("AppController requires a LockScreenView")
        if panel is None:
            raise ValueError("AppController requires an InSessionPanelView")
        if login_dialog is None:
            raise ValueError("AppController requires a LoginDialog")

        self._state: ClientState = state
        self._socket = socket
        self._lock_screen = lock_screen
        self._panel = panel
        self._login_dialog = login_dialog
        self._log: logging.Logger = logger or logging.getLogger(__name__)

        # Refuse to wire anything if the panel cannot guarantee a working
        # logout button (Req 2.5 note).  The application is expected to
        # surface the failure to the operator and exit; constructing a
        # half-wired controller would let the lock screen be replaced by
        # a panel the customer cannot escape from.
        if not callable(getattr(panel, "has_logout_button", None)):
            raise AppControllerWiringError(
                "InSessionPanelView must implement has_logout_button()"
            )
        if not panel.has_logout_button():
            raise AppControllerWiringError(
                "InSessionPanelView is missing a wired logout button; "
                "refusing to leave the lock screen"
            )

        self._connect_socket_signals()
        self._connect_view_signals()

        # Show the lock screen at startup so the customer never sees a
        # bare desktop while the realtime channel is connecting.
        self._show_lock_screen()

    # ------------------------------------------------------------------
    # Wiring
    # ------------------------------------------------------------------

    def _connect_socket_signals(self) -> None:
        """Connect every :class:`SocketClient` Qt signal to a slot."""
        s = self._socket
        s.playtime_update.connect(self._on_playtime_update)
        s.balance_update.connect(self._on_balance_update)
        s.notification.connect(self._on_notification)
        s.lock_command.connect(self._on_lock)
        s.unlock_command.connect(self._on_unlock)
        s.force_logout.connect(self._on_force_logout)
        s.force_fullscreen.connect(self._on_force_fullscreen)
        s.connection_changed.connect(self._on_connection_changed)
        login_response = getattr(s, "login_response", None)
        if login_response is not None:
            login_response.connect(self._on_login_response)

    def _connect_view_signals(self) -> None:
        """Wire view signals to outbound socket emits."""
        self._lock_screen.login_requested.connect(self._on_login_requested)
        self._login_dialog.submit_clicked.connect(self._on_submit_credentials)
        self._panel.logout_clicked.connect(self._on_logout_clicked)
        self._panel.order_clicked.connect(self._on_order_clicked)
        self._panel.support_clicked.connect(self._on_support_clicked)

    # ------------------------------------------------------------------
    # Inbound socket slots
    # ------------------------------------------------------------------

    def _on_playtime_update(self, data: Mapping[str, Any]) -> None:
        """Apply ``playtime_update`` to state and refresh the panel."""
        self._state.apply_playtime_update(_as_mapping(data))
        self._panel.update_from_state(self._state)

    def _on_balance_update(self, data: Mapping[str, Any]) -> None:
        """Apply ``balance_update`` to state and refresh the panel."""
        self._state.apply_balance_update(_as_mapping(data))
        self._panel.update_from_state(self._state)

    def _on_notification(self, data: Mapping[str, Any]) -> None:
        """Relay ``notification`` payloads to the toast renderer."""
        # Track the last payload so tests / status bars can read it
        # synchronously, then re-emit on the public toast signal.
        self.last_notification = dict(_as_mapping(data))
        self.toast_requested.emit(dict(self.last_notification))

    def _on_lock(self, data: Mapping[str, Any]) -> None:
        """Apply ``lock`` to state and present the lock screen."""
        self._state.apply_lock(_as_mapping(data))
        self._show_lock_screen()

    def _on_unlock(self, data: Mapping[str, Any]) -> None:
        """Apply ``unlock`` to state and present the appropriate view."""
        self._state.apply_unlock(_as_mapping(data))
        if self._state.view == "PANEL":
            self._show_panel()
        else:
            # No customer bound -> stay on the lock screen so login can
            # restart the session.
            self._show_lock_screen()

    def _on_force_logout(self, data: Mapping[str, Any]) -> None:
        """Apply ``force_logout`` to state and return to the lock screen.

        Performed in three synchronous steps:

        1. clear the in-memory customer context via
           :pymeth:`ClientState.apply_force_logout`,
        2. dismiss the login dialog if it is visible,
        3. show / raise the lock screen.

        All three steps complete in a single Qt tick, so the 2-second
        budget mandated by Req 5.5 / Req 6.6 is met by construction.
        """
        self._state.apply_force_logout(_as_mapping(data))
        self._dismiss_login_dialog()
        self._show_lock_screen()

    def _on_force_fullscreen(self, data: Mapping[str, Any]) -> None:  # noqa: ARG002
        """Re-enter fullscreen and raise the lock screen."""
        apply = getattr(self._lock_screen, "apply_force_fullscreen", None)
        if callable(apply):
            apply()

    def _on_connection_changed(self, status: str) -> None:
        """Apply a connection-status change and refresh the lock screen."""
        try:
            self._state.apply_connection_change(str(status))
        except ValueError:
            # An unknown status string should not crash the controller;
            # log and keep the previously rendered state.
            self._log.warning("Ignoring unknown connection status: %r", status)
            return
        self._lock_screen.update_from_state()

    def _on_login_response(self, data: Mapping[str, Any]) -> None:
        """Handle ``login_response`` from server.

        On success (``ok=true``): apply session state, dismiss login dialog,
        show the in-session panel.
        On failure: show error in login dialog.
        """
        payload = dict(_as_mapping(data))
        ok = payload.get("ok", False)

        if ok:
            # Apply session info to state
            self._state.apply_login_response(payload)
            self._dismiss_login_dialog()
            self._show_panel()
        else:
            reason = payload.get("reason", "Đăng nhập thất bại")
            # Show error in login dialog
            set_error = getattr(self._login_dialog, "set_error", None)
            if callable(set_error):
                set_error(str(reason))

    # ------------------------------------------------------------------
    # View slots -> outbound socket emits
    # ------------------------------------------------------------------

    def _on_login_requested(self) -> None:
        """Show the login dialog when the lock-screen button is pressed."""
        # Reset any stale error / focus so the form is ready for input.
        clear = getattr(self._login_dialog, "clear_error", None)
        if callable(clear):
            clear()

        # ``QDialog.exec_`` blocks the UI thread; ``show`` is a non-blocking
        # presentation that lets the controller continue processing socket
        # signals.  Both are valid; we use ``show`` so a force_logout that
        # arrives while the dialog is open can dismiss it without the
        # event loop being parked in a modal exec call.
        show = getattr(self._login_dialog, "show", None)
        if callable(show):
            show()
        raise_ = getattr(self._login_dialog, "raise_", None)
        if callable(raise_):
            raise_()
        activate = getattr(self._login_dialog, "activateWindow", None)
        if callable(activate):
            activate()

    def _on_submit_credentials(self, username: str, password: str) -> None:
        """Forward submitted credentials as a ``login_request`` event."""
        self._dispatch_emit(
            _LOGIN_REQUEST,
            {"username": str(username or ""), "password": str(password or "")},
        )

    def _on_logout_clicked(self) -> None:
        """Forward a panel logout button click as a ``logout_request``."""
        self._dispatch_emit(_LOGOUT_REQUEST, {})

    def _on_order_clicked(self) -> None:
        """Forward an Order button click as an empty ``order_request``.

        The dedicated order dialog (out of scope for task 10.11) will
        eventually populate the ``items`` list.  Until then we send an
        empty payload so the server can answer with an appropriate
        ``order_response`` failure if it chooses to.
        """
        self._dispatch_emit(_ORDER_REQUEST, {"items": []})

    def _on_support_clicked(self) -> None:
        """Forward a Support button click as an empty ``support_request``."""
        self._dispatch_emit(_SUPPORT_REQUEST, {"body": ""})

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _dispatch_emit(self, event: str, data: Mapping[str, Any]) -> None:
        """Send ``event`` with ``data`` over the realtime channel.

        :class:`SocketClient.emit` is a coroutine; the controller runs in
        the Qt main thread driven by ``qasync``, so we schedule the
        coroutine on the running loop via :func:`asyncio.ensure_future`.

        For unit tests where ``socket.emit`` is a synchronous stub we
        accept whatever return value the stub produces and only schedule
        when the value is an awaitable coroutine.
        """
        try:
            result = self._socket.emit(event, dict(data))
        except Exception:  # noqa: BLE001 - emit failures are informational
            self._log.exception("emit(%s) failed", event)
            return

        if inspect.iscoroutine(result):
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = None
            if loop is not None and loop.is_running():
                asyncio.ensure_future(result, loop=loop)
            else:
                # No running loop (typical in unit tests).  Close the
                # coroutine cleanly to avoid a "coroutine was never
                # awaited" warning while still letting the test assert
                # against ``socket.emit`` recorded calls.
                result.close()

    def _show_lock_screen(self) -> None:
        """Present the lock screen, hiding the panel."""
        # Refresh the lock screen first so its labels reflect the latest
        # ClientState before it becomes visible.
        update = getattr(self._lock_screen, "update_from_state", None)
        if callable(update):
            update()

        _safe_call(self._panel, "hide")
        _safe_call(self._lock_screen, "show")
        _safe_call(self._lock_screen, "raise_")
        _safe_call(self._lock_screen, "activateWindow")

    def _show_panel(self) -> None:
        """Present the in-session panel.

        Refuses to leave the lock screen if the panel cannot guarantee
        a working logout button (Req 2.5 note).
        """
        if not self._panel.has_logout_button():
            self._log.error(
                "InSessionPanelView lost its logout button; staying on lock screen"
            )
            self._show_lock_screen()
            return

        update = getattr(self._panel, "update_from_state", None)
        if callable(update):
            update(self._state)

        _safe_call(self._lock_screen, "hide")
        _safe_call(self._panel, "show")
        _safe_call(self._panel, "raise_")
        _safe_call(self._panel, "activateWindow")

    def _dismiss_login_dialog(self) -> None:
        """Close the login dialog if it is currently visible."""
        is_visible = getattr(self._login_dialog, "isVisible", None)
        if callable(is_visible) and not is_visible():
            return
        # Prefer ``reject`` so any modal exec_() returns a cancel result;
        # fall back to ``hide`` for stub dialogs that lack the slot.
        reject = getattr(self._login_dialog, "reject", None)
        if callable(reject):
            try:
                reject()
                return
            except Exception:  # noqa: BLE001 - never let cleanup raise
                self._log.debug("login_dialog.reject() raised", exc_info=True)
        _safe_call(self._login_dialog, "hide")

    # ------------------------------------------------------------------
    # Public read-only accessors (handy for tests / status bars)
    # ------------------------------------------------------------------

    @property
    def state(self) -> ClientState:
        return self._state

    @property
    def socket(self) -> Any:
        return self._socket


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------


def _as_mapping(data: Any) -> Mapping[str, Any]:
    """Coerce ``data`` to a mapping; tolerate ``None`` and stray types."""
    if data is None:
        return {}
    if isinstance(data, Mapping):
        return data
    if isinstance(data, Iterable) and not isinstance(data, (str, bytes)):
        # Sequence of (k, v) pairs - rare but possible.
        try:
            return dict(data)
        except Exception:  # noqa: BLE001
            return {}
    return {}


def _safe_call(target: Any, method_name: str, *args: Any, **kwargs: Any) -> None:
    """Call ``target.method_name(*args, **kwargs)`` if it exists.

    Used to keep the controller compatible with stub views that do not
    implement every Qt widget method (``raise_``, ``activateWindow``,
    ...).  Failures are logged but never propagated; the controller is
    in the hot path of every realtime message and must never raise on a
    cosmetic UI helper.
    """
    method = getattr(target, method_name, None)
    if not callable(method):
        return
    try:
        method(*args, **kwargs)
    except Exception:  # noqa: BLE001 - informational only
        logging.getLogger(__name__).debug(
            "%s.%s raised", type(target).__name__, method_name, exc_info=True
        )


__all__ = [
    "AppController",
    "AppControllerWiringError",
]
