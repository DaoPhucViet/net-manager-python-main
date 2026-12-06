"""Unit tests for ``client.app.views.login_dialog.LoginDialog`` (task 10.8).

Skipped on environments without a Qt binding via ``pytest.importorskip``.
"""

from __future__ import annotations

import os

import pytest


# ---------------------------------------------------------------------------
# Qt binding probe
# ---------------------------------------------------------------------------

QtCore = None
QtWidgets = None

try:  # pragma: no cover - import probing
    QtCore = pytest.importorskip("PyQt5.QtCore")
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
except Exception:  # pragma: no cover
    QtCore = pytest.importorskip("PyQt6.QtCore")
    QtWidgets = pytest.importorskip("PyQt6.QtWidgets")


# Use the offscreen platform so the dialog can be constructed on headless CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


from client.app.views.login_dialog import LoginDialog  # noqa: E402


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def qapp():
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication([])
    yield app


@pytest.fixture()
def dialog(qapp):
    dlg = LoginDialog()
    yield dlg
    dlg.deleteLater()


# ---------------------------------------------------------------------------
# Construction and structure
# ---------------------------------------------------------------------------


def test_setup_ui_creates_required_widgets(dialog):
    assert dialog.username_input is not None
    assert dialog.password_input is not None
    assert dialog.submit_button is not None
    assert dialog.error_label is not None


def test_dialog_is_modal(dialog):
    assert dialog.isModal() is True


def test_password_field_is_masked(dialog):
    # Both PyQt5 and PyQt6 expose the ``Password`` echo mode; verify the
    # configured mode is not the default ``Normal`` echo.
    try:
        normal_mode = QtWidgets.QLineEdit.EchoMode.Normal  # type: ignore[attr-defined]
    except AttributeError:
        normal_mode = QtWidgets.QLineEdit.Normal  # type: ignore[attr-defined]
    assert dialog.password_input.echoMode() != normal_mode


def test_inputs_meet_minimum_touch_target(dialog):
    assert dialog.username_input.minimumHeight() >= 44
    assert dialog.password_input.minimumHeight() >= 44
    assert dialog.submit_button.minimumWidth() >= 44
    assert dialog.submit_button.minimumHeight() >= 44


def test_error_label_initially_hidden(dialog):
    assert dialog.error_label.isVisibleTo(dialog) is False
    assert dialog.error_label.text() == ""


# ---------------------------------------------------------------------------
# submit_clicked signal (Req 7.1)
# ---------------------------------------------------------------------------


def test_submit_button_emits_credentials(dialog):
    captured: list[tuple[str, str]] = []
    dialog.submit_clicked.connect(lambda u, p: captured.append((u, p)))

    dialog.username_input.setText("alice")
    dialog.password_input.setText("hunter2")
    dialog.submit_button.click()

    assert captured == [("alice", "hunter2")]


def test_submit_strips_whitespace_from_username(dialog):
    captured: list[tuple[str, str]] = []
    dialog.submit_clicked.connect(lambda u, p: captured.append((u, p)))

    dialog.username_input.setText("  bob  ")
    dialog.password_input.setText("pw")
    dialog.submit_button.click()

    assert captured == [("bob", "pw")]


def test_submit_blocks_when_username_empty(dialog):
    captured: list[tuple[str, str]] = []
    dialog.submit_clicked.connect(lambda u, p: captured.append((u, p)))

    dialog.username_input.setText("")
    dialog.password_input.setText("pw")
    dialog.submit_button.click()

    assert captured == []
    assert dialog.error_label.isVisibleTo(dialog) is True


def test_submit_blocks_when_password_empty(dialog):
    captured: list[tuple[str, str]] = []
    dialog.submit_clicked.connect(lambda u, p: captured.append((u, p)))

    dialog.username_input.setText("alice")
    dialog.password_input.setText("")
    dialog.submit_button.click()

    assert captured == []
    assert dialog.error_label.isVisibleTo(dialog) is True


# ---------------------------------------------------------------------------
# set_error keeps the dialog open (Req 7.2)
# ---------------------------------------------------------------------------


def test_set_error_displays_reason_and_keeps_dialog_open(dialog):
    dialog.username_input.setText("alice")
    dialog.password_input.setText("wrong")

    dialog.set_error("Sai mật khẩu")

    # Error label is visible and contains the verbatim reason.
    assert dialog.error_label.isVisibleTo(dialog) is True
    assert dialog.error_label.text() == "Sai mật khẩu"
    # Password field is cleared so the customer can retry without
    # accidentally re-submitting the wrong value.
    assert dialog.password_input.text() == ""
    # Dialog is *not* closed - the lock screen remains the active view.
    assert dialog.isVisible() is False  # never shown in tests
    # ``Accepted`` would mean the dialog's exec() returned with success;
    # we should still be in the default ``Rejected`` (0) state.
    try:
        rejected = QtWidgets.QDialog.DialogCode.Rejected  # type: ignore[attr-defined]
    except AttributeError:
        rejected = QtWidgets.QDialog.Rejected  # type: ignore[attr-defined]
    assert dialog.result() == int(rejected)


def test_set_error_with_empty_reason_uses_default_message(dialog):
    dialog.set_error("")

    assert dialog.error_label.isVisibleTo(dialog) is True
    assert dialog.error_label.text() == "Đăng nhập thất bại"


def test_clear_error_hides_label(dialog):
    dialog.set_error("oops")
    dialog.clear_error()

    assert dialog.error_label.isVisibleTo(dialog) is False
    assert dialog.error_label.text() == ""


def test_resubmit_clears_previous_error(dialog):
    dialog.set_error("Sai mật khẩu")

    captured: list[tuple[str, str]] = []
    dialog.submit_clicked.connect(lambda u, p: captured.append((u, p)))

    dialog.username_input.setText("alice")
    dialog.password_input.setText("hunter2")
    dialog.submit_button.click()

    assert captured == [("alice", "hunter2")]
    assert dialog.error_label.isVisibleTo(dialog) is False


# ---------------------------------------------------------------------------
# credentials() helper
# ---------------------------------------------------------------------------


def test_credentials_returns_current_form_state(dialog):
    dialog.username_input.setText("alice")
    dialog.password_input.setText("hunter2")

    assert dialog.credentials() == ("alice", "hunter2")
