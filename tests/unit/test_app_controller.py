"""Unit tests for ``client.app.controllers.app_controller.AppController``
(task 10.11).

These tests exercise the controller against the QObject/pyqtSignal stub
shipped in ``client.app.socket.client`` so they run on headless CI
without any Qt binding installed.  When PyQt5 is available the same
stub-style fakes still work because the controller depends only on the
small ``connect`` / ``emit`` API exposed by Qt signals.

Coverage
--------

* every ``SocketClient`` Qt signal is wired to the matching
  ``ClientState`` mutation method **and** the matching view slot;
* ``force_logout`` clears the in-memory customer context and returns
  the customer to the lock screen in a single tick (Req 5.5 / 6.6);
* the controller refuses to leave the lock screen when the panel
  cannot guarantee a wired logout button (Req 2.5 note);
* view-emitted signals trigger the right outbound socket events.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal
from typing import Any, Callable, Optional

import pytest

# Re-use the controller's binding probe so the tests use the same Qt
# layer (real PyQt5 or the stub).  This guarantees signal compatibility.
from client.app.socket.client import (  # noqa: E402  (imported for QObject/pyqtSignal)
    QObject,
    pyqtSignal,
)
from client.app.controllers.app_controller import (  # noqa: E402
    AppController,
    AppControllerWiringError,
)
from client.app.models.client_state import (  # noqa: E402
    CONNECTION_CONNECTED,
    CONNECTION_CONNECTING,
    CONNECTION_DISCONNECTED,
    ClientState,
    CustomerInfo,
)


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------


class _FakeSocket(QObject):
    """Minimal stand-in for :class:`SocketClient`.

    Exposes the eight Qt signals the controller wires to plus a
    ``emit`` method that records every call so the tests can assert
    against the outbound messages.
    """

    playtime_update = pyqtSignal(dict)
    balance_update = pyqtSignal(dict)
    notification = pyqtSignal(dict)
    lock_command = pyqtSignal(dict)
    unlock_command = pyqtSignal(dict)
    force_logout = pyqtSignal(dict)
    force_fullscreen = pyqtSignal(dict)
    connection_changed = pyqtSignal(str)

    def __init__(self) -> None:
        super().__init__()
        self.emit_calls: list[tuple[str, dict]] = []

    def emit(self, event: str, data: dict) -> None:
        # Synchronous stub: returns ``None``.  The controller treats
        # non-coroutine return values as fire-and-forget.
        self.emit_calls.append((event, dict(data)))


class _FakeLockScreen(QObject):
    login_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.update_calls: int = 0
        self.show_calls: int = 0
        self.hide_calls: int = 0
        self.raise_calls: int = 0
        self.activate_calls: int = 0
        self.fullscreen_calls: int = 0
        self.visible: bool = False

    # Slots / API used by AppController ---------------------------------
    def update_from_state(self) -> None:
        self.update_calls += 1

    def show(self) -> None:
        self.show_calls += 1
        self.visible = True

    def hide(self) -> None:
        self.hide_calls += 1
        self.visible = False

    def raise_(self) -> None:
        self.raise_calls += 1

    def activateWindow(self) -> None:
        self.activate_calls += 1

    def apply_force_fullscreen(self) -> None:
        self.fullscreen_calls += 1


class _FakePanel(QObject):
    order_clicked = pyqtSignal()
    support_clicked = pyqtSignal()
    logout_clicked = pyqtSignal()

    def __init__(self, *, has_logout: bool = True) -> None:
        super().__init__()
        self._has_logout: bool = has_logout
        self.update_calls: list[ClientState] = []
        self.show_calls: int = 0
        self.hide_calls: int = 0
        self.raise_calls: int = 0
        self.activate_calls: int = 0
        self.visible: bool = False

    def has_logout_button(self) -> bool:
        return self._has_logout

    def update_from_state(self, state: ClientState) -> None:
        self.update_calls.append(state)

    def show(self) -> None:
        self.show_calls += 1
        self.visible = True

    def hide(self) -> None:
        self.hide_calls += 1
        self.visible = False

    def raise_(self) -> None:
        self.raise_calls += 1

    def activateWindow(self) -> None:
        self.activate_calls += 1


class _FakeLoginDialog(QObject):
    submit_clicked = pyqtSignal(str, str)

    def __init__(self) -> None:
        super().__init__()
        self.show_calls: int = 0
        self.reject_calls: int = 0
        self.hide_calls: int = 0
        self.cleared: int = 0
        self._visible: bool = False

    def show(self) -> None:
        self.show_calls += 1
        self._visible = True

    def hide(self) -> None:
        self.hide_calls += 1
        self._visible = False

    def reject(self) -> None:
        self.reject_calls += 1
        self._visible = False

    def isVisible(self) -> bool:
        return self._visible

    def clear_error(self) -> None:
        self.cleared += 1


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def state() -> ClientState:
    return ClientState()


@pytest.fixture()
def socket() -> _FakeSocket:
    return _FakeSocket()


@pytest.fixture()
def lock_screen() -> _FakeLockScreen:
    return _FakeLockScreen()


@pytest.fixture()
def panel() -> _FakePanel:
    return _FakePanel(has_logout=True)


@pytest.fixture()
def dialog() -> _FakeLoginDialog:
    return _FakeLoginDialog()


@pytest.fixture()
def controller(state, socket, lock_screen, panel, dialog) -> AppController:
    return AppController(
        state=state,
        socket=socket,
        lock_screen=lock_screen,
        panel=panel,
        login_dialog=dialog,
    )


# ---------------------------------------------------------------------------
# Construction / wiring invariants
# ---------------------------------------------------------------------------


def test_constructor_refuses_panel_without_logout_button(
    state, socket, lock_screen, dialog
) -> None:
    bad_panel = _FakePanel(has_logout=False)
    with pytest.raises(AppControllerWiringError):
        AppController(
            state=state,
            socket=socket,
            lock_screen=lock_screen,
            panel=bad_panel,
            login_dialog=dialog,
        )


def test_constructor_validates_required_arguments(
    state, socket, lock_screen, panel, dialog
) -> None:
    with pytest.raises(ValueError):
        AppController(
            state=None,  # type: ignore[arg-type]
            socket=socket,
            lock_screen=lock_screen,
            panel=panel,
            login_dialog=dialog,
        )
    with pytest.raises(ValueError):
        AppController(
            state=state,
            socket=None,
            lock_screen=lock_screen,
            panel=panel,
            login_dialog=dialog,
        )


def test_constructor_shows_lock_screen_at_startup(controller, lock_screen, panel) -> None:
    assert lock_screen.show_calls == 1
    assert panel.hide_calls == 1


# ---------------------------------------------------------------------------
# Inbound socket signals -> ClientState + view slots
# ---------------------------------------------------------------------------


def test_playtime_update_mutates_state_and_refreshes_panel(
    controller, socket, state, panel
) -> None:
    socket.playtime_update.emit({"elapsed_minutes": 7, "remaining_balance": "12345"})

    assert state.elapsed_minutes == 7
    assert state.remaining_balance == Decimal("12345")
    assert panel.update_calls and panel.update_calls[-1] is state


def test_balance_update_mutates_state_and_refreshes_panel(
    controller, socket, state, panel
) -> None:
    socket.balance_update.emit({"new_sodu": "999"})

    assert state.remaining_balance == Decimal("999")
    assert panel.update_calls and panel.update_calls[-1] is state


def test_notification_relays_payload_via_toast_signal(controller, socket) -> None:
    received: list[dict] = []
    controller.toast_requested.connect(lambda payload: received.append(payload))

    payload = {"title": "hi", "body": "msg", "severity": "info"}
    socket.notification.emit(payload)

    assert received == [payload]
    assert getattr(controller, "last_notification", None) == payload


def test_lock_command_switches_to_lock_screen(controller, socket, state, lock_screen) -> None:
    state.customer = CustomerInfo(makhachhang=1, hoten="A")
    state.view = "PANEL"

    show_count_before = lock_screen.show_calls
    socket.lock_command.emit({})

    assert state.view == "LOCK"
    assert lock_screen.show_calls > show_count_before


def test_unlock_command_resumes_panel_when_customer_bound(
    controller, socket, state, panel, lock_screen
) -> None:
    state.customer = CustomerInfo(makhachhang=1, hoten="A")
    state.view = "LOCK"

    show_count_before = panel.show_calls
    socket.unlock_command.emit({})

    assert state.view == "PANEL"
    assert panel.show_calls > show_count_before
    # When transitioning to the panel the lock screen must hide.
    assert lock_screen.hide_calls >= 1


def test_unlock_command_keeps_lock_screen_when_no_customer(
    controller, socket, state, lock_screen, panel
) -> None:
    state.customer = None
    state.view = "LOCK"

    show_count_before = lock_screen.show_calls
    socket.unlock_command.emit({})

    assert state.view == "LOCK"
    # Lock screen is re-presented; panel is not shown.
    assert lock_screen.show_calls > show_count_before
    assert panel.show_calls == 0


def test_force_logout_clears_customer_and_returns_to_lock_screen(
    controller, socket, state, lock_screen, dialog
) -> None:
    # Simulate an active session.
    state.customer = CustomerInfo(makhachhang=42, hoten="Alice")
    state.view = "PANEL"
    state.elapsed_minutes = 30
    state.remaining_balance = Decimal("5000")
    # Pretend the login dialog was open - force_logout must dismiss it.
    dialog.show()
    assert dialog.isVisible()

    show_count_before = lock_screen.show_calls
    socket.force_logout.emit({"reason": "out_of_balance"})

    # In-memory customer context is cleared (Req 5.5 / 6.6).
    assert state.customer is None
    assert state.view == "LOCK"
    assert state.elapsed_minutes == 0
    assert state.remaining_balance == Decimal("0")
    # Login dialog dismissed.
    assert dialog.reject_calls == 1
    assert not dialog.isVisible()
    # Lock screen presented.
    assert lock_screen.show_calls > show_count_before


def test_force_fullscreen_calls_lock_screen_helper(controller, socket, lock_screen) -> None:
    socket.force_fullscreen.emit({})
    assert lock_screen.fullscreen_calls == 1


def test_connection_changed_updates_state_and_refreshes_lock_screen(
    controller, socket, state, lock_screen
) -> None:
    update_before = lock_screen.update_calls
    socket.connection_changed.emit(CONNECTION_CONNECTED)

    assert state.connection_status == CONNECTION_CONNECTED
    assert lock_screen.update_calls > update_before


def test_connection_changed_ignores_unknown_status(controller, socket, state) -> None:
    state.apply_connection_change(CONNECTION_CONNECTING)
    socket.connection_changed.emit("totally-bogus")
    # Unknown values are ignored; the previously valid value is kept.
    assert state.connection_status == CONNECTION_CONNECTING


# ---------------------------------------------------------------------------
# View signals -> outbound socket emits
# ---------------------------------------------------------------------------


def test_lock_screen_login_requested_shows_login_dialog(
    controller, lock_screen, dialog
) -> None:
    dialog.show_calls = 0
    lock_screen.login_requested.emit()
    assert dialog.show_calls == 1
    assert dialog.cleared >= 1


def test_login_dialog_submit_emits_login_request(controller, dialog, socket) -> None:
    dialog.submit_clicked.emit("alice", "secret")
    assert ("login_request", {"username": "alice", "password": "secret"}) in socket.emit_calls


def test_panel_logout_clicked_emits_logout_request(controller, panel, socket) -> None:
    panel.logout_clicked.emit()
    assert ("logout_request", {}) in socket.emit_calls


def test_panel_order_clicked_emits_order_request(controller, panel, socket) -> None:
    panel.order_clicked.emit()
    assert ("order_request", {"items": []}) in socket.emit_calls


def test_panel_support_clicked_emits_support_request(controller, panel, socket) -> None:
    panel.support_clicked.emit()
    assert ("support_request", {"body": ""}) in socket.emit_calls


# ---------------------------------------------------------------------------
# emit() coroutine handling
# ---------------------------------------------------------------------------


def test_dispatch_emit_closes_orphan_coroutine_without_running_loop(
    controller, panel, monkeypatch
) -> None:
    """If ``socket.emit`` returns a coroutine and no loop is running we
    must close the coroutine to avoid the "never awaited" warning."""

    closed: list[bool] = []

    async def _async_emit(event: str, data: dict) -> None:
        closed.append(False)

    coro = _async_emit("logout_request", {})

    def _emit_returning_coro(event: str, data: dict):
        # The controller passes the dict through; we ignore the args and
        # return the pre-built coroutine so we can observe its closure.
        return coro

    monkeypatch.setattr(controller._socket, "emit", _emit_returning_coro)

    # No running loop: the controller closes the coroutine cleanly.
    panel.logout_clicked.emit()

    # Closing a coroutine that hasn't run raises StopIteration on send;
    # the simplest cross-version probe is to verify ``cr_frame`` is None.
    assert coro.cr_frame is None


def test_dispatch_emit_swallows_socket_emit_exceptions(controller, panel, monkeypatch) -> None:
    def _broken_emit(event: str, data: dict) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(controller._socket, "emit", _broken_emit)

    # Should not raise.
    panel.logout_clicked.emit()


# ---------------------------------------------------------------------------
# Force-logout completes synchronously (well within 2 seconds)
# ---------------------------------------------------------------------------


def test_force_logout_runs_synchronously_in_one_tick(
    controller, socket, state, lock_screen
) -> None:
    """Sanity check that the force-logout pathway is synchronous.

    The 2-second budget in Req 5.5 / 6.6 is satisfied trivially when
    every step runs inside the slot called by the Qt signal.
    """
    state.customer = CustomerInfo(makhachhang=1, hoten="Bob")
    state.view = "PANEL"

    show_calls_before = lock_screen.show_calls
    socket.force_logout.emit({"reason": "manual"})

    # No async tasks are scheduled; the lock screen is already visible
    # by the time the emit() returns.
    assert state.customer is None
    assert state.view == "LOCK"
    assert lock_screen.show_calls > show_calls_before
