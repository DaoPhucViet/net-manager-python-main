"""Unit tests for ``client.app.views.in_session_panel.InSessionPanelView``
(task 10.8).

Skipped on environments without a Qt binding via ``pytest.importorskip``.
"""

from __future__ import annotations

import os
from decimal import Decimal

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


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


from client.app.models.client_state import ClientState  # noqa: E402
from client.app.views.in_session_panel import InSessionPanelView  # noqa: E402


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
def state() -> ClientState:
    return ClientState()


@pytest.fixture()
def panel(qapp, state):
    widget = InSessionPanelView(state)
    yield widget
    widget.deleteLater()


# ---------------------------------------------------------------------------
# Construction and structure (Req 2.5)
# ---------------------------------------------------------------------------


def test_setup_ui_creates_required_widgets(panel):
    assert panel.balance_value_label is not None
    assert panel.elapsed_value_label is not None
    assert panel.order_button is not None
    assert panel.support_button is not None
    assert panel.logout_button is not None


def test_buttons_have_localised_labels(panel):
    assert panel.order_button.text() == "Đặt món"
    assert panel.support_button.text() == "Hỗ trợ"
    assert panel.logout_button.text() == "Đăng xuất"


# ---------------------------------------------------------------------------
# Touch target rule (Req 2.6)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "attr",
    ["order_button", "support_button", "logout_button"],
)
def test_action_buttons_meet_44x44_minimum(panel, attr):
    button = getattr(panel, attr)

    assert button.minimumWidth() >= 44
    assert button.minimumHeight() >= 44


# ---------------------------------------------------------------------------
# Logout-button availability (Req 2.5 note)
# ---------------------------------------------------------------------------


def test_has_logout_button_returns_true_when_panel_is_built(panel):
    assert panel.has_logout_button() is True


def test_has_logout_button_returns_false_when_label_missing(panel):
    # Wipe the logout button label to simulate a misconfigured panel.
    # ``AppController`` should refuse to leave the lock screen in this
    # case (Req 2.5 note).
    panel.logout_button.setText("")

    assert panel.has_logout_button() is False


# ---------------------------------------------------------------------------
# Server-driven rendering (Req 7.5 / 9.3)
# ---------------------------------------------------------------------------


def test_update_from_state_renders_balance_and_elapsed(panel, state):
    state.remaining_balance = Decimal("12345")
    state.elapsed_minutes = 75

    panel.update_from_state(state)

    # Balance is formatted with thousand separators and a "đ" suffix.
    assert "12.345" in panel.balance_value_label.text()
    assert "đ" in panel.balance_value_label.text()
    # Elapsed time is HH:MM.
    assert panel.elapsed_value_label.text() == "01:15"


def test_update_from_state_clamps_negative_balance(panel, state):
    state.remaining_balance = Decimal("-5")
    state.elapsed_minutes = 0

    panel.update_from_state(state)

    assert panel.balance_value_label.text() == "0 đ"


def test_update_from_state_handles_zero_minutes(panel, state):
    state.elapsed_minutes = 0

    panel.update_from_state(state)

    assert panel.elapsed_value_label.text() == "00:00"


def test_update_from_state_rejects_none(panel):
    with pytest.raises(ValueError):
        panel.update_from_state(None)  # type: ignore[arg-type]


def test_panel_constructed_without_state_does_not_render_until_update(qapp):
    widget = InSessionPanelView()
    try:
        # Default labels render the zero placeholders, not state values.
        assert widget.balance_value_label.text() == "0 đ"
        assert widget.elapsed_value_label.text() == "00:00"
        assert widget.state is None

        state = ClientState()
        state.remaining_balance = Decimal("10000")
        state.elapsed_minutes = 5
        widget.update_from_state(state)

        assert widget.state is state
        assert "10.000" in widget.balance_value_label.text()
        assert widget.elapsed_value_label.text() == "00:05"
    finally:
        widget.deleteLater()


# ---------------------------------------------------------------------------
# Button signal wiring
# ---------------------------------------------------------------------------


def test_order_button_emits_order_clicked(panel):
    captured: list[bool] = []
    panel.order_clicked.connect(lambda: captured.append(True))

    panel.order_button.click()

    assert captured == [True]


def test_support_button_emits_support_clicked(panel):
    captured: list[bool] = []
    panel.support_clicked.connect(lambda: captured.append(True))

    panel.support_button.click()

    assert captured == [True]


def test_logout_button_emits_logout_clicked(panel):
    captured: list[bool] = []
    panel.logout_clicked.connect(lambda: captured.append(True))

    panel.logout_button.click()

    assert captured == [True]
