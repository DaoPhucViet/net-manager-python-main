"""LoginDialog - the modal login form launched from the lock screen.

Implements the login-dialog half of task 10.8 of the
``game-cafe-system-revamp`` spec.

Required behaviour
------------------

* Modal ``QDialog`` with a username field, a password field (echo masked),
  and a single submit button (Req 2.4).
* Emits :pyattr:`submit_clicked` with ``(username, password)`` when the
  user submits the form.  The dialog itself does NOT close on submit; the
  controller is responsible for calling :pyfunc:`accept` only after the
  server confirms a successful ``login_response`` (Req 7.2).
* :pyfunc:`set_error` displays the failure reason returned by
  ``Auth_Service`` while keeping the dialog open and the lock screen as
  the active view (Req 7.2).
* All interactive controls are ≥ 44×44 px to match the design's touch
  target rule reused from Req 2.6.

Qt binding
----------

The design pins PyQt5; legacy modules elsewhere import PyQt6.  We probe
PyQt5 first and fall back to PyQt6 so the dialog works under either
binding.  Tests skip when no binding is installed via
``pytest.importorskip``.
"""

from __future__ import annotations

from typing import Optional

# ---------------------------------------------------------------------------
# Qt binding probe
# ---------------------------------------------------------------------------

try:  # pragma: no cover - import probing
    from PyQt5.QtCore import Qt, pyqtSignal  # type: ignore
    from PyQt5.QtWidgets import (  # type: ignore
        QDialog,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QPushButton,
        QVBoxLayout,
        QWidget,
    )

    _QT_BINDING = "PyQt5"
except Exception:  # pragma: no cover
    try:
        from PyQt6.QtCore import Qt, pyqtSignal  # type: ignore
        from PyQt6.QtWidgets import (  # type: ignore
            QDialog,
            QHBoxLayout,
            QLabel,
            QLineEdit,
            QPushButton,
            QVBoxLayout,
            QWidget,
        )

        _QT_BINDING = "PyQt6"
    except Exception as _exc:  # noqa: BLE001
        raise ImportError(
            "client.app.views.login_dialog requires PyQt5 or PyQt6 to render"
        ) from _exc


# ---------------------------------------------------------------------------
# Surface labels
# ---------------------------------------------------------------------------

_TITLE = "Đăng nhập"
_USERNAME_LABEL = "Tên đăng nhập"
_PASSWORD_LABEL = "Mật khẩu"
_SUBMIT_LABEL = "Đăng nhập"
_CANCEL_LABEL = "Hủy"

# Minimum touch target size (px).  Matches the in-session panel buttons so
# the whole flow is usable on touch displays.
_MIN_TOUCH_PX = 44


# ---------------------------------------------------------------------------
# LoginDialog
# ---------------------------------------------------------------------------


def _password_echo_mode():
    """Return ``QLineEdit.EchoMode.Password`` on either Qt binding."""
    # PyQt5 exposes the enum as ``QLineEdit.Password`` directly; PyQt6 wraps
    # it under ``QLineEdit.EchoMode``.  Probe in priority order.
    try:
        return QLineEdit.EchoMode.Password  # type: ignore[attr-defined]
    except AttributeError:
        return QLineEdit.Password  # type: ignore[attr-defined]


