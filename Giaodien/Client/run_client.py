# -*- coding: utf-8 -*-
"""Run the workstation client UI.

This runner keeps the client screens as Qt Designer `.ui` files. It only
loads and wires the interface for preview/use; real data operations should be
connected to backend services later.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Callable, Optional


BASE_DIR = Path(__file__).resolve().parent
PANEL_UI = BASE_DIR / "client_panel.ui"
STYLE_FILE = BASE_DIR / "client_style.qss"


def import_qt():
    """Import dung Qt binding cua project: PyQt6."""
    try:
        from PyQt6 import QtCore, QtWidgets, uic  # type: ignore
        return "pyqt6", QtCore, QtWidgets, None, uic
    except ImportError as exc:
        raise RuntimeError("Chua cai PyQt6. Hay cai: pip install PyQt6") from exc

QT_BINDING, QtCore, QtWidgets, QUiLoader, uic = import_qt()


def qt_enum(container, nested_name: str, fallback_name: str):
    value = container
    try:
        for part in nested_name.split("."):
            value = getattr(value, part)
        return value
    except AttributeError:
        return getattr(container, fallback_name)


def load_ui(path: Path, parent=None):
    if not path.exists():
        raise FileNotFoundError(f"Khong tim thay file UI: {path}")

    widget = uic.loadUi(str(path))
    if parent is not None and hasattr(widget, "setWindowModality"):
        widget.setWindowModality(qt_enum(QtCore.Qt, "WindowModality.WindowModal", "WindowModal"))
    return widget


def repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def set_label_state(label, text: str, state_class: str):
    if label is None:
        return
    label.setText(text)
    label.setProperty("class", state_class)
    label.setVisible(True)
    repolish(label)


def screen_for_widget(widget):
    app = QtWidgets.QApplication.instance()
    if widget is not None:
        window = widget.window() if hasattr(widget, "window") else widget
        handle = window.windowHandle() if hasattr(window, "windowHandle") else None
        if handle is not None and handle.screen() is not None:
            return handle.screen()

        screen_at = getattr(QtWidgets.QApplication, "screenAt", None)
        if screen_at is not None:
            screen = screen_at(window.frameGeometry().center())
            if screen is not None:
                return screen

    return app.primaryScreen() if app is not None else None


def center_window(window, reference=None):
    window.ensurePolished()

    screen = screen_for_widget(reference or window)
    if screen is None:
        return

    frame = window.frameGeometry()
    if frame.width() <= 0 or frame.height() <= 0:
        size = window.size()
        if size.width() <= 0 or size.height() <= 0:
            size = window.sizeHint()
        frame = QtCore.QRect(QtCore.QPoint(0, 0), size)

    frame.moveCenter(screen.availableGeometry().center())
    window.move(frame.topLeft())


class ClientUiRunner:
    def __init__(self, app):
        self.app = app
        self.panel = None

    def apply_style(self):
        if STYLE_FILE.exists():
            self.app.setStyleSheet(STYLE_FILE.read_text(encoding="utf-8"))

    def button(self, root, object_name: str):
        return root.findChild(QtWidgets.QPushButton, object_name)

    def label(self, root, object_name: str):
        return root.findChild(QtWidgets.QLabel, object_name)

    def line_edit(self, root, object_name: str):
        return root.findChild(QtWidgets.QLineEdit, object_name)

    def progress(self, root, object_name: str):
        return root.findChild(QtWidgets.QProgressBar, object_name)

    def connect_button(self, root, object_name: str, slot: Callable):
        button = self.button(root, object_name)
        if button is not None:
            button.clicked.connect(slot)

    def show_message(self, title: str, message: str):
        QtWidgets.QMessageBox.information(self.panel, title, message)

    def run(self):
        self.apply_style()
        self.panel = load_ui(PANEL_UI)
        self.panel.setWindowTitle("Client phòng net - máy trạm")
        self.configure_panel()
        self.panel.show()
        exec_app = getattr(self.app, "exec", None) or self.app.exec_
        return exec_app()

    def configure_panel(self):
        flags = self.panel.windowFlags()
        flags |= qt_enum(QtCore.Qt, "WindowType.WindowStaysOnTopHint", "WindowStaysOnTopHint")
        self.panel.setWindowFlags(flags)

        self.connect_button(
            self.panel,
            "btnClientLogin",
            lambda: self.open_dialog("client_login_dialog.ui", self.setup_login_dialog),
        )
        self.connect_button(
            self.panel,
            "btnOpenServiceDialog",
            lambda: self.open_dialog("client_service_order_dialog.ui", self.setup_service_dialog),
        )
        self.connect_button(
            self.panel,
            "btnOpenUtilitiesDialog",
            lambda: self.open_dialog("client_utilities_dialog.ui"),
        )
        self.connect_button(
            self.panel,
            "btnOpenChatDialog",
            lambda: self.open_dialog("client_chat_dialog.ui", self.setup_chat_dialog),
        )
        self.connect_button(
            self.panel,
            "btnOpenCustomerInfoDialog",
            lambda: self.open_dialog("client_customer_info_dialog.ui", self.setup_customer_info_dialog),
        )
        self.connect_button(self.panel, "btnClientLogout", self.logout_preview)
        self.connect_button(self.panel, "btnLockWorkstation", self.lock_preview)
        self.connect_button(self.panel, "btnClientHelp", self.help_preview)
        self.connect_button(self.panel, "btnCloseClientPanel", self.panel.close)
        self.connect_button(self.panel, "btnToggleClientPanel", self.toggle_panel_body)

    def open_dialog(self, ui_name: str, setup: Optional[Callable] = None, parent=None):
        parent = parent or self.panel
        dialog = load_ui(BASE_DIR / ui_name, parent)
        if setup is not None:
            setup(dialog)
        self.connect_standard_close_buttons(dialog)
        center_window(dialog, parent)

        exec_dialog = getattr(dialog, "exec", None) or getattr(dialog, "exec_", None)
        if exec_dialog is not None:
            exec_dialog()
        else:
            dialog.show()
        dialog.deleteLater()

    def connect_standard_close_buttons(self, dialog):
        close_button_names = [
            "btnCloseLogin",
            "btnCloseServiceOrder",
            "btnCloseUtilities",
            "btnCloseChat",
            "btnCloseCustomerInfo",
            "btnCancelChangePassword",
            "btnCancelUpdateCustomer",
            "btnCancelDeposit",
            "btnCloseToast",
        ]
        for name in close_button_names:
            self.connect_button(dialog, name, dialog.reject if hasattr(dialog, "reject") else dialog.close)

    def setup_login_dialog(self, dialog):
        self.connect_button(dialog, "btnSubmitLogin", lambda: self.submit_login(dialog))

    def submit_login(self, dialog):
        username = self.line_edit(dialog, "lineEditUsername")
        password = self.line_edit(dialog, "lineEditPassword")
        error_label = self.label(dialog, "labelLoginError")
        progress = self.progress(dialog, "progressLoginLoading")

        if progress is not None:
            progress.setVisible(False)

        if not username or not username.text().strip() or not password or not password.text().strip():
            set_label_state(error_label, "Tên đăng nhập và mật khẩu không được bỏ trống.", "error")
            return

        status = self.label(self.panel, "labelClientSessionStatus")
        if status is not None:
            status.setText(f"Đã đăng nhập: {username.text().strip()}")
        notice = self.label(self.panel, "labelClientNotice")
        set_label_state(notice, "Đăng nhập giao diện thành công. Cần nối backend để mở PHIENCHOI thật.", "success")
        dialog.accept()

    def setup_service_dialog(self, dialog):
        self.connect_button(dialog, "btnSubmitServiceOrder", lambda: self.submit_service_order(dialog))

    def submit_service_order(self, dialog):
        table = dialog.findChild(QtWidgets.QTableWidget, "tableRequestedServices")
        error_label = self.label(dialog, "labelServiceOrderError")
        notice_label = self.label(dialog, "labelServiceOrderNotice")

        if table is not None and table.rowCount() <= 0:
            set_label_state(error_label, "Chưa có dịch vụ trong danh sách yêu cầu.", "error")
            return

        set_label_state(
            notice_label,
            "Yêu cầu hợp lệ. Khi nối backend, thao tác này tạo DONDICHVU trạng thái ĐÃ GỌI.",
            "success",
        )

    def setup_chat_dialog(self, dialog):
        self.connect_button(dialog, "btnSendChatMessage", lambda: self.submit_chat_message(dialog))
        empty_label = self.label(dialog, "labelChatEmpty")
        messages = dialog.findChild(QtWidgets.QTextEdit, "textEditChatMessages")
        if empty_label is not None:
            has_messages = bool(messages and messages.toPlainText().strip())
            empty_label.setVisible(not has_messages)

    def submit_chat_message(self, dialog):
        input_box = dialog.findChild(QtWidgets.QTextEdit, "textEditChatInput")
        messages = dialog.findChild(QtWidgets.QTextEdit, "textEditChatMessages")
        empty_label = self.label(dialog, "labelChatEmpty")
        status = self.label(dialog, "labelChatSendStatus")
        error = self.label(dialog, "labelChatError")

        text = input_box.toPlainText().strip() if input_box is not None else ""
        if not text:
            set_label_state(error, "Vui lòng nhập nội dung tin nhắn.", "error")
            return

        if messages is not None:
            current = messages.toPlainText().strip()
            next_text = f"{current}\nKhách: {text}".strip()
            messages.setPlainText(next_text)
        if empty_label is not None:
            empty_label.setVisible(False)
        if input_box is not None:
            input_box.clear()
        set_label_state(status, "Tin nhắn đã được gửi.", "success")
        if error is not None:
            error.setVisible(False)

    def setup_customer_info_dialog(self, dialog):
        self.connect_button(
            dialog,
            "btnOpenChangePassword",
            lambda: self.open_dialog(
                "client_change_password_dialog.ui",
                self.setup_change_password_dialog,
                parent=dialog,
            ),
        )
        self.connect_button(
            dialog,
            "btnOpenDepositDialog",
            lambda: self.open_dialog("client_deposit_dialog.ui", self.setup_deposit_dialog, parent=dialog),
        )
        self.connect_button(
            dialog,
            "btnOpenUpdateCustomerInfo",
            lambda: self.open_dialog(
                "client_update_customer_dialog.ui",
                self.setup_update_customer_dialog,
                parent=dialog,
            ),
        )

    def setup_change_password_dialog(self, dialog):
        self.connect_button(dialog, "btnSaveChangePassword", lambda: self.submit_change_password(dialog))

    def submit_change_password(self, dialog):
        current = self.line_edit(dialog, "lineEditCurrentPassword")
        new = self.line_edit(dialog, "lineEditNewPassword")
        confirm = self.line_edit(dialog, "lineEditConfirmNewPassword")
        result = self.label(dialog, "labelChangePasswordResult")

        current_text = current.text() if current is not None else ""
        new_text = new.text() if new is not None else ""
        confirm_text = confirm.text() if confirm is not None else ""

        if not current_text or not new_text or not confirm_text:
            set_label_state(result, "Không được bỏ trống mật khẩu.", "error")
            return
        if len(new_text) < 6:
            set_label_state(result, "Mật khẩu mới nên có tối thiểu 6 ký tự.", "error")
            return
        if new_text != confirm_text:
            set_label_state(result, "Mật khẩu mới và nhập lại mật khẩu mới không khớp.", "error")
            return

        set_label_state(
            result,
            "Dữ liệu hợp lệ. Khi nối backend, ghi NHATKYHETHONG hành động ĐỔI MẬT KHẨU.",
            "success",
        )

    def setup_update_customer_dialog(self, dialog):
        self.connect_button(dialog, "btnSaveUpdateCustomer", lambda: self.submit_update_customer(dialog))

    def submit_update_customer(self, dialog):
        phone = self.line_edit(dialog, "lineEditUpdatePhone")
        result = self.label(dialog, "labelUpdateCustomerResult")
        phone_text = phone.text().strip() if phone is not None else ""

        if phone_text and not re.fullmatch(r"[0-9+ ]{8,15}", phone_text):
            set_label_state(result, "Số điện thoại không đúng định dạng.", "error")
            return

        set_label_state(
            result,
            "Dữ liệu hợp lệ. Khi nối backend, cập nhật KHACHHANG và ghi nhật ký hệ thống.",
            "success",
        )

    def setup_deposit_dialog(self, dialog):
        self.connect_button(dialog, "btnSubmitDeposit", lambda: self.submit_deposit(dialog))

    def submit_deposit(self, dialog):
        amount = self.line_edit(dialog, "lineEditDepositAmount")
        result = self.label(dialog, "labelDepositResult")
        raw_amount = amount.text().strip() if amount is not None else ""
        normalized = raw_amount.replace(".", "").replace(",", "").replace(" ", "")

        if not normalized.isdigit() or int(normalized) <= 0:
            set_label_state(result, "Số tiền nạp phải là số dương hợp lệ.", "error")
            return

        set_label_state(
            result,
            "Yêu cầu hợp lệ. Khi nối backend, tạo HOADON loại NẠP TIỀN và ghi NHATKYHETHONG.",
            "success",
        )

    def toggle_panel_body(self):
        panel_body = self.panel.findChild(QtWidgets.QFrame, "clientPanel")
        button = self.button(self.panel, "btnToggleClientPanel")
        if panel_body is None:
            return
        panel_body.setVisible(not panel_body.isVisible())
        if button is not None:
            button.setText("-" if panel_body.isVisible() else "+")
        self.panel.adjustSize()

    def logout_preview(self):
        status = self.label(self.panel, "labelClientSessionStatus")
        if status is not None:
            status.setText("Chưa đăng nhập")
        notice = self.label(self.panel, "labelClientNotice")
        set_label_state(notice, "Đã đăng xuất giao diện. Cần backend để kết thúc/gỡ phiên thật.", "notice")

    def lock_preview(self):
        self.show_message(
            "Khóa máy",
            "Nút này chỉ đang chạy giao diện. Khi nối backend/native agent, thao tác sẽ khóa máy trạm và ghi NHATKYHETHONG.",
        )

    def help_preview(self):
        self.show_message(
            "Trợ giúp",
            "Đây là giao diện client phòng net. Các thao tác dữ liệu cần được nối với API/backend hiện có.",
        )


def main(argv=None):
    argv = argv or sys.argv
    if "--preview-ui" not in argv:
        project_root = BASE_DIR.parents[1]
        root_text = str(project_root)
        if root_text not in sys.path:
            sys.path.insert(0, root_text)
        from client.app.views.giaodien_client_bridge import run_client_with_backend

        return run_client_with_backend(argv)

    app = QtWidgets.QApplication(argv)
    runner = ClientUiRunner(app)
    return runner.run()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
        QtWidgets.QMessageBox.critical(None, "Lỗi chạy client", str(exc))
        raise
