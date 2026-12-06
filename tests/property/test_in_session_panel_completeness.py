"""Property test for the :class:`InSessionPanelView` mandated content.

Covers task 10.10 of the ``game-cafe-system-revamp`` spec.

**Property 38: In-session panel completeness**

For any :class:`ClientState`, the rendered widget tree of
:class:`client.app.views.in_session_panel.InSessionPanelView` always
contains:

1. a label that displays ``remaining_balance``,
2. a label that displays ``elapsed_minutes``,
3. an order button,
4. a support button,
5. a logout button,

with each of the three buttons sized at least ``44 × 44 px``
(Requirement 2.6).  The design also stipulates that when the controller
cannot wire the logout button the active view must remain the lock
screen; the panel exposes :pymeth:`has_logout_button` for the controller
to consult, so the property additionally asserts that the helper returns
``True`` for every freshly constructed panel (i.e. the panel guarantees
a wired logout button under every ``ClientState`` it accepts).

PyQt5 is required to instantiate the widget; the whole module is skipped
when PyQt5 is not installed via ``pytest.importorskip`` so the property
suite still runs in headless environments without the Qt runtime.

**Validates: Requirements 2.5, 2.6**
"""
from __future__ import annotations

import os
import sys
from decimal import Decimal

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

# Skip the entire module on environments without PyQt5 - the widget
# cannot be instantiated otherwise and the property is undefined.
pytest.importorskip("PyQt5")

# Headless Qt platform for CI.  Set before any QApplication is created.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtWidgets  # noqa: E402  -- imported after importorskip.

from client.app.models.client_state import ClientState, CustomerInfo  # noqa: E402
from client.app.views.in_session_panel import InSessionPanelView  # noqa: E402


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# QApplication fixture
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def qapp():
    """Provide a single ``QApplication`` for every property test below.

    Qt requires exactly one ``QApplication`` per process, so we reuse the
    instance created by an earlier test module when available.  We never
    call ``app.quit()`` on teardown because pytest may run additional Qt
    suites that share this instance.
    """
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv[:1])
    yield app


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------


# ``KHACHHANG.SODU`` is ``NUMERIC(12,2)`` and is always non-negative when
# rendered (the panel clamps to zero internally).  Generating Decimals via
# integer cents keeps values exact and avoids binary-float drift.
_BALANCE_STRATEGY = st.integers(min_value=0, max_value=10_000_000_000).map(
    lambda cents: (Decimal(cents) / Decimal(100))
)

# ``elapsed_minutes`` is a non-negative integer driven by ``playtime_update``
# pushes; we cap at 24 hours of session time which exceeds any realistic
# cafe stay.
_ELAPSED_STRATEGY = st.integers(min_value=0, max_value=24 * 60)

# A customer context may or may not be bound when the panel is constructed
# (the controller normally sets it before switching the view, but the panel
# is robust to a missing context).
_CUSTOMER_STRATEGY = st.one_of(
    st.none(),
    st.builds(
        CustomerInfo,
        makhachhang=st.integers(min_value=1, max_value=100_000),
        hoten=st.text(
            alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
            min_size=0,
            max_size=20,
        ),
    ),
)


def _client_state(
    remaining_balance: Decimal,
    elapsed_minutes: int,
    customer: object,
) -> ClientState:
    """Build a ``ClientState`` from generated primitives.

    ``view`` is forced to ``"PANEL"`` because the panel is the only view
    that ever consults these fields; a realistic ``ClientState`` reaching
    the panel always has ``view == "PANEL"``.
    """
    state = ClientState()
    state.remaining_balance = remaining_balance
    state.elapsed_minutes = elapsed_minutes
    state.customer = customer  # type: ignore[assignment]
    state.view = "PANEL"
    return state


# ---------------------------------------------------------------------------
# Property 38
# ---------------------------------------------------------------------------


_MIN_TOUCH_PX = 44

_ORDER_BUTTON_LABEL = "Đặt món"
_SUPPORT_BUTTON_LABEL = "Hỗ trợ"
_LOGOUT_BUTTON_LABEL = "Đăng xuất"


def _has_minimum_touch_size(button: QtWidgets.QPushButton) -> bool:
    """Return ``True`` when ``button`` is at least 44 × 44 px.

    ``setMinimumSize`` configures both the minimum width and the minimum
    height; both must be ``>= _MIN_TOUCH_PX`` for the button to satisfy
    Requirement 2.6 regardless of the active stylesheet.
    """
    minimum = button.minimumSize()
    return minimum.width() >= _MIN_TOUCH_PX and minimum.height() >= _MIN_TOUCH_PX


