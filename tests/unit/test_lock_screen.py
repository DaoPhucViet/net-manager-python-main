"""Unit tests for ``client.app.views.lock_screen.LockScreenView`` (task 10.4).

These tests require a Qt binding (PyQt5 preferred, PyQt6 accepted) and a
``QApplication`` instance.  When neither binding is available the whole
module is skipped via ``pytest.importorskip`` so the suite still runs on
headless CI machines that have not installed PyQt5.

We deliberately avoid pytest-qt: the smoke tests below only need to
construct widgets, read their text and call public methods, all of which
work with a vanilla ``QApplication.instance()``.  When pytest-qt is
available the same tests run unchanged because ``qtbot`` is not required.
"""

from __future__ import annotations

import os

import pytest


# ---------------------------------------------------------------------------
# Qt binding probe
# ---------------------------------------------------------------------------
#
# ``importorskip`` skips the whole module cleanly if the binding is not
# installed.  The lock-screen module probes PyQt5 then PyQt6, so we mirror
# the priority here for the importorskip call.
QtCore = None
QtWidgets = None

try:  # pragma: no cover - import probing
    QtCore = pytest.importorskip("PyQt5.QtCore")
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
except Exception:  # pragma: no cover
    QtCore = pytest.importorskip("PyQt6.QtCore")
    QtWidgets = pytest.importorskip("PyQt6.QtWidgets")


# Force an offscreen Qt platform when running without a display so the
# ``QApplication`` constructor does not blow up on headless CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


from client.app.models.client_state import (  # noqa: E402  (import after probe)
    CONNECTION_CONNECTED,
    CONNECTION_CONNECTING,
    CONNECTION_DISCONNECTED,
    ClientState,
)
from client.app.views.lock_screen import LockScreenView  # noqa: E402


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def qapp():
    """Provide a process-wide ``QApplication`` for the test module."""
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    yield app


@pytest.fixture()
def state() -> ClientState:
    return ClientState()


@pytest.fixture()
def view(qapp, state):
    widget = LockScreenView(state)
    yield widget
    widget.deleteLater()


# ---------------------------------------------------------------------------
# Construction and window flags
# ---------------------------------------------------------------------------


def test_constructor_requires_state(qapp):
    with pytest.raises(ValueError):
        LockScreenView(None)  # type: ignore[arg-type]


def test_window_flags_are_frameless_and_topmost(view):
    flags = int(view.windowFlags())

    assert flags & int(QtCore.Qt.FramelessWindowHint)
    assert flags & int(QtCore.Qt.WindowStaysOnTopHint)


def test_setup_ui_creates_required_widgets(view):
    assert view.logo_label is not None
    assert view.machine_label is not None
    assert view.status_label is not None
    assert view.login_button is not None


# ---------------------------------------------------------------------------
# Required content (Req 2.3)
# ---------------------------------------------------------------------------


def test_login_button_label_is_dang_nhap(view):
    assert view.login_button.text() == "Đăng nhập"


def test_logo_placeholder_is_rendered(view):
    assert "Cafe Logo" in view.logo_label.text()


def test_machine_label_uses_pending_placeholder_when_state_has_no_name(view):
    # Default ClientState() has tenmay = None.
    assert view.machine_label.text() == "Pending..."


def test_machine_label_renders_resolved_name(qapp):
    state = ClientState()
    state.apply_connected_ack({"mamay": 1, "tenmay": "MAY-01", "pending": False})
    view = LockScreenView(state)

    assert view.machine_label.text() == "MAY-01"

    view.deleteLater()


# ---------------------------------------------------------------------------
# Connection status string
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "status,expected_substring",
    [
        (CONNECTION_DISCONNECTED, "Mất kết nối"),
        (CONNECTION_CONNECTING, "Đang kết nối"),
        (CONNECTION_CONNECTED, "Đã kết nối"),
    ],
)
def test_status_label_reflects_connection_status(qapp, status, expected_substring):
    state = ClientState()
    state.apply_connection_change(status)
    view = LockScreenView(state)

    assert expected_substring in view.status_label.text()

    view.deleteLater()


def test_update_from_state_refreshes_labels(view, state):
    state.apply_connected_ack({"mamay": 7, "tenmay": "MAY-07", "pending": False})
    state.apply_connection_change(CONNECTION_CONNECTED)

    view.update_from_state()

    assert view.machine_label.text() == "MAY-07"
    assert "Đã kết nối" in view.status_label.text()


# ---------------------------------------------------------------------------
# Login button signal wiring
# ---------------------------------------------------------------------------


def test_clicking_login_button_emits_login_requested(view):
    captured: list[bool] = []
    view.login_requested.connect(lambda: captured.append(True))

    view.login_button.click()

    assert captured == [True]


# ---------------------------------------------------------------------------
# force_fullscreen behaviour (Req 2.7 / 5.6)
# ---------------------------------------------------------------------------


def test_apply_force_fullscreen_marks_window_fullscreen(view):
    # ``showFullScreen`` toggles the WindowFullScreen state flag; we
    # verify the post-call state without depending on a real screen.
    view.apply_force_fullscreen()

    state_flag = int(view.windowState())
    assert state_flag & int(QtCore.Qt.WindowFullScreen)


def test_apply_force_fullscreen_restores_topmost_flags(view):
    # Strip the topmost flag and confirm ``apply_force_fullscreen`` puts
    # it back so the lock screen cannot be hidden by a stray window.
    view.setWindowFlags(QtCore.Qt.Widget)

    view.apply_force_fullscreen()

    flags = int(view.windowFlags())
    assert flags & int(QtCore.Qt.FramelessWindowHint)
    assert flags & int(QtCore.Qt.WindowStaysOnTopHint)
