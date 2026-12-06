"""
Full Screen Login - Màn hình đăng nhập full screen cho Client
Hiển thị tên máy đang sử dụng/kết nối, không cho người dùng chọn máy
"""
import sys
import os
from typing import Optional, Callable, List, Dict, Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from PyQt6.QtWidgets import (QWidget, QLabel, QLineEdit, QPushButton, 
                              QProgressBar, QVBoxLayout, QHBoxLayout, QFrame)
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QFont, QColor, QPalette


class FullScreenLogin(QWidget):
    """
    Widget màn hình đăng nhập full screen
    - Hiển thị tên máy đang sử dụng/kết nối từ cấu hình Client
    - Không cho người dùng chọn máy trên màn hình đăng nhập
    - Sau khi đăng nhập thành công sẽ chuyển sang panel chính
    """
    
    # Signal khi đăng nhập thành công
    # Tên signal giữ lại để tương thích với ClientUiRunner.
    # Signal này chỉ nghĩa là form hợp lệ và cần gửi login request,
    # chưa phải đăng nhập thành công trên Server.
    login_success = pyqtSignal(str, str, int, str)  # username, computer_name, computer_id, password
    # Signal khi muốn thoát
    cancelled = pyqtSignal()
    def __init__(self, parent=None, server_host: str = None, server_port: int = None,
                 computer_id: int = None, computer_name: str = None):
        super().__init__(parent)

        if server_host is None or server_port is None:
            try:
                from client.config.settings import client_config
                server_host = server_host or client_config.SERVER_HOST
                server_port = server_port or client_config.SERVER_PORT
            except Exception:
                server_host = server_host or "26.139.136.59"
                server_port = server_port or 9999

        self.server_host = server_host
        self.server_port = int(server_port)
        
        # Máy hiện tại được lấy từ CLI/env/config của Client, không chọn trong UI.
        self.computers: List[Dict[str, Any]] = []
        self.selected_computer_id: Optional[int] = int(computer_id or 0)
        self.selected_computer_name: Optional[str] = (
            computer_name
            or (f"PC-{self.selected_computer_id:02d}" if self.selected_computer_id else "Đang chọn máy trống")
        )
        
        # Connection state
        self._connection_status = "connecting"  # connecting, connected, disconnected
        self._connected_clients = 0
        
        # UI elements
        self.combo_station = None  # Tương thích code cũ; UI mới không dùng combo chọn máy.
        self.label_selected_station: Optional[QLabel] = None
        self.line_username: Optional[QLineEdit] = None
        self.line_password: Optional[QLineEdit] = None
        self.label_error: Optional[QLabel] = None
        self.btn_login: Optional[QPushButton] = None
        self.progress_login: Optional[QProgressBar] = None
        self.label_connection: Optional[QLabel] = None
        
        # Tạo UI
        self._create_ui()
    
    def _create_ui(self):
        """Tạo UI đầy đủ cho màn hình đăng nhập"""
        # Set full screen
        self.setWindowTitle("Đăng nhập - Game Center Manager")
        
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Background widget với gradient effect
        background = QWidget(self)
        background.setObjectName("backgroundWidget")
        background.setStyleSheet("""
            QWidget#backgroundWidget {
                background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:1, y2:1,
                    stop:0 #1a1a2e,
                    stop:0.5 #16213e,
                    stop:1 #0f3460);
            }
        """)
        
        bg_layout = QVBoxLayout(background)
        bg_layout.setContentsMargins(0, 0, 0, 0)
        bg_layout.setSpacing(0)
        
        # ========== HEADER ==========
        header_frame = QFrame()
        header_frame.setMaximumHeight(80)
        header_frame.setStyleSheet("""
            QFrame {
                background-color: rgba(0, 0, 0, 0.4);
            }
        """)
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(30, 10, 30, 10)
        
        # Logo
        logo_label = QLabel("GCM")
        logo_label.setMinimumSize(50, 50)
        logo_label.setMaximumSize(50, 50)
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_label.setStyleSheet("""
            QLabel {
                background-color: #e94560;
                color: white;
                border-radius: 8px;
                font-size: 18px;
                font-weight: bold;
            }
        """)
        header_layout.addWidget(logo_label)
        
        # Title
        title_layout = QVBoxLayout()
        title_layout.setSpacing(2)
        
        app_title = QLabel("Game Center Manager")
        app_title.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 24px;
                font-weight: bold;
            }
        """)
        title_layout.addWidget(app_title)
        
        app_subtitle = QLabel("Hệ thống quản lý quán game")
        app_subtitle.setStyleSheet("""
            QLabel {
                color: rgba(255, 255, 255, 0.7);
                font-size: 12px;
            }
        """)
        title_layout.addWidget(app_subtitle)
        header_layout.addLayout(title_layout)
        
        header_layout.addStretch()
        
        # Connection status
        self.label_connection = QLabel("Đang kết nối...")
        self.label_connection.setStyleSheet("""
            QLabel {
                color: #ffc107;
                font-size: 12px;
            }
        """)
        header_layout.addWidget(self.label_connection)
        
        bg_layout.addWidget(header_frame)
        bg_layout.addStretch()
        
        # ========== LOGIN CARD ==========
        login_card = QFrame()
        login_card.setMinimumSize(400, 450)
        login_card.setMaximumSize(450, 500)
        login_card.setStyleSheet("""
            QFrame {
                background-color: rgba(255, 255, 255, 0.97);
                border-radius: 16px;
                border: 1px solid rgba(255, 255, 255, 0.2);
            }
        """)
        card_layout = QVBoxLayout(login_card)
        card_layout.setContentsMargins(30, 30, 30, 30)
        card_layout.setSpacing(16)
        
        # Welcome text
        welcome_label = QLabel("Chào mừng bạn!")
        welcome_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        welcome_label.setStyleSheet("""
            QLabel {
                color: #1a1a2e;
                font-size: 28px;
                font-weight: bold;
            }
        """)
        card_layout.addWidget(welcome_label)
        
        subtitle_label = QLabel("Vui lòng đăng nhập để sử dụng máy này")
        subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle_label.setStyleSheet("""
            QLabel {
                color: #666;
                font-size: 13px;
            }
        """)
        card_layout.addWidget(subtitle_label)
        
        # Current station display - không còn combo chọn máy.
        station_label = QLabel("Máy đang sử dụng")
        station_label.setStyleSheet("""
            QLabel {
                color: #333;
                font-size: 14px;
                font-weight: bold;
            }
        """)
        card_layout.addWidget(station_label)
        
        self.label_selected_station = QLabel(self._current_machine_text())
        self.label_selected_station.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_selected_station.setStyleSheet("""
            QLabel {
                color: #0078d4;
                font-size: 16px;
                font-weight: bold;
                padding: 8px;
                background-color: #e3f2fd;
                border-radius: 6px;
            }
        """)
        card_layout.addWidget(self.label_selected_station)
        
        # Username
        username_label = QLabel("Tên đăng nhập / Số điện thoại")
        username_label.setStyleSheet("""
            QLabel {
                color: #333;
                font-size: 13px;
                font-weight: 500;
            }
        """)
        card_layout.addWidget(username_label)
        
        self.line_username = QLineEdit()
        self.line_username.setMinimumHeight(44)
        self.line_username.setPlaceholderText("Nhập tên đăng nhập hoặc số điện thoại")
        self.line_username.setStyleSheet("""
            QLineEdit {
                background-color: white;
                border: 2px solid #ddd;
                border-radius: 8px;
                padding: 10px 14px;
                font-size: 14px;
                color: #333;
            }
            QLineEdit:focus {
                border: 2px solid #0078d4;
                background-color: #f8fbff;
            }
            QLineEdit:hover {
                border: 2px solid #0078d4;
            }
        """)
        self.line_username.returnPressed.connect(self._on_login_click)
        card_layout.addWidget(self.line_username)
        
        # Password
        password_label = QLabel("Mật khẩu")
        password_label.setStyleSheet("""
            QLabel {
                color: #333;
                font-size: 13px;
                font-weight: 500;
            }
        """)
        card_layout.addWidget(password_label)
        
        self.line_password = QLineEdit()
        self.line_password.setMinimumHeight(44)
        self.line_password.setPlaceholderText("Nhập mật khẩu")
        self.line_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.line_password.setStyleSheet("""
            QLineEdit {
                background-color: white;
                border: 2px solid #ddd;
                border-radius: 8px;
                padding: 10px 14px;
                font-size: 14px;
                color: #333;
            }
            QLineEdit:focus {
                border: 2px solid #0078d4;
                background-color: #f8fbff;
            }
            QLineEdit:hover {
                border: 2px solid #0078d4;
            }
        """)
        self.line_password.returnPressed.connect(self._on_login_click)
        card_layout.addWidget(self.line_password)
        
        # Error label
        self.label_error = QLabel("")
        self.label_error.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_error.setStyleSheet("""
            QLabel {
                color: #d32f2f;
                background-color: #ffebee;
                padding: 10px 14px;
                border-radius: 6px;
                font-size: 12px;
            }
        """)
        self.label_error.setVisible(False)
        card_layout.addWidget(self.label_error)
        
        # Login button
        self.btn_login = QPushButton("Đăng nhập")
        self.btn_login.setMinimumHeight(50)
        self.btn_login.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_login.setStyleSheet("""
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 16px;
                font-weight: bold;
                padding: 12px 24px;
            }
            QPushButton:hover {
                background-color: #106ebe;
            }
            QPushButton:pressed {
                background-color: #005a9e;
            }
            QPushButton:disabled {
                background-color: #ccc;
                color: #888;
            }
        """)
        self.btn_login.clicked.connect(self._on_login_click)
        card_layout.addWidget(self.btn_login)
        
        # Progress bar
        self.progress_login = QProgressBar()
        self.progress_login.setVisible(False)
        self.progress_login.setMinimumHeight(4)
        self.progress_login.setStyleSheet("""
            QProgressBar {
                border: none;
                border-radius: 4px;
                background-color: #e0e0e0;
                height: 4px;
            }
            QProgressBar::chunk {
                background-color: #0078d4;
                border-radius: 4px;
            }
        """)
        card_layout.addWidget(self.progress_login)
        
        bg_layout.addWidget(login_card, 0, Qt.AlignmentFlag.AlignCenter)
        bg_layout.addStretch()
        
        # ========== FOOTER ==========
        footer_frame = QFrame()
        footer_frame.setMaximumHeight(40)
        footer_frame.setStyleSheet("""
            QFrame {
                background-color: rgba(0, 0, 0, 0.3);
            }
        """)
        footer_layout = QHBoxLayout(footer_frame)
        footer_layout.setContentsMargins(30, 8, 30, 8)
        
        footer_left = QLabel("© 2024 Game Center Manager - Phiên bản 1.0")
        footer_left.setStyleSheet("""
            QLabel {
                color: rgba(255, 255, 255, 0.5);
                font-size: 11px;
            }
        """)
        footer_layout.addWidget(footer_left)
        
        footer_layout.addStretch()
        
        footer_right = QLabel("Liên hệ hỗ trợ: 0123-456-789")
        footer_right.setStyleSheet("""
            QLabel {
                color: rgba(255, 255, 255, 0.5);
                font-size: 11px;
            }
        """)
        footer_layout.addWidget(footer_right)
        
        bg_layout.addWidget(footer_frame)
        
        main_layout.addWidget(background)
        
        # Set focus to username
        self.line_username.setFocus()
    
    def _current_machine_text(self, status: str = "Đang kết nối") -> str:
        """Text hiển thị máy đang sử dụng."""
        name = self.selected_computer_name or "Chưa xác định"
        cid = self.selected_computer_id
        id_text = f"ID: {cid}" if cid is not None else "ID: ?"
        return f"💻 {name} ({id_text}) - {status}"

    def set_current_computer(self, computer_id: int = None, computer_name: str = None, status: str = "Đang kết nối"):
        """Cập nhật máy hiện tại đang được Client register với Server."""
        if computer_id is not None:
            try:
                self.selected_computer_id = int(computer_id)
            except Exception:
                pass
        if computer_name:
            self.selected_computer_name = str(computer_name)
        if self.label_selected_station:
            self.label_selected_station.setText(self._current_machine_text(status))

    def _on_station_changed(self, index: int):
        """Không dùng nữa: màn hình đăng nhập không cho chọn máy."""
        return
    
    def _on_login_click(self):
        """Xử lý đăng nhập - dùng máy hiện tại đã được cấu hình/register."""
        print("🔵 DEBUG: _on_login_click called")
        
        if self.selected_computer_id is None or not self.selected_computer_name:
            self._show_error("Chưa xác định được máy Client hiện tại. Hãy truyền --computer-id/--computer-name khi chạy client.")
            return
        
        # Validate credentials
        username = self.line_username.text().strip() if self.line_username else ""
        password = self.line_password.text().strip() if self.line_password else ""
        
        print(f"🔵 DEBUG: username='{username}', computer_id={self.selected_computer_id}, computer_name={self.selected_computer_name}")
        
        if not username:
            self._show_error("Vui lòng nhập tên đăng nhập!")
            if self.line_username:
                self.line_username.setFocus()
            return
        
        if not password:
            self._show_error("Vui lòng nhập mật khẩu!")
            if self.line_password:
                self.line_password.setFocus()
            return
        
        # Hide error, show loading
        self._hide_error()
        self._set_loading(True)
        
        print(f"🔵 DEBUG: Emitting login request signal")
        self.login_success.emit(
            username,
            self.selected_computer_name or "Unknown",
            int(self.selected_computer_id),
            password
        )
    
    def _show_error(self, message: str):
        """Hiển thị lỗi"""
        if self.label_error:
            self.label_error.setText(message)
            self.label_error.setVisible(True)
    
    def _hide_error(self):
        """Ẩn lỗi"""
        if self.label_error:
            self.label_error.setVisible(False)
    
    def _set_loading(self, loading: bool):
        """Set trạng thái loading"""
        if self.progress_login:
            self.progress_login.setVisible(loading)
        
        if self.btn_login:
            self.btn_login.setEnabled(not loading)
        
        if self.line_username:
            self.line_username.setEnabled(not loading)
        
        if self.line_password:
            self.line_password.setEnabled(not loading)
    
    def set_computers(self, computers: List[Dict[str, Any]]):
        """Nhận danh sách máy từ Server nhưng không hiển thị combo chọn máy.

        Nếu Server trả thông tin đúng máy hiện tại, cập nhật trạng thái hiển thị.
        """
        self.computers = [c for c in (computers or []) if c.get('MAMAY') is not None and c.get('TENMAY')]
        current = None
        for computer in self.computers:
            try:
                if self.selected_computer_id is not None and int(computer.get('MAMAY')) == int(self.selected_computer_id):
                    current = computer
                    break
            except Exception:
                pass
            if self.selected_computer_name and str(computer.get('TENMAY')) == str(self.selected_computer_name):
                current = computer
                break
        if current:
            self.set_current_computer(
                current.get('MAMAY'),
                current.get('TENMAY'),
                current.get('TRANGTHAI', 'Đã kết nối')
            )
    
    def set_connection_status(self, connected: bool, message: str = ""):
        """Cập nhật trạng thái kết nối - cập nhật header và tên máy"""
        self._connection_status = "connected" if connected else "disconnected"
        
        if connected:
            self.set_current_computer(status="Đã kết nối")
        else:
            self.set_current_computer(status="Mất kết nối")

        # Update header label
        if self.label_connection:
            if connected:
                self.label_connection.setText("● Đã kết nối")
                self.label_connection.setStyleSheet("""
                    QLabel {
                        color: #4caf50;
                        font-size: 12px;
                    }
                """)
            else:
                self.label_connection.setText(f"● {message}")
                self.label_connection.setStyleSheet("""
                    QLabel {
                        color: #f44336;
                        font-size: 12px;
                    }
                """)
    
    def set_connected_clients(self, count: int):
        """Cập nhật số máy client kết nối"""
        self._connected_clients = count
    
    def set_selected_computer(self, computer_id: int):
        """Tương thích code cũ: chỉ cập nhật ID máy hiện tại, không chọn UI."""
        self.set_current_computer(computer_id=computer_id)
    
    def on_login_response(self, success: bool, message: str = ""):
        """Xử lý phản hồi đăng nhập từ Server"""
        self._set_loading(False)
        
        if success:
            self._hide_error()
        else:
            self._show_error(message or "Đăng nhập thất bại. Vui lòng thử lại!")
    
    def reset(self):
        """Reset form đăng nhập"""
        if self.line_username:
            self.line_username.clear()
        if self.line_password:
            self.line_password.clear()
        self._hide_error()
        self._set_loading(False)
        self.set_current_computer(status="Đã kết nối" if self._connection_status == "connected" else "Đang kết nối")

    def set_locked(self, locked: bool = True):
        """Vô hiệu hóa / kích hoạt toàn bộ input khi bị khóa bởi server."""
        if self.line_username:
            self.line_username.setEnabled(not locked)
        if self.line_password:
            self.line_password.setEnabled(not locked)
        if self.btn_login:
            self.btn_login.setEnabled(not locked)
    
    def keyPressEvent(self, event):
        """Xử lý phím tắt"""
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
        super().keyPressEvent(event)


def create_fullscreen_login(server_host: str = None, server_port: int = None) -> FullScreenLogin:
    """Factory function để tạo FullScreenLogin"""
    return FullScreenLogin(server_host=server_host, server_port=server_port)