@settings(
    max_examples=60,
    # Building Qt widgets is slower than a pure-Python call, so relax the
    # default per-example deadline.  Reusing one ``QApplication`` across
    # examples is intentional, hence the function-scoped fixture warning
    # is suppressed.
    deadline=None,
    suppress_health_check=(HealthCheck.function_scoped_fixture,),
)
@given(
    remaining_balance=_BALANCE_STRATEGY,
    elapsed_minutes=_ELAPSED_STRATEGY,
    customer=_CUSTOMER_STRATEGY,
)
def test_in_session_panel_always_renders_required_widgets(
    qapp,
    remaining_balance: Decimal,
    elapsed_minutes: int,
    customer: object,
) -> None:
    """The in-session panel must always expose its five mandated widgets.

    For any ``ClientState`` the widget tree must contain:

    * a ``QLabel`` that displays ``remaining_balance`` (the formatted
      value updates whenever the controller calls
      ``update_from_state``),
    * a ``QLabel`` that displays ``elapsed_minutes``,
    * a ``QPushButton`` order action, ``>= 44 × 44 px``,
    * a ``QPushButton`` support action, ``>= 44 × 44 px``,
    * a ``QPushButton`` logout action, ``>= 44 × 44 px``.

    Additionally, ``has_logout_button`` must report ``True`` so the
    controller knows it is safe to leave the lock screen (Req 2.5 note).
    """
    state = _client_state(remaining_balance, elapsed_minutes, customer)
    panel = InSessionPanelView(state)
    try:
        # 1. ``remaining_balance`` label is present and renders a
        #    non-empty value derived from the state.
        assert panel.balance_value_label is not None
        balance_text = panel.balance_value_label.text()
        assert balance_text != "", (
            "balance label rendered an empty string for "
            f"remaining_balance={remaining_balance!r}"
        )

        # 2. ``elapsed_minutes`` label is present and uses an HH:MM
        #    surface format (always 5 characters wide once rendered).
        assert panel.elapsed_value_label is not None
        elapsed_text = panel.elapsed_value_label.text()
        assert elapsed_text != "", (
            "elapsed label rendered an empty string for "
            f"elapsed_minutes={elapsed_minutes!r}"
        )
        # ``HH:MM`` format: two digits, a colon, two digits.
        assert len(elapsed_text) == 5 and elapsed_text[2] == ":", (
            f"unexpected elapsed format: {elapsed_text!r}"
        )

        # 3-5. The three action buttons exist as direct attributes and
        #      are also discoverable in the widget tree.  The buttons
        #      identified by attribute and by label must be the same
        #      widgets, guarding against accidental duplication.
        assert panel.order_button is not None
        assert panel.support_button is not None
        assert panel.logout_button is not None

        order_buttons = [
            btn
            for btn in panel.findChildren(QtWidgets.QPushButton)
            if btn.text() == _ORDER_BUTTON_LABEL
        ]
        support_buttons = [
            btn
            for btn in panel.findChildren(QtWidgets.QPushButton)
            if btn.text() == _SUPPORT_BUTTON_LABEL
        ]
        logout_buttons = [
            btn
            for btn in panel.findChildren(QtWidgets.QPushButton)
            if btn.text() == _LOGOUT_BUTTON_LABEL
        ]

        assert len(order_buttons) == 1, (
            f"expected exactly one '{_ORDER_BUTTON_LABEL}' button, "
            f"found {len(order_buttons)}"
        )
        assert len(support_buttons) == 1, (
            f"expected exactly one '{_SUPPORT_BUTTON_LABEL}' button, "
            f"found {len(support_buttons)}"
        )
        assert len(logout_buttons) == 1, (
            f"expected exactly one '{_LOGOUT_BUTTON_LABEL}' button, "
            f"found {len(logout_buttons)}"
        )

        assert order_buttons[0] is panel.order_button
        assert support_buttons[0] is panel.support_button
        assert logout_buttons[0] is panel.logout_button

        # Each action button satisfies the 44 × 44 px touch target
        # mandated by Requirement 2.6.
        assert _has_minimum_touch_size(panel.order_button), (
            "order button below 44x44: "
            f"{panel.order_button.minimumSize().width()}x"
            f"{panel.order_button.minimumSize().height()}"
        )
        assert _has_minimum_touch_size(panel.support_button), (
            "support button below 44x44: "
            f"{panel.support_button.minimumSize().width()}x"
            f"{panel.support_button.minimumSize().height()}"
        )
        assert _has_minimum_touch_size(panel.logout_button), (
            "logout button below 44x44: "
            f"{panel.logout_button.minimumSize().width()}x"
            f"{panel.logout_button.minimumSize().height()}"
        )

        # The panel must report the logout button as wired so the
        # controller is permitted to leave the lock screen (Req 2.5).
        assert panel.has_logout_button(), (
            "panel reports logout button as not wired; controller would "
            "be forced to remain on the lock screen for this state"
        )
    finally:
        # Detach from any parent and let Qt reclaim the widget so the
        # offscreen platform does not accumulate frames across examples.
        panel.setParent(None)
        panel.deleteLater()