class LoginDialog(QDialog):
    """Modal login dialog launched from :class:`LockScreenView`.

    The dialog is intentionally passive: it does not call the server and
    does not mutate ``ClientState``.  The controller listens to
    :pyattr:`submit_clicked`, dispatches the ``login_request`` over the
    ``Realtime_Channel`` and either calls :pyfunc:`accept` on success or
    :pyfunc:`set_error` on failure.
    """

    # Emitted when the user submits the form.  Carries the trimmed
    # username and the raw password (the controller is responsible for
    # treating the password as sensitive material).
    submit_clicked = pyqtSignal(str, str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        # Widgets - declared up-front so type checkers and tests can
        # introspect the public structure without poking private attrs.
        self.username_input: Optional[QLineEdit] = None
        self.password_input: Optional[QLineEdit] = None
        self.submit_button: Optional[QPushButton] = None
        self.cancel_button: Optional[QPushButton] = None
        self.error_label: Optional[QLabel] = None

        self._setup_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        """Build the widget tree and wire signals."""
        self.setObjectName("LoginDialog")
        self.setWindowTitle(_TITLE)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        # Username field --------------------------------------------------
        username_label = QLabel(_USERNAME_LABEL, self)
        username_label.setObjectName("LoginDialogUsernameLabel")
        layout.addWidget(username_label)

        self.username_input = QLineEdit(self)
        self.username_input.setObjectName("LoginDialogUsernameInput")
        self.username_input.setMinimumHeight(_MIN_TOUCH_PX)
        self.username_input.returnPressed.connect(self._on_submit)
        layout.addWidget(self.username_input)

        # Password field --------------------------------------------------
        password_label = QLabel(_PASSWORD_LABEL, self)
        password_label.setObjectName("LoginDialogPasswordLabel")
        layout.addWidget(password_label)

        self.password_input = QLineEdit(self)
        self.password_input.setObjectName("LoginDialogPasswordInput")
        self.password_input.setEchoMode(_password_echo_mode())
        self.password_input.setMinimumHeight(_MIN_TOUCH_PX)
        self.password_input.returnPressed.connect(self._on_submit)
        layout.addWidget(self.password_input)

        # Error label - hidden until ``set_error`` is called -------------
        self.error_label = QLabel("", self)
        self.error_label.setObjectName("LoginDialogErrorLabel")
        self.error_label.setAlignment(Qt.AlignCenter)
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        # Buttons ---------------------------------------------------------
        button_row = QHBoxLayout()
        button_row.setSpacing(12)

        self.cancel_button = QPushButton(_CANCEL_LABEL, self)
        self.cancel_button.setObjectName("LoginDialogCancelButton")
        self.cancel_button.setMinimumSize(_MIN_TOUCH_PX, _MIN_TOUCH_PX)
        self.cancel_button.clicked.connect(self.reject)
        button_row.addWidget(self.cancel_button)

        self.submit_button = QPushButton(_SUBMIT_LABEL, self)
        self.submit_button.setObjectName("LoginDialogSubmitButton")
        self.submit_button.setMinimumSize(_MIN_TOUCH_PX, _MIN_TOUCH_PX)
        # ``setDefault`` makes Enter activate the button on most platforms;
        # the explicit ``returnPressed`` wiring above guarantees it on
        # platforms where the default-button behaviour differs.
        self.submit_button.setDefault(True)
        self.submit_button.clicked.connect(self._on_submit)
        button_row.addWidget(self.submit_button)

        layout.addLayout(button_row)

        # Initial focus.
        self.username_input.setFocus()

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_submit(self) -> None:
        """Validate the form and emit :pyattr:`submit_clicked`.

        The dialog stays open: the controller is responsible for closing
        it via :pyfunc:`accept` only after a successful ``login_response``.
        On invalid input we display an inline error and remain open so the
        customer can correct the field (Req 7.2).
        """
        if self.username_input is None or self.password_input is None:
            return

        username = self.username_input.text().strip()
        password = self.password_input.text()

        if not username:
            self.set_error("Vui lòng nhập tên đăng nhập")
            self.username_input.setFocus()
            return
        if not password:
            self.set_error("Vui lòng nhập mật khẩu")
            self.password_input.setFocus()
            return

        # Clear any stale error before re-submitting.
        self.clear_error()
        self.submit_clicked.emit(username, password)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_error(self, reason: str) -> None:
        """Display the failure reason returned by ``Auth_Service``.

        Per Req 7.2 the lock screen remains the active view: the dialog
        stays open, the password field is cleared and refocused so the
        customer can retry, and the inline error label shows ``reason``
        verbatim.
        """
        message = (reason or "").strip() or "Đăng nhập thất bại"
        if self.error_label is not None:
            self.error_label.setText(message)
            self.error_label.setVisible(True)
        if self.password_input is not None:
            self.password_input.clear()
            self.password_input.setFocus()

    def clear_error(self) -> None:
        """Hide the inline error label."""
        if self.error_label is not None:
            self.error_label.clear()
            self.error_label.setVisible(False)

    def credentials(self) -> tuple[str, str]:
        """Return the current ``(username, password)`` tuple.

        Useful for the controller to read the form state without
        re-emitting the submit signal (e.g. on a retry path).
        """
        username = self.username_input.text().strip() if self.username_input else ""
        password = self.password_input.text() if self.password_input else ""
        return username, password


__all__ = ["LoginDialog"]
