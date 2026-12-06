"""
Client Page Logic - Logic xử lý cho Client UI
Kết nối các dialogs với AppController và cập nhật UI
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from typing import Dict, List, Any, Optional
from PyQt6.QtWidgets import (
    QTableWidgetItem, QTableWidget, QComboBox, QLineEdit, QLabel,
    QMessageBox, QPushButton, QTextEdit
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtGui import QFont


class ClientPageLogic:
    """Logic xử lý cho Client UI"""

    def __init__(self, controller=None, panel=None):
        self.controller = controller
        self.panel = panel
        self._current_customer = None
        self._session_start_time = None

    # ==================== PANEL SETUP ====================

    def setup_panel(self, panel):
        """Thiết lập panel chính"""
        self.panel = panel

        # Cập nhật thông tin máy
        if self.controller:
            computer_name = self.controller.computer_name
            self._update_machine_name(computer_name)

        # Kết nối các nút
        self._connect_panel_buttons()

        # Cập nhật trạng thái đăng nhập
        self._update_login_status(False)

        # Bắt đầu timer cập nhật thời gian
        self._start_timer()

    def _connect_panel_buttons(self):
        """Kết nối các nút trên panel"""
        if not self.panel:
            return

        # Tìm và kết nối các nút
        buttons = {
            'btnClientLogin': self._on_login_click,
            'btnClientLogout': self._on_logout_click,
            'btnOpenServiceDialog': self._on_service_click,
            'btnOpenUtilitiesDialog': self._on_utilities_click,
            'btnOpenChatDialog': self._on_chat_click,
            'btnOpenCustomerInfoDialog': self._on_customer_info_click,
            'btnLockWorkstation': self._on_lock_click,
            'btnClientHelp': self._on_help_click,
        }

        for btn_name, handler in buttons.items():
            btn = self._find_child(QPushButton, btn_name)
            if btn:
                btn.clicked.connect(handler)

    def _find_child(self, widget_type, object_name):
        """Tìm child widget"""
        if self.panel:
            return self.panel.findChild(widget_type, object_name)
        return None

    def _update_machine_name(self, name: str):
        """Cập nhật tên máy"""
        label = self._find_child(QLabel, 'labelMachineName')
        if label:
            label.setText(name)

    def _update_login_status(self, is_logged_in: bool, username: str = ""):
        """Cập nhật trạng thái đăng nhập"""
        status_label = self._find_child(QLabel, 'labelClientSessionStatus')
        if status_label:
            if is_logged_in:
                status_label.setText(f"Đã đăng nhập: {username}")
            else:
                status_label.setText("Chưa đăng nhập")

    def _start_timer(self):
        """Bắt đầu timer cập nhật thời gian"""
        self._timer = QTimer()
        self._timer.timeout.connect(self._update_time_display)
        self._timer.start(1000)

    def _update_time_display(self):
        """Cập nhật thời gian hiển thị"""
        from datetime import datetime
        time_label = self._find_child(QLabel, 'labelCurrentTime')
        if time_label:
            time_label.setText(datetime.now().strftime("%H:%M:%S"))

    # ==================== BUTTON HANDLERS ====================

    def _on_login_click(self):
        """Xử lý đăng nhập"""
        self._show_message("Đăng nhập", "Vui lòng sử dụng màn hình đăng nhập chính")

    def _on_logout_click(self):
        """Xử lý đăng xuất"""
        if self.controller:
            self.controller.logout()
        self._update_login_status(False)
        self._show_message("Đăng xuất", "Đã đăng xuất thành công")

    def _on_service_click(self):
        """Xử lý gọi dịch vụ"""
        # Mở dialog đặt đồ
        print("📋 Mở dialog đặt dịch vụ")

    def _on_utilities_click(self):
        """Xử lý mở tiện ích"""
        print("⚙️ Mở hộp tiện ích")

    def _on_chat_click(self):
        """Xử lý chat với nhân viên"""
        print("💬 Mở chat")

    def _on_customer_info_click(self):
        """Xử lý thông tin khách hàng"""
        print("👤 Mở thông tin khách hàng")

    def _on_lock_click(self):
        """Xử lý khóa máy"""
        reply = QMessageBox.question(
            self.panel,
            "Khóa máy",
            "Bạn có muốn khóa máy không?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            if self.controller:
                self.controller.lock_computer_request()
            self._show_message("Khóa máy", "Yêu cầu khóa máy đã được gửi")

    def _on_help_click(self):
        """Xử lý trợ giúp"""
        self._show_message("Trợ giúp", "Liên hệ quản trị viên: 0123-456-789\n\nGame Center Manager v1.0")

    def _show_message(self, title: str, message: str):
        """Hiển thị message box"""
        QMessageBox.information(self.panel, title, message)

    # ==================== DIALOG HANDLERS ====================

    def setup_login_dialog(self, dialog):
        """Thiết lập login dialog"""
        # Tìm các elements
        username_input = dialog.findChild(QLineEdit, 'lineEditUsername')
        password_input = dialog.findChild(QLineEdit, 'lineEditPassword')
        submit_btn = dialog.findChild(QPushButton, 'btnSubmitLogin')
        error_label = dialog.findChild(QLabel, 'labelLoginError')

        if submit_btn:
            submit_btn.clicked.connect(lambda: self._submit_login(dialog, username_input, password_input, error_label))

    def _submit_login(self, dialog, username_input, password_input, error_label):
        """Xử lý submit login"""
        username = username_input.text().strip() if username_input else ""
        password = password_input.text().strip() if password_input else ""

        if not username:
            if error_label:
                error_label.setText("Vui lòng nhập tên đăng nhập")
                error_label.setVisible(True)
            return

        if not password:
            if error_label:
                error_label.setText("Vui lòng nhập mật khẩu")
                error_label.setVisible(True)
            return

        if error_label:
            error_label.setVisible(False)

        # Gửi yêu cầu đăng nhập
        if self.controller:
            self.controller.login(username, password)

        # Cập nhật UI (demo mode)
        self._current_customer = {'username': username}
        self._update_login_status(True, username)

        # Đóng dialog
        if hasattr(dialog, 'accept'):
            dialog.accept()
        elif hasattr(dialog, 'close'):
            dialog.close()

    def setup_service_dialog(self, dialog):
        """Thiết lập service dialog"""
        # Tải danh sách dịch vụ
        self._load_services_to_dialog(dialog)

        # Kết nối nút submit
        submit_btn = dialog.findChild(QPushButton, 'btnSubmitServiceOrder')
        if submit_btn:
            submit_btn.clicked.connect(lambda: self._submit_service_order(dialog))

    def _load_services_to_dialog(self, dialog):
        """Tải danh sách dịch vụ vào dialog"""
        # Demo data - trong thực tế sẽ lấy từ controller/server
        demo_services = [
            {'MADICHVU': 1, 'TENDICHVU': 'Nước suối', 'DONGIA': 5000, 'LOAIDICHVU': 'Đồ uống'},
            {'MADICHVU': 2, 'TENDICHVU': 'Cà phê', 'DONGIA': 15000, 'LOAIDICHVU': 'Đồ uống'},
            {'MADICHVU': 3, 'TENDICHVU': 'Trà đá', 'DONGIA': 5000, 'LOAIDICHVU': 'Đồ uống'},
            {'MADICHVU': 4, 'TENDICHVU': 'Nước ngọt', 'DONGIA': 10000, 'LOAIDICHVU': 'Đồ uống'},
            {'MADICHVU': 5, 'TENDICHVU': 'Mì gói', 'DONGIA': 15000, 'LOAIDICHVU': 'Đồ ăn'},
            {'MADICHVU': 6, 'TENDICHVU': 'Bánh mì', 'DONGIA': 15000, 'LOAIDICHVU': 'Đồ ăn'},
        ]

        # Tìm table widget
        table = dialog.findChild(QTableWidget, 'tableAvailableServices')
        if table:
            table.setRowCount(len(demo_services))
            for i, svc in enumerate(demo_services):
                table.setItem(i, 0, QTableWidgetItem(svc['TENDICHVU']))
                table.setItem(i, 1, QTableWidgetItem(svc['LOAIDICHVU']))
                table.setItem(i, 2, QTableWidgetItem(f"{svc['DONGIA']:,}đ"))

    def _submit_service_order(self, dialog):
        """Xử lý đặt dịch vụ"""
        table = dialog.findChild(QTableWidget, 'tableRequestedServices')
        error_label = dialog.findChild(QLabel, 'labelServiceOrderError')

        if table is None or table.rowCount() <= 0:
            if error_label:
                error_label.setText("Chưa có dịch vụ nào được chọn")
                error_label.setVisible(True)
            return

        # Lấy items từ table
        items = []
        for i in range(table.rowCount()):
            name_item = table.item(i, 0)
            qty_item = table.item(i, 2)
            if name_item:
                items.append({
                    'name': name_item.text(),
                    'quantity': int(qty_item.text()) if qty_item else 1
                })

        # Gửi order
        if self.controller and items:
            success = self.controller.order_service(items)
            if success:
                self._show_message("Thành công", "Đã gửi yêu cầu đặt dịch vụ")
                if hasattr(dialog, 'accept'):
                    dialog.accept()
            else:
                if error_label:
                    error_label.setText("Gửi yêu cầu thất bại")
                    error_label.setVisible(True)
        else:
            # Demo mode
            self._show_message("Thành công", "Đã gửi yêu cầu đặt dịch vụ (Demo)")

    def setup_deposit_dialog(self, dialog):
        """Thiết lập deposit dialog"""
        submit_btn = dialog.findChild(QPushButton, 'btnSubmitDeposit')
        if submit_btn:
            submit_btn.clicked.connect(lambda: self._submit_deposit(dialog))

    def _submit_deposit(self, dialog):
        """Xử lý nạp tiền"""
        amount_input = dialog.findChild(QLineEdit, 'lineEditDepositAmount')
        method_combo = dialog.findChild(QComboBox, 'comboDepositPaymentMethod')
        result_label = dialog.findChild(QLabel, 'labelDepositResult')

        amount_text = amount_input.text().strip().replace(",", "").replace(".", "") if amount_input else ""

        if not amount_text.isdigit() or int(amount_text) <= 0:
            if result_label:
                result_label.setText("Số tiền không hợp lệ")
            return

        amount = int(amount_text)
        method = method_combo.currentText() if method_combo else "TIỀN MẶT"

        if self.controller:
            success = self.controller.deposit(amount, method)
            if success:
                if result_label:
                    result_label.setText(f"Đã nạp {amount:,} VNĐ thành công!")
            else:
                if result_label:
                    result_label.setText("Nạp tiền thất bại")
        else:
            if result_label:
                result_label.setText(f"Đã nạp {amount:,} VNĐ (Demo)")

    def setup_change_password_dialog(self, dialog):
        """Thiết lập change password dialog"""
        submit_btn = dialog.findChild(QPushButton, 'btnSaveChangePassword')
        if submit_btn:
            submit_btn.clicked.connect(lambda: self._submit_change_password(dialog))

    def _submit_change_password(self, dialog):
        """Xử lý đổi mật khẩu"""
        current_input = dialog.findChild(QLineEdit, 'lineEditCurrentPassword')
        new_input = dialog.findChild(QLineEdit, 'lineEditNewPassword')
        confirm_input = dialog.findChild(QLineEdit, 'lineEditConfirmNewPassword')
        result_label = dialog.findChild(QLabel, 'labelChangePasswordResult')

        current = current_input.text().strip() if current_input else ""
        new_pass = new_input.text().strip() if new_input else ""
        confirm = confirm_input.text().strip() if confirm_input else ""

        if not current or not new_pass or not confirm:
            if result_label:
                result_label.setText("Không được bỏ trống các trường")
            return

        if new_pass != confirm:
            if result_label:
                result_label.setText("Mật khẩu mới không khớp")
            return

        if len(new_pass) < 6:
            if result_label:
                result_label.setText("Mật khẩu phải có ít nhất 6 ký tự")
            return

        if self.controller:
            success = self.controller.change_password(current, new_pass)
            if success:
                if result_label:
                    result_label.setText("Đổi mật khẩu thành công!")
                if hasattr(dialog, 'accept'):
                    dialog.accept()
            else:
                if result_label:
                    result_label.setText("Đổi mật khẩu thất bại")
        else:
            if result_label:
                result_label.setText("Đổi mật khẩu thành công (Demo)")

    def setup_chat_dialog(self, dialog):
        """Thiết lập chat dialog"""
        send_btn = dialog.findChild(QPushButton, 'btnSendChatMessage')
        if send_btn:
            send_btn.clicked.connect(lambda: self._send_chat_message(dialog))
        empty_label = dialog.findChild(QLabel, 'labelChatEmpty')
        messages_box = dialog.findChild(QTextEdit, 'textEditChatMessages')
        if empty_label:
            has_messages = bool(messages_box and messages_box.toPlainText().strip())
            empty_label.setVisible(not has_messages)

    def _send_chat_message(self, dialog):
        """Gửi tin nhắn chat"""
        input_box = dialog.findChild(QTextEdit, 'textEditChatInput')
        messages_box = dialog.findChild(QTextEdit, 'textEditChatMessages')
        empty_label = dialog.findChild(QLabel, 'labelChatEmpty')

        text = input_box.toPlainText().strip() if input_box else ""
        if not text:
            return

        # Thêm vào messages
        if messages_box:
            current = messages_box.toPlainText()
            timestamp = "Khách"
            new_message = f"{current}\n{timestamp}: {text}" if current else f"{timestamp}: {text}"
            messages_box.setPlainText(new_message)
        if empty_label:
            empty_label.setVisible(False)

        # Gửi lên server
        if self.controller:
            self.controller.send_chat(text)

        # Clear input
        if input_box:
            input_box.clear()

    # ==================== SOCKET EVENT HANDLERS ====================

    def on_login_success(self, data: dict):
        """Xử lý đăng nhập thành công"""
        self._current_customer = data
        username = data.get('customer_name', 'Khách')
        self._update_login_status(True, username)

    def on_login_failed(self, message: str):
        """Xử lý đăng nhập thất bại"""
        self._show_message("Đăng nhập thất bại", message)

    def on_logout_success(self):
        """Xử lý đăng xuất thành công"""
        self._current_customer = None
        self._update_login_status(False)

    def on_order_success(self, data: dict):
        """Xử lý đặt hàng thành công"""
        self._show_message("Thành công", "Đặt dịch vụ thành công!")

    def on_order_failed(self, message: str):
        """Xử lý đặt hàng thất bại"""
        self._show_message("Thất bại", message)

    def on_lock_received(self, reason: str, message: str):
        """Xử lý nhận lệnh khóa từ server"""
        self._show_message("Khóa máy", f"{message}\n\nLý do: {reason}")

    def on_unlock_received(self):
        """Xử lý nhận lệnh mở khóa"""
        self._show_message("Mở khóa", "Máy đã được mở khóa")

    def on_notification_received(self, title: str, message: str):
        """Xử lý nhận thông báo"""
        self._show_message(title, message)

    def on_shutdown_received(self, timeout: int, reason: str):
        """Xử lý nhận lệnh tắt máy"""
        self._show_message("Tắt máy", f"{reason}\n\nSẽ tắt sau {timeout} giây")


# ==================== CONTROLLER EXTENSIONS ====================

def extend_controller(controller):
    """Mở rộng AppController với các method bổ sung"""
    if not controller:
        return controller

    # Thêm method lock_computer_request
    if not hasattr(controller, 'lock_computer_request'):
        def lock_computer_request(self):
            """Yêu cầu khóa máy"""
            print("🔒 Yêu cầu khóa máy")
            # Gửi lệnh khóa tới server để admin duyệt
            if self.socket_client:
                self.socket_client.send_message({
                    'type': 'lock_request',
                    'computer_id': self.computer_id,
                    'reason': 'Khách yêu cầu'
                })
        controller.lock_computer_request = lock_computer_request.__get__(controller, type(controller))

    # Thêm method send_chat
    if not hasattr(controller, 'send_chat'):
        def send_chat(self, message: str):
            """Gửi tin nhắn chat"""
            if self.socket_client:
                self.socket_client.send_message({
                    'type': 'chat',
                    'computer_id': self.computer_id,
                    'message': message
                })
        controller.send_chat = send_chat.__get__(controller, type(controller))

    return controller
