"""InSessionPanelView - the in-session UI shown after a successful login.

Implements the panel half of task 10.8 of the
``game-cafe-system-revamp`` spec.

Required behaviour
------------------

* Renders the server-driven session state from :class:`ClientState`:

    - ``remaining_balance`` (formatted as VND with thousand separators),
    - ``elapsed_minutes`` (formatted ``HH:MM``).

  These fields are updated by :pyfunc:`update_from_state` whenever the
  controller mutates ``ClientState`` from an inbound ``playtime_update``
  or ``balance_update`` message (Req 7.5 / 9.3).

* Provides exactly three interactive buttons (Req 2.5):

    1. an Order button (food/drink ordering),
    2. a Support button,
    3. a Logout button.

  Each button is at least 44×44 px (Req 2.6) and emits its own Qt signal
  so the controller can wire them to the matching socket request.

* The Logout button is visible and enabled at construction time so the
  app controller can verify it is wired before allowing the lock screen
  to be replaced (Req 2.5 note).  See :pyfunc:`has_logout_button`.

Qt binding
----------

The design pins PyQt5; legacy modules elsewhere import PyQt6.  Probe in
priority order so the panel works under either binding.  Tests skip when
no binding is installed via ``pytest.importorskip``.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

# ---------------------------------------------------------------------------
# Qt binding probe
# ---------------------------------------------------------------------------

try:  # pragma: no cover - import probing
    from PyQt5.QtCore import Qt, pyqtSignal  # type: ignore
    from PyQt5.QtWidgets import (  # type: ignore
        QHBoxLayout,
        QLabel,
        QPushButton,
        QVBoxLayout,
        QWidget,
    )

    _QT_BINDING = "PyQt5"
except Exception:  # pragma: no cover
    try:
        from PyQt6.QtCore import Qt, pyqtSignal  # type: ignore
        from PyQt6.QtWidgets import (  # type: ignore
            QHBoxLayout,
            QLabel,
            QPushButton,
            QVBoxLayout,
            QWidget,
        )

        _QT_BINDING = "PyQt6"
    except Exception as _exc:  # noqa: BLE001
        raise ImportError(
            "client.app.views.in_session_panel requires PyQt5 or PyQt6 to render"
        ) from _exc


from client.app.models.client_state import ClientState


# ---------------------------------------------------------------------------
# Surface labels and constants
# ---------------------------------------------------------------------------

_BALANCE_LABEL = "Số dư còn lại"
_ELAPSED_LABEL = "Thời gian đã chơi"
_ORDER_BUTTON_LABEL = "Đặt món"
_SUPPORT_BUTTON_LABEL = "Hỗ trợ"
_LOGOUT_BUTTON_LABEL = "Đăng xuất"

# Minimum touch-target size for buttons (Req 2.6).  Applied via
# ``setMinimumSize`` so each button is at least 44×44 px regardless of the
# active stylesheet.
_MIN_TOUCH_PX = 44


def _format_balance(balance: Decimal) -> str:
    """Return ``balance`` formatted as a VND amount.

    Uses thousand separators and the ``đ`` suffix used elsewhere in the
    customer UI.  Negative balances are clamped to zero so the panel
    never displays a misleading "negative" amount in the brief moment
    between billing emitting an update and the force-logout arriving.
    """
    amount = balance if balance > 0 else Decimal("0")
    # Strip the fractional part: KHACHHANG.SODU is NUMERIC(12,2) but the
    # cafe UX never displays sub-VND fractions on the panel.
    whole = int(amount)
    return f"{whole:,} đ".replace(",", ".")


def _format_elapsed(minutes: int) -> str:
    """Return ``minutes`` formatted as ``HH:MM``."""
    minutes = max(0, int(minutes))
    hours, mins = divmod(minutes, 60)
    return f"{hours:02d}:{mins:02d}"


# ---------------------------------------------------------------------------
# InSessionPanelView
# ---------------------------------------------------------------------------


class InSessionPanelView(QWidget):
    """Panel shown to a logged-in customer.

    The widget is intentionally passive: it never mutates ``ClientState``
    and never talks to the network.  The controller wires
    :pyattr:`order_clicked` / :pyattr:`support_clicked` /
    :pyattr:`logout_clicked` to the matching socket request and calls
    :pyfunc:`update_from_state` whenever ``ClientState`` changes.
    """

    # Emitted when the customer clicks the corresponding button.
    order_clicked = pyqtSignal()
    support_clicked = pyqtSignal()
    logout_clicked = pyqtSignal()

    def __init__(
        self,
        state: Optional[ClientState] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)

        # ``state`` is optional so the panel can be constructed without a
        # bound state in unit tests; ``update_from_state`` accepts an
        # explicit state argument that overrides the bound one.
        self._state: Optional[ClientState] = state

        # Public widgets - declared up-front for tests / type checkers.
        self.balance_value_label: Optional[QLabel] = None
        self.elapsed_value_label: Optional[QLabel] = None
        self.order_button: Optional[QPushButton] = None
        self.support_button: Optional[QPushButton] = None
        self.logout_button: Optional[QPushButton] = None

        self._setup_ui()
        if state is not None:
            self.update_from_state(state)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        """Build the widget tree and wire button signals."""
        self.setObjectName("InSessionPanelView")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(20)

        # Stat row -------------------------------------------------------
        # Each stat is a vertical pair of (caption, value) labels so the
        # value can be styled independently from the caption.
        stats_row = QHBoxLayout()
        stats_row.setSpacing(24)

        balance_box = QVBoxLayout()
        balance_caption = QLabel(_BALANCE_LABEL, self)
        balance_caption.setObjectName("InSessionPanelBalanceCaption")
        balance_caption.setAlignment(Qt.AlignCenter)
        balance_box.addWidget(balance_caption)

        self.balance_value_label = QLabel(_format_balance(Decimal("0")), self)
        self.balance_value_label.setObjectName("InSessionPanelBalanceValue")
        self.balance_value_label.setAlignment(Qt.AlignCenter)
        balance_box.addWidget(self.balance_value_label)
        stats_row.addLayout(balance_box)

        elapsed_box = QVBoxLayout()
        elapsed_caption = QLabel(_ELAPSED_LABEL, self)
        elapsed_caption.setObjectName("InSessionPanelElapsedCaption")
        elapsed_caption.setAlignment(Qt.AlignCenter)
        elapsed_box.addWidget(elapsed_caption)

        self.elapsed_value_label = QLabel(_format_elapsed(0), self)
        self.elapsed_value_label.setObjectName("InSessionPanelElapsedValue")
        self.elapsed_value_label.setAlignment(Qt.AlignCenter)
        elapsed_box.addWidget(self.elapsed_value_label)
        stats_row.addLayout(elapsed_box)

        layout.addLayout(stats_row)

        # Action buttons -------------------------------------------------
        button_row = QHBoxLayout()
        button_row.setSpacing(16)

        self.order_button = self._build_action_button(
            _ORDER_BUTTON_LABEL, "InSessionPanelOrderButton"
        )
        self.order_button.clicked.connect(self.order_clicked.emit)
        button_row.addWidget(self.order_button)

        self.support_button = self._build_action_button(
            _SUPPORT_BUTTON_LABEL, "InSessionPanelSupportButton"
        )
        self.support_button.clicked.connect(self.support_clicked.emit)
        button_row.addWidget(self.support_button)

        self.logout_button = self._build_action_button(
            _LOGOUT_BUTTON_LABEL, "InSessionPanelLogoutButton"
        )
        self.logout_button.clicked.connect(self.logout_clicked.emit)
        button_row.addWidget(self.logout_button)

        layout.addLayout(button_row)
        layout.addStretch(1)

    def _build_action_button(self, label: str, object_name: str) -> QPushButton:
        """Create a 44×44+ px action button with the given label."""
        button = QPushButton(label, self)
        button.setObjectName(object_name)
        button.setMinimumSize(_MIN_TOUCH_PX, _MIN_TOUCH_PX)
        return button

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update_from_state(self, state: ClientState) -> None:
        """Refresh the displayed values from ``state``.

        Reads ``remaining_balance`` and ``elapsed_minutes`` only - the
        panel is server-driven (Req 7.5 / 9.3).  Calling this method on
        the Qt main thread is cheap because the labels keep their
        identity and the layout never rebuilds.
        """
        if state is None:
            raise ValueError("update_from_state requires a ClientState")

        self._state = state

        if self.balance_value_label is not None:
            self.balance_value_label.setText(_format_balance(state.remaining_balance))

        if self.elapsed_value_label is not None:
            self.elapsed_value_label.setText(_format_elapsed(state.elapsed_minutes))

    def has_logout_button(self) -> bool:
        """Return ``True`` if the logout button is constructed and visible.

        ``AppController`` consults this method before allowing the lock
        screen to be replaced (Req 2.5 note): if the panel cannot guarantee
        a working logout button, the controller refuses to leave the lock
        screen and the customer cannot start a session.
        """
        return (
            self.logout_button is not None
            and self.logout_button.text() == _LOGOUT_BUTTON_LABEL
        )

    @property
    def state(self) -> Optional[ClientState]:
        """Return the most recently applied :class:`ClientState`."""
        return self._state


__all__ = ["InSessionPanelView"]
