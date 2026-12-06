"""LockScreenView - the borderless, always-on-top fullscreen lock view.

Implements task 10.4 of the ``game-cafe-system-revamp`` spec.

Required behaviour
------------------

* Borderless ``Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint`` window
  that fills the primary monitor (Req 2.1).
* Renders four pieces of content (Req 2.3):

    1. the cafe logo (placeholder ``QLabel`` for now),
    2. the resolved machine name from ``ClientState.tenmay`` (or a
       ``"Pending..."`` placeholder while the server has not yet pushed
       ``connected_ack``),
    3. a realtime connection-status string,
    4. exactly one button labelled ``"Đăng nhập"`` (Vietnamese surface
       label per the existing UI; the spec calls it the single ``login``
       entry point).

* :meth:`apply_force_fullscreen` re-enters fullscreen and raises the
  window to the foreground in response to a ``force_fullscreen`` push
  from ``Lock_Controller`` (Req 2.7 / 5.6).  ``QWidget.raise_`` is the
  Qt 5 / Qt 6 spelling, accompanied by ``activateWindow()``; both are
  cheap enough to fit comfortably inside the 1-second budget.

Qt binding
----------

The design pins PyQt5 (see ``server/requirements.txt``).  Some legacy
modules in this repository import PyQt6, so we probe in priority order
and fall back to a tiny shim *only* for type-resolution purposes (no
real rendering).  Tests skip when no binding is installed using
``pytest.importorskip``.
"""

from __future__ import annotations

import logging
from typing import Optional

# ---------------------------------------------------------------------------
# Qt binding probe
# ---------------------------------------------------------------------------
#
# Try PyQt5 first (the design-mandated binding), then PyQt6, then raise
# ``ImportError`` at module import time so callers know the lock screen
# cannot render without a Qt binding.  The Qt-compat shim in
# ``client/app/socket/client.py`` is intentionally limited to ``QObject``
# and ``pyqtSignal``; building a real top-level widget without Qt is not
# something the test suite needs.

_log = logging.getLogger(__name__)
_QT_BINDING: str

try:  # pragma: no cover - import probing
    from PyQt5.QtCore import Qt, pyqtSignal  # type: ignore
    from PyQt5.QtWidgets import (  # type: ignore
        QApplication,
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
            QApplication,
            QLabel,
            QPushButton,
            QVBoxLayout,
            QWidget,
        )

        _QT_BINDING = "PyQt6"
    except Exception as _exc:  # noqa: BLE001
        # Re-raise as ImportError so consumers (and tests) can detect the
        # missing dependency cleanly.
        raise ImportError(
            "client.app.views.lock_screen requires PyQt5 or PyQt6 to render"
        ) from _exc


from client.app.models.client_state import (
    CONNECTION_CONNECTED,
    CONNECTION_CONNECTING,
    CONNECTION_DISCONNECTED,
    CONNECTION_ERROR,
    ClientState,
)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Surface labels.  Kept in Vietnamese to match the rest of the customer-
# facing UI (the existing ``fullscreen_login`` uses the same wording).
_BUTTON_LABEL = "Đăng nhập"
_LOGO_PLACEHOLDER = "Cafe Logo"
_MACHINE_PENDING_PLACEHOLDER = "Pending..."

# Mapping from ``ClientState.connection_status`` constants to the human-
# readable string the lock screen renders.  Keys cover every value the
# state machine in :mod:`client.app.models.client_state` may emit.
_CONNECTION_STATUS_TEXT: dict[str, str] = {
    CONNECTION_DISCONNECTED: "Mất kết nối",
    CONNECTION_CONNECTING: "Đang kết nối...",
    CONNECTION_CONNECTED: "Đã kết nối",
    CONNECTION_ERROR: "Lỗi kết nối",
}


# ---------------------------------------------------------------------------
# LockScreenView
# ---------------------------------------------------------------------------


# ``Qt.WindowFlags`` resolves to a different enum on PyQt5 vs PyQt6 but the
# bitwise composition below works on both bindings.
def _frameless_top_flags():
    """Return ``Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint`` flags.

    Qt 6 namespaces window flags under ``Qt.WindowType``; the bare
    ``Qt.FramelessWindowHint`` access still works on both PyQt5 and the
    PyQt6 shim layer because Qt re-exports the values at the top level.
    """
    return Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint


class LockScreenView(QWidget):
    """Fullscreen lock screen rendered while no customer is logged in.

    The view is intentionally passive: it never mutates ``ClientState``
    on its own.  ``AppController`` wires the ``login_requested`` signal
    to the login dialog and calls :meth:`update_from_state` whenever
    ``ClientState`` changes.
    """

    # Emitted when the user clicks the single ``Đăng nhập`` button.
    # The controller is responsible for showing the login dialog.
    login_requested = pyqtSignal()

    def __init__(
        self,
        state: ClientState,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)

        if state is None:
            raise ValueError("LockScreenView requires a ClientState instance")

        self._state: ClientState = state

        # Widgets populated by ``setup_ui``.  Declared here so that type
        # checkers and tests can introspect the public structure.
        self.logo_label: Optional[QLabel] = None
        self.machine_label: Optional[QLabel] = None
        self.status_label: Optional[QLabel] = None
        self.login_button: Optional[QPushButton] = None

        self.setup_ui()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def state(self) -> ClientState:
        """Return the bound :class:`ClientState` (read-only view)."""
        return self._state

    def setup_ui(self) -> None:
        """Build the widget tree and configure window flags / geometry.

        The method is idempotent so tests can call it multiple times
        without leaking layouts.  Children created on a previous call
        are deleted before the new layout is attached.
        """
        # Window-level configuration.
        self.setObjectName("LockScreenView")
        self.setWindowTitle("Game Cafe - Lock Screen")
        self.setWindowFlags(_frameless_top_flags())

        # Cover the primary monitor.  ``QApplication.primaryScreen`` may
        # return ``None`` in headless environments; in that case we fall
        # back to a sensible default geometry so the view still renders
        # under offscreen Qt platforms (e.g. ``QT_QPA_PLATFORM=offscreen``).
        screen = QApplication.primaryScreen() if QApplication.instance() else None
        if screen is not None:
            self.setGeometry(screen.geometry())
        else:
            self.resize(1280, 720)

        # Replace any previous layout so ``setup_ui`` is idempotent.
        old_layout = self.layout()
        if old_layout is not None:
            # Detach widgets and schedule deletion of the old layout.
            QWidget().setLayout(old_layout)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(48, 48, 48, 48)
        layout.setSpacing(24)
        layout.setAlignment(Qt.AlignCenter)

        # 1. Cafe logo - placeholder QLabel for now.  A future task can
        #    swap the text for a QPixmap without changing this view's
        #    public surface.
        self.logo_label = QLabel(_LOGO_PLACEHOLDER, self)
        self.logo_label.setObjectName("LockScreenLogo")
        self.logo_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.logo_label)

        # 2. Resolved machine name; ``Pending...`` until the server has
        #    pushed ``connected_ack``.
        self.machine_label = QLabel(self)
        self.machine_label.setObjectName("LockScreenMachineName")
        self.machine_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.machine_label)

        # 3. Realtime connection status string.
        self.status_label = QLabel(self)
        self.status_label.setObjectName("LockScreenConnectionStatus")
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)

        # 4. Single login entry point - the only interactive control on
        #    the lock screen (Req 2.3).  Sized at the design's 44px
        #    minimum touch target (Req 2.6).
        self.login_button = QPushButton(_BUTTON_LABEL, self)
        self.login_button.setObjectName("LockScreenLoginButton")
        self.login_button.setMinimumSize(220, 56)
        self.login_button.clicked.connect(self.login_requested.emit)
        layout.addWidget(self.login_button, alignment=Qt.AlignCenter)

        # Initial render.
        self.update_from_state()

    def update_from_state(self) -> None:
        """Refresh the machine name and connection-status labels.

        Reads from the bound :class:`ClientState`.  Safe to call from
        the Qt main thread on every state change; the widgets keep their
        identity so layout shifts do not occur.
        """
        if self.machine_label is not None:
            tenmay = self._state.tenmay
            self.machine_label.setText(
                tenmay if tenmay else _MACHINE_PENDING_PLACEHOLDER
            )

        if self.status_label is not None:
            status = self._state.connection_status
            self.status_label.setText(
                _CONNECTION_STATUS_TEXT.get(status, status or "")
            )

    def apply_force_fullscreen(self) -> None:
        """Handle a ``force_fullscreen`` push from ``Lock_Controller``.

        Re-enters fullscreen and brings the window to the foreground.
        The two ``raise`` / ``activate`` calls are issued back-to-back
        so the OS receives the activation request as soon as the
        fullscreen flag is set, satisfying the 1-second budget in
        Req 2.7 even on slower machines.
        """
        # Ensure window flags are still the lock-screen flags; some
        # window managers strip ``WindowStaysOnTopHint`` when a window
        # has been minimized, so we re-apply before showing.
        if self.windowFlags() != _frameless_top_flags():
            self.setWindowFlags(_frameless_top_flags())

        screen = QApplication.primaryScreen() if QApplication.instance() else None
        if screen is not None:
            self.setGeometry(screen.geometry())

        self.showFullScreen()
        self.raise_()
        self.activateWindow()


__all__ = ["LockScreenView"]
