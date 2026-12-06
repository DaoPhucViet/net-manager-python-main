"""
Client UI Runner - Chạy Client với Giao diện Qt Designer
"""
import sys
import os
import re
import socket
import subprocess
from datetime import datetime
from pathlib import Path

# Thêm BTL_PY root vào path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

# Đường dẫn tới UI files - từ Giaodien/Client
GIAODIEN_PATH = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'Giaodien', 'Client')
UI_PATH = GIAODIEN_PATH


def import_qt():
    """Import dung Qt binding cua project: PyQt6."""
    try:
        from PyQt6 import QtCore, QtWidgets, uic
        return "pyqt6", QtCore, QtWidgets, None, uic
    except ImportError as exc:
        raise RuntimeError("Chua cai PyQt6. Hay cai: pip install PyQt6") from exc

QT_BINDING, QtCore, QtWidgets, QUiLoader, uic = import_qt()


def qt_enum(container, nested_name: str, fallback_name: str):
    """Lấy enum value"""
    value = container
    try:
        for part in nested_name.split("."):
            value = getattr(value, part)
        return value
    except AttributeError:
        return getattr(container, fallback_name)


def load_ui(path: str, parent=None):
    """Load UI file"""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Khong tim thay file UI: {path}")

    widget = uic.loadUi(path)
    if parent is not None and hasattr(widget, "setWindowModality"):
        widget.setWindowModality(qt_enum(QtCore.Qt, "WindowModality.WindowModal", "WindowModal"))
    return widget


def repolish(widget):
    """Repolish widget để cập nhật style"""
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def set_label_state(label, text: str, state_class: str):
    """Set label state"""
    if label is None:
        return
    label.setText(text)
    label.setProperty("class", state_class)
    label.setVisible(True)
    repolish(label)


def screen_for_widget(widget):
    """Get screen for widget"""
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
    """Center window on screen"""
    # Ensure widget is polished first
    window.ensurePolished()
    
    screen = screen_for_widget(reference or window)
    if screen is None:
        return
    
    # Get current geometry, ensure we have valid dimensions
    frame = window.frameGeometry()
    
    # If geometry is invalid (0 or negative), try multiple fallback methods
    if frame.width() <= 0 or frame.height() <= 0:
        # Try widget sizeHint
        hint = window.sizeHint()
        if hint.width() > 0 and hint.height() > 0:
            frame = QtCore.QRect(QtCore.QPoint(0, 0), hint)
        else:
            # Try minimum size
            min_size = window.minimumSize()
            if min_size.width() > 0 and min_size.height() > 0:
                frame = QtCore.QRect(QtCore.QPoint(0, 0), min_size)
            else:
                # Last resort: use a reasonable default
                frame = QtCore.QRect(QtCore.QPoint(0, 0), QtCore.QSize(400, 500))
    
    frame.moveCenter(screen.availableGeometry().center())
    window.move(frame.topLeft())


class ClientUiRunner:
    """Runner cho Client UI - Kết nối với PyQt6 Code"""
    
    def __init__(self, app, computer_id: int = 0, computer_name: str = "", 
                 server_host: str = None, server_port: int = None,
                 use_fullscreen_login: bool = True, giaodien_path: str = None,
                 auto_select_computer: bool = False):
        self.app = app
        self.computer_id = computer_id
        self.auto_select_computer = bool(auto_select_computer)
        self.computer_name = (
            computer_name
            or ("" if self.auto_select_computer else (f"PC-{int(computer_id):02d}" if computer_id else (socket.gethostname() or "CLIENT-LOCAL")))
        )
        self.server_host = server_host
        self.server_port = server_port
        self.use_fullscreen_login = use_fullscreen_login
        
        # Giaodien path
        if giaodien_path:
            global UI_PATH
            UI_PATH = giaodien_path
        
        self.login_screen = None
        self.panel = None
        self.controller = None
        self.page_logic = None
        self._pending_login_username = ""
        self._pending_login_password = ""
        self._pending_login_computer_name = ""
        self._pending_login_computer_id = None
        self._active_login_dialog = None
        self._active_service_dialog = None
        self._active_chat_dialog = None
        self._client_chat_history = []
        self._service_catalog = []
        self._session_active = False
        self._session_customer_name = ""
        self._session_start_time = None
        self._session_initial_balance = 0.0
        self._session_remaining_balance = 0.0
        self._session_price_per_hour = 0.0
        self._session_elapsed_minutes = 0
        self._session_service_spent = 0.0  # Tổng tiền dịch vụ đã đặt trong phiên
        self._local_session_timer = QtCore.QTimer()
        self._local_session_timer.setInterval(1000)
        self._local_session_timer.timeout.connect(self._tick_local_session_clock)
        
        # Import controller nếu có
        self._setup_controller()
        
        # Import page logic
        self._setup_page_logic()
    
    def _setup_controller(self):
        """Thiết lập controller"""
        try:
            from client.app.controllers.legacy_tcp_controller import LegacyClientController
            self.controller = LegacyClientController(
                computer_id=self.computer_id,
                computer_name=self.computer_name,
                server_host=self.server_host,
                server_port=self.server_port,
                auto_select_computer=self.auto_select_computer,
            )
        except Exception as e:
            print(f"⚠️ LegacyClientController not available, running demo mode: {e}")
            self.controller = None
    
    def _setup_page_logic(self):
        """Thiết lập page logic"""
        try:
            from client.app.views.client_page_logic import ClientPageLogic, extend_controller
            self.page_logic = ClientPageLogic(controller=self.controller, panel=self.panel)
            # Mở rộng controller với các method bổ sung
            if self.controller:
                self.controller = extend_controller(self.controller)
        except ImportError as e:
            print(f"⚠️ ClientPageLogic not found: {e}")
            self.page_logic = None
    
    def apply_style(self):
        """Apply QSS style"""
        # Đường dẫn tới file QSS trong Giaodien/Client
        style_path = os.path.join(UI_PATH, 'client_style.qss')
        
        if os.path.exists(style_path):
            try:
                with open(style_path, 'r', encoding='utf-8') as f:
                    style_content = f.read()
                
                # Apply style to PANEL (widget) not app
                if self.panel:
                    self.panel.setStyleSheet(style_content)
                
                # Also set app-level style for dialogs
                self.app.setStyleSheet(style_content)
                
                print(f"✅ Style loaded from: {style_path}")
            except Exception as e:
                print(f"⚠️ Could not load style: {e}")
        else:
            # Fallback: thử tìm trong views folder
            views_dir = os.path.dirname(os.path.abspath(__file__))
            style_path = os.path.join(views_dir, 'client_style.qss')
            if os.path.exists(style_path):
                try:
                    with open(style_path, 'r', encoding='utf-8') as f:
                        style_content = f.read()
                    if self.panel:
                        self.panel.setStyleSheet(style_content)
                    self.app.setStyleSheet(style_content)
                    print(f"✅ Style loaded from fallback: {style_path}")
                except Exception as e:
                    print(f"⚠️ Could not load style: {e}")
            else:
                print(f"⚠️ Style file not found")
    
    def button(self, root, object_name: str):
        return root.findChild(QtWidgets.QPushButton, object_name)
    
    def label(self, root, object_name: str):
        return root.findChild(QtWidgets.QLabel, object_name)
    
    def line_edit(self, root, object_name: str):
        return root.findChild(QtWidgets.QLineEdit, object_name)
    
    def connect_button(self, root, object_name: str, slot):
        button = self.button(root, object_name)
        if button is not None:
            button.clicked.connect(slot)

    def connect_signal_once(self, signal, slot):
        try:
            signal.disconnect(slot)
        except Exception:
            pass
        signal.connect(slot)
    
    def show_message(self, title: str, message: str):
        QtWidgets.QMessageBox.information(self.panel, title, message)
    
    def run(self):
        """Chạy Client UI - Hiển thị đăng nhập full screen trước"""
        # Ket noi server se duoc thuc hien dung thoi diem theo tung mode.

        # Nếu dùng full screen login
        if self.use_fullscreen_login:
            return self._run_with_fullscreen_login()
        else:
            return self._run_normal()
    
    def _run_with_fullscreen_login(self):
        """Chạy với màn hình đăng nhập full screen"""
        # Import fullscreen login
        from client.app.views.fullscreen_login import FullScreenLogin
        
        # Tạo login screen - FullScreenLogin đã tự tạo UI
        self.login_screen = FullScreenLogin(
            server_host=self.server_host,
            server_port=self.server_port,
            computer_id=self.computer_id,
            computer_name=self.computer_name,
        )
        
        # Kết nối signals
        self.login_screen.login_success.connect(self._on_fullscreen_login_success)
        self.login_screen.cancelled.connect(self._on_login_cancelled)
        
        # Hiển thị full screen TRƯỚC để UI được khởi tạo
        self.login_screen.showFullScreen()
        self.login_screen.activateWindow()
        self.login_screen.setFocus()
        
        # Kết nối socket/register bằng chính máy hiện tại. Không tải combo danh sách máy.
        self._connect_current_computer()
        
        # Xử lý event loop
        exec_app = getattr(self.app, "exec", None) or self.app.exec_
        return exec_app()
    
    def _connect_current_computer(self):
        """Kết nối socket bằng máy hiện tại đã cấu hình.

        Màn hình login không còn chọn danh sách máy. Máy Client phải được xác định
        bằng CLI/env/config khi chạy app, ví dụ:
        python run_client.py --computer-id 2 --computer-name MAY-02
        """
        if not self.login_screen:
            return

        display_name = self.computer_name or "Đang chọn máy trống"
        self.login_screen.set_current_computer(self.computer_id, display_name, "Đang kết nối")

        if not self.controller:
            self.login_screen.set_connection_status(False, "Không có controller/socket client")
            return

        if not self.auto_select_computer:
            self.controller.set_computer_info(self.computer_id, self.computer_name)
        self.controller.socket_client.message_received.connect(self._on_computer_list_received)
        connected = self.controller.connect()
        if connected:
            # Server có thể resolve lại tên/ID máy trong gói registered.
            self.computer_id = self.controller.socket_client.computer_id
            self.computer_name = self.controller.socket_client.computer_name
            self.auto_select_computer = False
            self.login_screen.set_current_computer(self.computer_id, self.computer_name, "Đã kết nối")
            self.login_screen.set_connection_status(True, f"{self.server_host}:{self.server_port}")
        else:
            self.login_screen.set_connection_status(False, f"Mất kết nối {self.server_host}:{self.server_port}")
    
    def _load_computer_list(self):
        """Không dùng nữa: login client không hiển thị danh sách chọn máy."""
        self._connect_current_computer()
    
    def _load_demo_computer_list(self):
        """Không dùng nữa: bỏ danh sách máy demo để tránh chọn nhầm MAY-01."""
        return
    
    def _to_float(self, value, default: float = 0.0) -> float:
        try:
            if value is None or str(value).strip() == "":
                return default
            return float(str(value).replace(",", "").strip())
        except (TypeError, ValueError):
            return default

    def _parse_session_time(self, value):
        if isinstance(value, datetime):
            if value.tzinfo is not None:
                return value.astimezone().replace(tzinfo=None)
            return value
        text = str(value or "").strip()
        if not text:
            return datetime.now()
        text = text.replace("T", " ")
        if "." in text:
            text = text.split(".", 1)[0]
        try:
            parsed = datetime.fromisoformat(text)
            if parsed.tzinfo is not None:
                parsed = parsed.astimezone().replace(tzinfo=None)
            return parsed
        except ValueError:
            pass
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue
        return datetime.now()

    def _format_money(self, amount) -> str:
        return f"{max(0.0, self._to_float(amount)):,.0f} VNĐ"

    def _set_authenticated_ui(self, active: bool):
        if not self.panel:
            return
        login_btn = self.button(self.panel, "btnClientLogin")
        if login_btn:
            login_btn.setVisible(not active)
            login_btn.setEnabled(not active)
        logout_btn = self.button(self.panel, "btnClientLogout")
        if logout_btn:
            logout_btn.setVisible(True)
            logout_btn.setEnabled(active)
        for btn_name in (
            "btnOpenServiceDialog",
            "btnOpenUtilitiesDialog",
            "btnOpenChatDialog",
            "btnOpenCustomerInfoDialog",
            "btnLockWorkstation",
        ):
            btn = self.button(self.panel, btn_name)
            if btn:
                btn.setEnabled(active)

    def _update_machine_labels(self):
        if not self.panel:
            return
        machine_name = self.computer_name
        if self.controller:
            machine_name = self.controller.computer_name or machine_name
        self.computer_name = machine_name
        label = self.label(self.panel, "labelMachineName")
        if label:
            label.setText(machine_name)
        self.panel.setWindowTitle(f"Client - {machine_name}")

    def _remaining_minutes(self, remaining_balance: float) -> int:
        if self._session_price_per_hour <= 0:
            return 0
        per_minute = self._session_price_per_hour / 60.0
        return int(max(0.0, remaining_balance) / per_minute) if per_minute > 0 else 0

    def _estimated_session_values(self):
        if not self._session_active:
            return 0, 0.0, 0.0, 0
        start = self._session_start_time or datetime.now()
        elapsed_seconds = max(0, int((datetime.now() - start).total_seconds()))
        elapsed_minutes = elapsed_seconds // 60
        base_balance = self._session_initial_balance or self._session_remaining_balance
        used_cost = (elapsed_seconds / 3600.0) * self._session_price_per_hour
        if base_balance > 0:
            used_cost = min(used_cost, base_balance)
        remaining_balance = max(0.0, base_balance - used_cost)
        remaining_minutes = self._remaining_minutes(remaining_balance)
        return elapsed_minutes, used_cost, remaining_balance, remaining_minutes

    def _refresh_session_ui(self, *, elapsed_minutes: int, used_cost: float,
                            remaining_balance: float, remaining_minutes: int):
        if not self.panel:
            return
        h, m = int(elapsed_minutes) // 60, int(elapsed_minutes) % 60
        elapsed_str = f"{h:02d}:{m:02d}"
        used_str = self._format_money(used_cost)
        remaining_str = self._format_money(remaining_balance)

        total = self.label(self.panel, "labelTotalPaymentValue")
        if total:
            total.setText(used_str)
        used = self.label(self.panel, "labelUsedValue")
        if used:
            used.setText(f"{elapsed_str} - {used_str}")
        remaining = self.label(self.panel, "labelRemainingBalanceValue")
        if remaining:
            remaining.setText(remaining_str)
            if remaining_minutes <= 5:
                remaining.setStyleSheet("color: #DC2626; font-weight: bold;")
            elif remaining_minutes <= 15:
                remaining.setStyleSheet("color: #D97706; font-weight: bold;")
            else:
                remaining.setStyleSheet("color: #166534; font-weight: bold;")

        prog = self.panel.findChild(QtWidgets.QProgressBar, "progressSessionBalance")
        if prog:
            base = self._session_initial_balance or (remaining_balance + used_cost)
            pct = int((remaining_balance / base) * 100) if base > 0 else 0
            prog.setValue(max(0, min(100, pct)))
            if pct <= 10:
                prog.setStyleSheet("QProgressBar::chunk { background: #DC2626; }")
            elif pct <= 25:
                prog.setStyleSheet("QProgressBar::chunk { background: #D97706; }")
            else:
                prog.setStyleSheet("QProgressBar::chunk { background: #16A34A; }")

        status = self.label(self.panel, "labelClientSessionStatus")
        if status:
            status.setText(f"Còn khoảng {remaining_minutes} phút - {remaining_str}")
            status.setStyleSheet("")
        notice = self.label(self.panel, "labelClientNotice")
        if notice:
            set_label_state(notice, "Phiên chơi đang hoạt động. Thời gian và số dư sẽ tự cập nhật.", "success")
        self._set_authenticated_ui(True)

    def _start_session_clock(self):
        if not self._local_session_timer.isActive():
            self._local_session_timer.start()

    def _stop_session_clock(self):
        if self._local_session_timer.isActive():
            self._local_session_timer.stop()

    def _tick_local_session_clock(self):
        elapsed, used_cost, remaining_balance, remaining_minutes = self._estimated_session_values()
        self._session_elapsed_minutes = elapsed
        self._session_remaining_balance = remaining_balance
        self._refresh_session_ui(
            elapsed_minutes=elapsed,
            used_cost=used_cost,
            remaining_balance=remaining_balance,
            remaining_minutes=remaining_minutes,
        )

    def _apply_login_session_data(self, data: dict, username: str = ""):
        self._session_active = bool(data.get("session_id"))
        self._session_customer_name = username or data.get("customer_name") or data.get("hoten") or "Khách"
        self._session_start_time = self._parse_session_time(data.get("start_time"))
        self._session_price_per_hour = self._to_float(data.get("price_per_hour") or data.get("dongiagio"))
        current_balance = self._to_float(data.get("balance", data.get("sodu", 0)))
        charged_cost = self._to_float(data.get("charged_cost", data.get("used_cost", 0)))
        self._session_initial_balance = max(0.0, current_balance + charged_cost)
        self._session_remaining_balance = current_balance
        if data.get("computer_name"):
            self.computer_name = str(data.get("computer_name"))
        if data.get("computer_id"):
            self.computer_id = data.get("computer_id")
        self._update_machine_labels()
        if self._session_active:
            self._start_session_clock()
            self._tick_local_session_clock()
        else:
            self._set_authenticated_ui(False)

    def _on_computer_list_received(self, message: dict):
        """Xử lý phản hồi danh sách máy và đăng nhập từ Server."""
        if message.get('type') == 'computer_list':
            computers = message.get('computers', [])
            if self.login_screen and computers:
                # Không hiển thị combo, chỉ dùng để cập nhật trạng thái của máy hiện tại nếu có.
                self.login_screen.set_computers(computers)
        elif message.get('type') == 'login_response':
            success = message.get('status') == 'success'
            msg = message.get('message', '')
            
            if self.login_screen:
                self.login_screen.on_login_response(success, msg)

            if success:
                login_data = message.get('data', {}) or {}
                username = self._pending_login_username or login_data.get('customer_name', '')
                self._transition_to_main_panel(username)
                self._apply_login_session_data(login_data, username)
                # Cập nhật ngay số dư từ login_response (không cần đợi 30s push)
            else:
                print(f"❌ Login failed from Server: {msg}")

        elif message.get('type') == 'playtime_update':
            self._apply_playtime_update(message)

        elif message.get('type') == 'low_time_warning':
            self._apply_low_time_warning(message)

    def _apply_playtime_update(self, data: dict):
        """Cập nhật nhãn thời gian và số dư khi nhận playtime_update từ server."""
        if not self.panel:
            return
        elapsed = int(data.get('elapsed_minutes') or self._session_elapsed_minutes or 0)
        balance = self._to_float(data.get('remaining_balance', data.get('balance', self._session_remaining_balance)))
        remaining = int(data.get('remaining_minutes') or self._remaining_minutes(balance))
        used_cost = self._to_float(data.get('used_cost', data.get('total_cost', 0)))
        if used_cost <= 0 and self._session_initial_balance > 0:
            used_cost = max(0.0, self._session_initial_balance - balance)
        elif used_cost <= 0 and self._session_price_per_hour > 0:
            used_cost = (elapsed / 60.0) * self._session_price_per_hour
        if self._session_initial_balance > 0:
            used_cost = min(used_cost, self._session_initial_balance)

        self._session_active = True
        self._session_elapsed_minutes = elapsed
        self._session_remaining_balance = balance
        if balance > 0 or used_cost > 0:
            self._session_initial_balance = max(0.0, balance + used_cost)
        self._refresh_session_ui(
            elapsed_minutes=elapsed,
            used_cost=used_cost,
            remaining_balance=balance,
            remaining_minutes=remaining,
        )
        print(f"[PLAYTIME] elapsed={elapsed}m, used={used_cost:,.0f}, balance={balance:,.0f}, remaining={remaining}m")
        return
        elapsed = int(data.get('elapsed_minutes') or 0)
        balance = float(data.get('remaining_balance') or 0)
        remaining = int(data.get('remaining_minutes') or 0)

        h, m = elapsed // 60, elapsed % 60
        elapsed_str = f"{h:02d}:{m:02d}"
        balance_str = f"{balance:,.0f} VNĐ"

        # Thời gian đã chơi → labelUsedValue
        lbl_used = self.label(self.panel, 'labelUsedValue')
        if lbl_used:
            lbl_used.setText(f"{elapsed_str} - {balance_str}")

        # Số dư còn lại → labelRemainingBalanceValue
        lbl_remaining = self.label(self.panel, 'labelRemainingBalanceValue')
        if lbl_remaining:
            remaining_balance_str = f"{balance:,.0f} VNĐ"
            lbl_remaining.setText(remaining_balance_str)
            if remaining <= 5:
                lbl_remaining.setStyleSheet("color: #DC2626; font-weight: bold;")
            elif remaining <= 15:
                lbl_remaining.setStyleSheet("color: #D97706; font-weight: bold;")
            else:
                lbl_remaining.setStyleSheet("color: #166534; font-weight: bold;")

        # Progress bar: tính % theo giá/giờ và số dư ban đầu (nếu biết)
        prog = self.panel.findChild(QtWidgets.QProgressBar, 'progressSessionBalance')
        if prog:
            # Tính % còn lại: remaining_minutes / (remaining_minutes + elapsed_minutes)
            total_min = elapsed + remaining
            pct = int(remaining / total_min * 100) if total_min > 0 else 0
            prog.setValue(pct)
            if pct <= 10:
                prog.setStyleSheet("QProgressBar::chunk { background: #DC2626; }")
            elif pct <= 25:
                prog.setStyleSheet("QProgressBar::chunk { background: #D97706; }")
            else:
                prog.setStyleSheet("QProgressBar::chunk { background: #16A34A; }")

        # Session status notice text
        lbl_status = self.label(self.panel, 'labelClientSessionStatus')
        if lbl_status and remaining > 0:
            lbl_status.setText(f"Còn khoảng {remaining} phút - {balance_str}")

        print(f"[PLAYTIME] elapsed={elapsed}m, balance={balance:,.0f}, remaining={remaining}m")


    def _apply_low_time_warning(self, data: dict):
        """Hiển thị cảnh báo sắp hết tiền/giờ."""
        remaining = int(data.get('remaining_minutes') or 0)
        balance = float(data.get('remaining_balance') or 0)
        if remaining <= 0:
            return

        # Chỉ hiện popup nếu đang ở panel chính (không phải login screen)
        parent = self.panel if self.panel and self.panel.isVisible() else None

        if remaining <= 5:
            title = "⚠️ SẮP HẾT TIỀN!"
            msg = (
                f"Tài khoản của bạn còn {balance:,.0f} VNĐ.\n"
                f"Phiên chơi sẽ kết thúc sau khoảng {remaining} phút!\n\n"
                "Vui lòng liên hệ nhân viên để nạp tiền."
            )
        else:
            title = "🔔 Nhắc nhở: Sắp hết giờ"
            msg = (
                f"Tài khoản còn {balance:,.0f} VNĐ (~{remaining} phút).\n"
                "Hãy nạp thêm tiền để tiếp tục chơi nhé!"
            )

        try:
            from PyQt6.QtWidgets import QMessageBox
            box = QMessageBox(parent)
            box.setWindowTitle(title)
            box.setText(msg)
            box.setIcon(QMessageBox.Icon.Warning if remaining <= 5 else QMessageBox.Icon.Information)
            box.setStandardButtons(QMessageBox.StandardButton.Ok)
            box.exec()
        except Exception:
            try:
                from PyQt5.QtWidgets import QMessageBox
                QMessageBox.warning(parent, title, msg)
            except Exception:
                print(f"[LOW TIME WARNING] {title}: {msg}")


    def _on_fullscreen_computer_selected(self, computer_id: int, computer_name: str):
        """Deprecated: login UI không còn cho chọn máy."""
        return

    def _on_fullscreen_login_success(self, username: str, computer_name: str, 
                                      computer_id: int, password: str):
        """Gửi yêu cầu đăng nhập từ màn hình fullscreen.

        Signal của FullScreenLogin chỉ có nghĩa là form hợp lệ, KHÔNG phải đã
        đăng nhập thành công trên Server. Vì vậy phải chờ `login_response` rồi
        mới chuyển sang panel chính.
        """
        print(f"🔐 Sending login request: {username} on {computer_name} (ID: {computer_id})")
        
        self.computer_id = computer_id
        self.computer_name = computer_name
        self._pending_login_username = username
        self._pending_login_password = password
        self._pending_login_computer_name = computer_name
        self._pending_login_computer_id = computer_id

        if not self.controller:
            if self.login_screen:
                self.login_screen.on_login_response(False, "Không có controller/socket client")
            return

        current_id = self.controller.socket_client.computer_id
        current_name = self.controller.socket_client.computer_name
        if (current_id, current_name) != (computer_id, computer_name):
            if not self.controller.reconnect_with_computer(computer_id, computer_name):
                if self.login_screen:
                    self.login_screen.on_login_response(False, "Không kết nối được Server sau khi chọn máy")
                return
        elif not self.controller.socket_client.connected_flag:
            self.controller.set_computer_info(computer_id, computer_name)
            if not self.controller.connect():
                if self.login_screen:
                    self.login_screen.on_login_response(False, "Không kết nối được Server")
                return

        sent = self.controller.login(username, password)
        if sent is False and self.login_screen:
            self.login_screen.on_login_response(False, "Không gửi được yêu cầu đăng nhập tới Server")
    
    def _transition_to_main_panel(self, username: str = ""):
        """Chuyển từ màn hình đăng nhập sang panel chính"""
        # Ẩn login screen
        if self.login_screen:
            self.login_screen.hide()

        if self.panel is not None:
            self.panel.setWindowTitle(f"Client - {self.computer_name}")
            self._update_machine_labels()
            if username:
                status = self.label(self.panel, "labelClientSessionStatus")
                if status:
                    status.setText(f"ÄĂ£ Ä‘Äƒng nháº­p: {username}")
                    status.setStyleSheet("")
            center_window(self.panel)
            self.panel.show()
            self.panel.ensurePolished()
            self.panel.updateGeometry()
            self.panel.repaint()
            self.panel.raise_()
            self.panel.activateWindow()
            self.panel.setFocus()
            self.app.processEvents()
            return
        
        # Tải và hiển thị panel chính
        panel_path = os.path.join(UI_PATH, 'client_panel.ui')
        print(f"[DEBUG] Loading panel from: {panel_path}")
        print(f"[DEBUG] File exists: {os.path.exists(panel_path)}")
        self.panel = load_ui(panel_path)
        self.panel.setWindowTitle(f"Client - {self.computer_name}")
        print(f"✅ Panel loaded from Giaodien/Client")
        
        # Cập nhật thông tin đăng nhập trên panel
        if username:
            status = self.label(self.panel, "labelClientSessionStatus")
            if status:
                status.setText(f"Đã đăng nhập: {username}")
        
        # Cập nhật page logic với panel mới
        if self.page_logic:
            self.page_logic.panel = self.panel
        
        # Configure panel
        self.configure_panel()
        
        # Apply style
        self.apply_style()
        
        # Đảm bảo panel có kích thước tối thiểu
        self.panel.setMinimumSize(380, 500)
        
        # Center window trước khi hiển thị
        center_window(self.panel)
        
        # Hiển thị panel bình thường (không phải full screen)
        self.panel.show()
        
        # Force layout recalculation
        self.panel.ensurePolished()
        self.panel.updateGeometry()
        self.panel.repaint()
        
        # Activate and focus
        self.panel.raise_()
        self.panel.activateWindow()
        self.panel.setFocus()
        
        # Process events
        self.app.processEvents()
        
        # Kết nối controller với UI
        self._connect_controller()
        
        # Kết nối controller signals với page logic
        self._connect_controller_signals()
        
        # Xử lý khi panel đóng -> đóng luôn app
        if hasattr(self.panel, 'destroyed'):
            self.panel.destroyed.connect(lambda: self.app.quit())
    
    def _connect_controller_signals(self):
        """Kết nối controller signals với page logic"""
        if not self.controller:
            return
        
        # Login success
        if hasattr(self.controller, 'login_success'):
            self.connect_signal_once(self.controller.login_success, self._on_controller_login_success)
            if self.page_logic:
                self.connect_signal_once(self.controller.login_success, self.page_logic.on_login_success)
        
        # Login failed
        if hasattr(self.controller, 'login_failed'):
            self.connect_signal_once(self.controller.login_failed, self._on_controller_login_failed)
            if self.page_logic:
                self.connect_signal_once(self.controller.login_failed, self.page_logic.on_login_failed)
        
        # Logout success
        if hasattr(self.controller, 'logout_success'):
            self.connect_signal_once(self.controller.logout_success, self._on_controller_logout_success)
            if self.page_logic:
                self.connect_signal_once(self.controller.logout_success, self.page_logic.on_logout_success)
        if hasattr(self.controller, 'logout_failed'):
            self.connect_signal_once(self.controller.logout_failed, self._on_controller_logout_failed)
        
        # Order success/failed
        if hasattr(self.controller, 'order_success'):
            self.connect_signal_once(self.controller.order_success, self._on_controller_order_success)
        if hasattr(self.controller, 'order_failed'):
            self.connect_signal_once(self.controller.order_failed, self._on_controller_order_failed)
        if hasattr(self.controller, 'menu_updated'):
            self.connect_signal_once(self.controller.menu_updated, self._on_menu_updated)
        if hasattr(self.controller, 'playtime_update'):
            self.connect_signal_once(self.controller.playtime_update, self._apply_playtime_update)
        if hasattr(self.controller, 'balance_update'):
            self.connect_signal_once(self.controller.balance_update, self._on_balance_update)

    def _on_balance_update(self, data: dict):
        elapsed, used_cost, _, remaining_minutes = self._estimated_session_values()
        raw_balance = self._to_float(data.get("remaining_balance", data.get("balance", self._session_remaining_balance)))
        balance = raw_balance
        self._session_remaining_balance = balance
        self._session_initial_balance = max(0.0, balance + used_cost)
        self._refresh_session_ui(
            elapsed_minutes=elapsed,
            used_cost=used_cost,
            remaining_balance=balance,
            remaining_minutes=int(data.get("remaining_minutes") or remaining_minutes),
        )

    def _on_controller_login_success(self, data: dict):
        customer = data.get("customer_name") or data.get("hoten") or self._pending_login_username or "Khách"
        self._apply_login_session_data(data, customer)
        status = self.label(self.panel, "labelClientSessionStatus") if self.panel else None
        if status:
            status.setText(f"Đã đăng nhập: {customer}")
            status.setStyleSheet("")

        notice = self.label(self.panel, "labelClientNotice") if self.panel else None
        if notice:
            set_label_state(notice, "Đăng nhập thành công!", "success")

        if self._active_login_dialog is not None:
            self._active_login_dialog.accept()

    def _on_controller_login_failed(self, message: str):
        if self._active_login_dialog is not None:
            set_label_state(self.label(self._active_login_dialog, "labelLoginError"), message, "error")
        else:
            self.show_message("Đăng nhập thất bại", message)

    def _on_controller_logout_success(self):
        self._session_active = False
        self._stop_session_clock()
        self._set_authenticated_ui(False)
        self._session_initial_balance = 0.0
        self._session_remaining_balance = 0.0
        self._session_elapsed_minutes = 0
        self._session_service_spent = 0.0
        for label_name, text in (
            ("labelTotalPaymentValue", "0 VNĐ"),
            ("labelUsedValue", "00:00 - 0 VNĐ"),
            ("labelRemainingBalanceValue", "0 VNĐ"),
            ("labelServiceFeeValue", "0 VNĐ"),
        ):
            label = self.label(self.panel, label_name) if self.panel else None
            if label:
                label.setText(text)
        prog = self.panel.findChild(QtWidgets.QProgressBar, "progressSessionBalance") if self.panel else None
        if prog:
            prog.setValue(0)
        status = self.label(self.panel, "labelClientSessionStatus") if self.panel else None
        if status:
            status.setText("Chưa đăng nhập")
            status.setStyleSheet("")

        notice = self.label(self.panel, "labelClientNotice") if self.panel else None
        if notice:
            set_label_state(notice, "Đăng xuất thành công.", "success")

        if self.use_fullscreen_login and self.login_screen:
            if self.panel:
                self.panel.hide()
            self.login_screen.reset()
            self.login_screen.showFullScreen()
            self.login_screen.activateWindow()

    def _on_controller_logout_failed(self, message: str):
        notice = self.label(self.panel, "labelClientNotice") if self.panel else None
        if notice:
            set_label_state(notice, message, "error")
        else:
            self.show_message("Đăng xuất thất bại", message)

    def _on_controller_order_success(self, data: dict):
        order_total = float(data.get("total", 0) or 0)
        if order_total > 0:
            self._session_service_spent += order_total

        dialog = self._active_service_dialog
        if dialog is not None:
            set_label_state(
                self.label(dialog, "labelServiceOrderNotice"),
                f"Đặt hàng thành công: {order_total:,.0f} VNĐ",
                "success",
            )
            table = dialog.findChild(QtWidgets.QTableWidget, "tableRequestedServices")
            if table:
                table.setRowCount(0)
            self._update_requested_total(dialog)

        # Cập nhật label Phí dịch vụ trên panel
        service_label = self.label(self.panel, "labelServiceFeeValue")
        if service_label:
            service_label.setText(self._format_money(self._session_service_spent))

        self.show_message("Thành công", "Đã gửi đơn dịch vụ tới Server.")

    def _on_controller_order_failed(self, message: str):
        dialog = self._active_service_dialog
        if dialog is not None:
            set_label_state(self.label(dialog, "labelServiceOrderError"), message, "error")
        else:
            self.show_message("Đặt dịch vụ thất bại", message)
    
    def _on_login_cancelled(self):
        """Xử lý khi hủy đăng nhập"""
        print("ℹ️ Login cancelled by user")
        # Đóng ứng dụng
        self.app.quit()
    
    def _run_normal(self):
        """Chạy chế độ bình thường (không có fullscreen login)"""
        # Load panel UI
        panel_path = os.path.join(UI_PATH, 'client_panel.ui')
        self.panel = load_ui(panel_path)
        self.panel.setWindowTitle(f"Client - {self.computer_name}")
        
        # Configure panel
        self.configure_panel()
        
        # Apply style AFTER widget is fully constructed
        self.apply_style()
        
        # IMPORTANT: Center window BEFORE showing
        # This ensures the window position is set correctly
        center_window(self.panel)
        
        # Show window first
        self.panel.show()
        
        # Force layout recalculation AFTER showing
        self.panel.ensurePolished()
        self.panel.updateGeometry()
        self.panel.repaint()
        
        # Additional activation to ensure proper focus
        self.panel.raise_()
        self.panel.activateWindow()
        self.panel.setFocus()
        
        # Process events to ensure everything renders
        self.app.processEvents()
        
        # Ket noi voi controller neu co
        if self.controller:
            if not self.controller.socket_client.connected_flag:
                self.controller.connect()
            self._connect_controller()
            self._connect_controller_signals()
        
        exec_app = getattr(self.app, "exec", None) or self.app.exec_
        return exec_app()
    
    def _connect_controller(self):
        """Kết nối controller với UI"""
        if not self.controller:
            return

        # Kết nối các lệnh từ Server
        self._connect_server_commands()
    
    def _connect_server_commands(self):
        """Kết nối các lệnh từ Server tới UI Client"""
        if not self.controller:
            return
        
        # Lock screen (Server yêu cầu khóa)
        if hasattr(self.controller, 'lock_screen_requested'):
            self.controller.lock_screen_requested.connect(self._on_server_lock)
        
        # Unlock screen (Server yêu cầu mở khóa)
        if hasattr(self.controller, 'unlock_screen_requested'):
            self.controller.unlock_screen_requested.connect(self._on_server_unlock)
        
        # Shutdown (Server yêu cầu tắt máy)
        if hasattr(self.controller, 'shutdown_requested'):
            self.controller.shutdown_requested.connect(self._on_server_shutdown)
        
        # Force logout (Server yêu cầu đăng xuất)
        if hasattr(self.controller, 'force_logout_requested'):
            self.controller.force_logout_requested.connect(self._on_server_force_logout)

        if hasattr(self.controller, 'chat_message_received'):
            self.connect_signal_once(self.controller.chat_message_received, self._append_chat_message)
    
    def _on_server_lock(self, reason: str = "", message: str = ""):
        """Xử lý lệnh khóa từ Server — hiển thị fullscreen login và dừng timer."""
        print(f"[CLIENT] Server lock: reason={reason}, message={message}")

        # 1. Dừng đồng hồ phiên
        self._stop_session_clock()

        # 2. Ẩn panel chính
        if self.panel:
            self.panel.hide()

        # 3. Hiện màn hình fullscreen login và vô hiệu hóa input
        if self.login_screen:
            self.login_screen.set_locked(True)
            self.login_screen.showFullScreen()
            self.login_screen.raise_()
            self.login_screen.activateWindow()

        # 4. Thông báo
        notice_text = message or f"Máy đã bị khóa. Lý do: {reason or 'Bởi quản lý'}"
        self.show_message("Máy bị khóa", notice_text)
    
    def _on_server_unlock(self):
        """Xử lý lệnh mở khóa từ Server — ẩn login, hiện panel và tiếp tục timer."""
        print("[CLIENT] Server unlock")

        # 1. Ẩn login screen
        if self.login_screen:
            self.login_screen.hide()
            self.login_screen.set_locked(False)  # mở khóa input

        # 2. Hiện panel chính
        if self.panel:
            self.panel.show()
            self.panel.raise_()
            self.panel.activateWindow()
            self._update_machine_labels()

            # Cập nhật trạng thái
            status = self.label(self.panel, "labelClientSessionStatus")
            if status:
                customer = self._session_customer_name or "Khách"
                status.setText(f"Đã đăng nhập: {customer}")
                status.setStyleSheet("")

            notice = self.label(self.panel, "labelClientNotice")
            if notice:
                set_label_state(notice, "Máy đã được mở khóa. Bạn có thể tiếp tục sử dụng.", "success")

        # 3. Tiếp tục đồng hồ phiên
        if self._session_active:
            self._start_session_clock()

        self.show_message("Mở khóa", "Máy đã được mở khóa. Bạn có thể tiếp tục sử dụng.")
    
    def _on_server_shutdown(self, timeout: int = 5, reason: str = ""):
        """Xử lý lệnh tắt máy từ Server"""
        print(f"[CLIENT] Server shutdown: timeout={timeout}, reason={reason}")
        self._schedule_system_shutdown(timeout, reason)
        self.show_message("Tắt máy", f"Máy sẽ tắt sau {timeout} giây.\nLý do: {reason}")
    
    def _schedule_system_shutdown(self, timeout: int = 5, reason: str = ""):
        """Schedule a Windows shutdown after receiving a server command."""
        try:
            timeout = max(0, int(timeout))
        except (TypeError, ValueError):
            timeout = 5
        if os.name != "nt":
            print(f"[CLIENT] Skip OS shutdown on non-Windows platform: {timeout}s")
            return
        command = ["shutdown", "/s", "/t", str(timeout)]
        if reason:
            command.extend(["/c", str(reason)[:512]])
        try:
            subprocess.Popen(command, close_fds=True)
        except Exception as exc:
            print(f"[CLIENT] Cannot schedule shutdown: {exc}")

    def _on_server_force_logout(self, reason: str = ""):
        """Xử lý lệnh đăng xuất cưỡng ép từ Server"""
        print(f"[CLIENT] Server force logout: reason={reason}")
        self._on_controller_logout_success()
        msg = reason if reason else "Ban da bi dang xuat khoi may."
        notice = self.label(self.panel, "labelClientNotice") if self.panel else None
        if notice:
            set_label_state(notice, msg, "warning")
        else:
            self.show_message("Dang xuat", msg)
        return
        
        # Reset UI
        status = self.label(self.panel, "labelClientSessionStatus")
        if status:
            status.setText(f"ĐÃ BỊ ĐĂNG XUẤT")
            status.setStyleSheet("color: #BE123C; font-weight: bold;")
        
        # Disable các nút
        self._set_panel_enabled(False)
        
        # Hiển thị thông báo
        msg = reason if reason else "Bạn đã bị đăng xuất khỏi máy."
        self.show_message("Đăng xuất", msg)
    
    def _set_panel_enabled(self, enabled: bool):
        """Bật/tắt các nút trên panel"""
        if not self.panel:
            return
        
        buttons_to_disable = [
            'btnClientLogin', 'btnClientLogout', 'btnOpenServiceDialog',
            'btnOpenUtilitiesDialog', 'btnOpenChatDialog', 
            'btnOpenCustomerInfoDialog', 'btnLockWorkstation'
        ]
        
        for btn_name in buttons_to_disable:
            btn = self.button(self.panel, btn_name)
            if btn:
                btn.setEnabled(enabled)
    
    def _on_login_click(self):
        """Xử lý đăng nhập"""
        self.open_dialog("client_login_dialog.ui", self.setup_login_dialog)
    
    def _on_logout_click(self):
        """Xử lý đăng xuất"""
        if self.controller:
            sent = self.controller.logout()
            notice = self.label(self.panel, "labelClientNotice")
            if notice:
                set_label_state(
                    notice,
                    "Đang đăng xuất..." if sent else "Không gửi được yêu cầu đăng xuất.",
                    "success" if sent else "error",
                )
    
    def _on_service_click(self):
        """Xử lý gọi đồ"""
        self.open_dialog("client_service_order_dialog.ui", self.setup_service_dialog)
    
    def _on_lock_click(self):
        """Xử lý khóa máy"""
        if self.controller and hasattr(self.controller, 'lock_computer_request'):
            self.controller.lock_computer_request()
        else:
            self.show_message("Khóa máy", "Tính năng khóa máy (Demo)")
    
    def _on_utilities_click(self):
        """Xử lý tiện ích"""
        self.open_dialog("client_utilities_dialog.ui")
    
    def _on_customer_info_click(self):
        """Xử lý thông tin khách hàng"""
        self.open_dialog("client_customer_info_dialog.ui", self.setup_customer_info_dialog)
    
    def configure_panel(self):
        """Thiết lập panel"""
        # Reset window flags theo đúng API PyQt6.
        # Lưu ý: QtCore.Qt.WindowFlags() không tồn tại trong PyQt6/Python 3.14
        # và gây crash ngay sau khi đăng nhập thành công.
        try:
            normal_flags = QtCore.Qt.WindowType.Window
        except AttributeError:  # dự phòng nếu chạy binding Qt cũ
            normal_flags = QtCore.Qt.Window
        self.panel.setWindowFlags(normal_flags)
        
        # Đảm bảo panel body hiển thị
        panel_body = self.panel.findChild(QtWidgets.QFrame, "clientPanel")
        if panel_body:
            panel_body.setVisible(True)
        
        # Đặt kích thước tối thiểu
        self.panel.setMinimumSize(380, 500)
        
        # Đặt kích thước mặc định
        self.panel.resize(400, 550)
        
        # Kết nối các nút
        self.connect_button(self.panel, "btnClientLogin", self._on_login_click)
        self.connect_button(self.panel, "btnOpenServiceDialog", self._on_service_click)
        self.connect_button(self.panel, "btnOpenUtilitiesDialog", self._on_utilities_click)
        self.connect_button(self.panel, "btnOpenChatDialog", self._on_chat_click)
        self.connect_button(self.panel, "btnOpenCustomerInfoDialog", self._on_customer_info_click)
        self.connect_button(self.panel, "btnClientLogout", self._on_logout_click)
        self.connect_button(self.panel, "btnLockWorkstation", self._on_lock_click)
        self.connect_button(self.panel, "btnClientHelp", self._on_help_click)
        self.connect_button(self.panel, "btnCloseClientPanel", self.panel.close)
        self.connect_button(self.panel, "btnToggleClientPanel", self._toggle_panel_body)
        self._update_machine_labels()
        self._set_authenticated_ui(self._session_active)
    
    def setup_customer_info_dialog(self, dialog):
        """Thiết lập customer info dialog"""
        # Điền thông tin hiện tại
        if self.controller:
            fullname_le = self.line_edit(dialog, "lineEditCustomerFullName")
            if fullname_le:
                fullname_le.setText(getattr(self.controller, "customer_name", ""))
            
            phone_le = self.line_edit(dialog, "lineEditCustomerPhone")
            if phone_le:
                phone_le.setText(getattr(self.controller, "phone", ""))
                
            username_le = self.line_edit(dialog, "lineEditCustomerUsername")
            if username_le:
                username_le.setText(getattr(self.controller, "username", ""))
                
            balance_le = self.line_edit(dialog, "lineEditCustomerBalance")
            if balance_le:
                balance = getattr(self.controller, "balance", 0)
                try:
                    balance = int(float(balance))
                except Exception:
                    balance = 0
                balance_le.setText(f"{balance:,} VNĐ")
                
            type_le = self.line_edit(dialog, "lineEditCustomerType")
            if type_le:
                type_le.setText(getattr(self.controller, "customer_type", ""))
                
            status_badge = dialog.findChild(QtWidgets.QLabel, "labelCustomerStatusBadge")
            if status_badge:
                status_badge.setText(getattr(self.controller, "status", ""))

        self.connect_button(dialog, "btnOpenChangePassword", lambda: self.open_dialog(
            "client_change_password_dialog.ui", self.setup_change_password_dialog, parent=dialog))
        self.connect_button(dialog, "btnOpenDepositDialog", lambda: self.open_dialog(
            "client_deposit_dialog.ui", self.setup_deposit_dialog, parent=dialog))
        self.connect_button(dialog, "btnOpenUpdateCustomerInfo", lambda: self.open_dialog(
            "client_update_customer_dialog.ui", self.setup_update_customer_dialog, parent=dialog))
    
    def setup_change_password_dialog(self, dialog):
        """Thiết lập change password dialog"""
        if self.controller:
            self.connect_signal_once(
                self.controller.change_password_success,
                lambda msg: self._on_change_password_success(dialog, msg)
            )
            self.connect_signal_once(
                self.controller.change_password_failed,
                lambda msg: self._on_change_password_failed(dialog, msg)
            )
        self.connect_button(dialog, "btnSaveChangePassword", lambda: self.submit_change_password(dialog))
    
    def submit_change_password(self, dialog):
        """Xử lý đổi mật khẩu"""
        current = self.line_edit(dialog, "lineEditCurrentPassword")
        new = self.line_edit(dialog, "lineEditNewPassword")
        confirm = self.line_edit(dialog, "lineEditConfirmNewPassword")
        result = self.label(dialog, "labelChangePasswordResult")
        
        current_text = current.text().strip() if current else ""
        new_text = new.text().strip() if new else ""
        confirm_text = confirm.text().strip() if confirm else ""
        
        if not current_text or not new_text or not confirm_text:
            set_label_state(result, "Không được bỏ trống mật khẩu.", "error")
            return
        if new_text != confirm_text:
            set_label_state(result, "Mật khẩu mới không khớp.", "error")
            return
        if len(new_text) < 6:
            set_label_state(result, "Mật khẩu mới phải có ít nhất 6 ký tự.", "error")
            return
        
        if self.controller:
            sent = self.controller.change_password(current_text, new_text)
            if sent:
                set_label_state(result, "Dang gui yeu cau doi mat khau...", "success")
            return
        
        set_label_state(result, "Khong tim thay ket noi Server.", "error")
    
    def _on_change_password_success(self, dialog, msg):
        result = self.label(dialog, "labelChangePasswordResult")
        set_label_state(result, msg or "Doi mat khau thanh cong!", "success")

    def _on_change_password_failed(self, dialog, msg):
        result = self.label(dialog, "labelChangePasswordResult")
        set_label_state(result, msg or "Doi mat khau that bai.", "error")

    def setup_deposit_dialog(self, dialog):
        """Thiết lập deposit dialog"""
        self.connect_button(dialog, "btnSubmitDeposit", lambda: self.submit_deposit(dialog))
    
    def submit_deposit(self, dialog):
        """Xử lý nạp tiền"""
        amount = self.line_edit(dialog, "lineEditDepositAmount")
        result = self.label(dialog, "labelDepositResult")
        method_combo = dialog.findChild(QtWidgets.QComboBox, "comboDepositPaymentMethod")
        
        amount_text = amount.text().strip().replace(",", "").replace(".", "") if amount else ""
        
        if not amount_text.isdigit() or int(amount_text) <= 0:
            set_label_state(result, "Số tiền nạp phải là số dương.", "error")
            return
        
        amount_value = int(amount_text)
        method = method_combo.currentText() if method_combo else "TIỀN MẶT"
        
        if self.controller:
            self.controller.deposit(amount_value, method)
        
        set_label_state(result, f"Yêu cầu nạp {amount_value} VNĐ thành công!", "success")
    
    def setup_update_customer_dialog(self, dialog):
        """Thiết lập update customer dialog"""
        # Điền thông tin hiện tại vào form cập nhật
        if self.controller:
            fullname_le = self.line_edit(dialog, "lineEditUpdateFullName")
            if fullname_le:
                fullname_le.setText(getattr(self.controller, "customer_name", ""))
            
            phone_le = self.line_edit(dialog, "lineEditUpdatePhone")
            if phone_le:
                phone_le.setText(getattr(self.controller, "phone", ""))
                
            username_le = self.line_edit(dialog, "lineEditUpdateUsername")
            if username_le:
                username_le.setText(getattr(self.controller, "username", ""))
                username_le.setEnabled(False) # Username không được phép thay đổi
                
            type_le = self.line_edit(dialog, "lineEditUpdateCustomerTypeReadonly")
            if type_le:
                type_le.setText(getattr(self.controller, "customer_type", ""))
                
            status_le = self.line_edit(dialog, "lineEditUpdateStatusReadonly")
            if status_le:
                status_le.setText(getattr(self.controller, "status", ""))

            # Kết nối signals để nhận phản hồi từ server
            self.connect_signal_once(
                self.controller.update_customer_success,
                lambda data: self._on_update_customer_success(dialog, data)
            )
            self.connect_signal_once(
                self.controller.update_customer_failed,
                lambda msg: self._on_update_customer_failed(dialog, msg)
            )

        self.connect_button(dialog, "btnSaveUpdateCustomer", lambda: self.submit_update_customer(dialog))
    
    def _on_update_customer_success(self, dialog, data):
        result = self.label(dialog, "labelUpdateCustomerResult")
        set_label_state(result, "Cập nhật thông tin thành công!", "success")
        
        progress = dialog.findChild(QtWidgets.QProgressBar, "progressUpdateCustomerLoading")
        if progress:
            progress.setVisible(False)
            
        parent = dialog.parent()
        if parent:
            fullname_le = self.line_edit(parent, "lineEditCustomerFullName")
            if fullname_le:
                fullname_le.setText(getattr(self.controller, "customer_name", ""))
            phone_le = self.line_edit(parent, "lineEditCustomerPhone")
            if phone_le:
                phone_le.setText(getattr(self.controller, "phone", ""))

    def _on_update_customer_failed(self, dialog, msg):
        result = self.label(dialog, "labelUpdateCustomerResult")
        set_label_state(result, msg or "Cập nhật thông tin thất bại.", "error")
        
        progress = dialog.findChild(QtWidgets.QProgressBar, "progressUpdateCustomerLoading")
        if progress:
            progress.setVisible(False)

    def submit_update_customer(self, dialog):
        """Xử lý cập nhật thông tin"""
        phone = self.line_edit(dialog, "lineEditUpdatePhone")
        fullname = self.line_edit(dialog, "lineEditUpdateFullName")
        result = self.label(dialog, "labelUpdateCustomerResult")
        
        phone_text = phone.text().strip() if phone else ""
        fullname_text = fullname.text().strip() if fullname else ""
        
        if not fullname_text:
            set_label_state(result, "Họ tên không được để trống.", "error")
            return
            
        if phone_text and not phone_text.replace(" ", "").isdigit():
            set_label_state(result, "Số điện thoại không hợp lệ.", "error")
            return
        
        if self.controller:
            set_label_state(result, "Đang gửi yêu cầu cập nhật...", "success")
            progress = dialog.findChild(QtWidgets.QProgressBar, "progressUpdateCustomerLoading")
            if progress:
                progress.setVisible(True)
            self.controller.update_customer(phone=phone_text, fullname=fullname_text)
        else:
            set_label_state(result, "Lỗi: Không tìm thấy kết nối.", "error")
    
    def open_dialog(self, ui_name: str, setup=None, parent=None):
        """Mở dialog"""
        parent = parent or self.panel
        dialog = load_ui(os.path.join(UI_PATH, ui_name), parent)
        
        if setup:
            setup(dialog)
        
        self.connect_standard_close_buttons(dialog)
        center_window(dialog, parent)

        exec_dialog = getattr(dialog, "exec", None) or getattr(dialog, "exec_", None)
        if exec_dialog:
            exec_dialog()
        else:
            dialog.show()

        if dialog is self._active_login_dialog:
            self._active_login_dialog = None
        if dialog is self._active_service_dialog:
            self._active_service_dialog = None
        
        dialog.deleteLater()
    
    def connect_standard_close_buttons(self, dialog):
        """Kết nối nút đóng dialog"""
        close_button_names = [
            "btnCloseLogin", "btnCloseServiceOrder", "btnCloseUtilities",
            "btnCloseChat", "btnCloseCustomerInfo", "btnCancelChangePassword",
            "btnCancelUpdateCustomer", "btnCancelDeposit", "btnCloseToast"
        ]
        for name in close_button_names:
            btn = self.button(dialog, name)
            if btn:
                btn.clicked.connect(dialog.reject if hasattr(dialog, "reject") else dialog.close)
    
    def setup_login_dialog(self, dialog):
        """Thiết lập login dialog"""
        self._active_login_dialog = dialog
        self.connect_button(dialog, "btnSubmitLogin", lambda: self.submit_login(dialog))
    
    def submit_login(self, dialog):
        """Xử lý đăng nhập"""
        username = self.line_edit(dialog, "lineEditUsername")
        password = self.line_edit(dialog, "lineEditPassword")
        error_label = self.label(dialog, "labelLoginError")
        
        if username and password:
            if not username.text().strip() or not password.text().strip():
                set_label_state(error_label, "Tên đăng nhập và mật khẩu không được bỏ trống.", "error")
                return
        
        if self.controller:
            username_text = username.text().strip() if username else ""
            password_text = password.text().strip() if password else ""
            sent = self.controller.login(username_text, password_text)
            if sent is False:
                set_label_state(error_label, "Không gửi được yêu cầu đăng nhập tới Server.", "error")
            else:
                set_label_state(error_label, "Đang đăng nhập...", "success")
        else:
            set_label_state(error_label, "Không có controller/socket client.", "error")
    
    def setup_service_dialog(self, dialog):
        """Thiết lập service dialog"""
        self._active_service_dialog = dialog
        current_machine = self.label(dialog, "labelCurrentMachineForService")
        if current_machine:
            current_machine.setText(self.computer_name)

        self.connect_button(dialog, "btnRefreshServiceCatalog", lambda: self._request_service_menu(dialog))
        self.connect_button(dialog, "btnSubmitServiceOrder", lambda: self.submit_service_order(dialog))
        search = self.line_edit(dialog, "lineEditServiceSearch")
        if search:
            search.textChanged.connect(lambda: self._populate_service_catalog(dialog, self._service_catalog))
        self._populate_service_catalog(dialog, self._service_catalog)
        self._update_requested_total(dialog)
        self._request_service_menu(dialog)
    
    def submit_service_order(self, dialog):
        """Xử lý đặt đồ"""
        table = dialog.findChild(QtWidgets.QTableWidget, "tableRequestedServices")
        error_label = self.label(dialog, "labelServiceOrderError")
        
        if table is None or table.rowCount() <= 0:
            set_label_state(error_label, "Chưa có dịch vụ trong danh sách.", "error")
            return
        
        if self.controller:
            # Lấy items từ table
            items = []
            for i in range(table.rowCount()):
                name_item = table.item(i, 0)
                qty_item = table.item(i, 1)
                service_id = name_item.data(qt_enum(QtCore.Qt, "ItemDataRole.UserRole", "UserRole")) if name_item else None
                qty_text = qty_item.text() if qty_item else "1"
                try:
                    quantity = int(qty_text)
                except ValueError:
                    quantity = 1
                items.append({"madichvu": service_id, "soluong": quantity})

            sent = self.controller.order_service(items)
            set_label_state(
                self.label(dialog, "labelServiceOrderNotice"),
                "Đang gửi đơn dịch vụ..." if sent else "Không gửi được đơn dịch vụ.",
                "success" if sent else "error",
            )
        else:
            set_label_state(error_label, "Không có controller/socket client.", "error")

    def _request_service_menu(self, dialog):
        progress = dialog.findChild(QtWidgets.QProgressBar, "progressServiceLoading")
        if progress:
            progress.setVisible(True)
        notice = self.label(dialog, "labelServiceOrderNotice")
        if self.controller and hasattr(self.controller, "request_menu"):
            sent = self.controller.request_menu()
            if not sent:
                if progress:
                    progress.setVisible(False)
                set_label_state(notice, "Không gửi được yêu cầu tải DICHVU tới Server.", "error")
        else:
            if progress:
                progress.setVisible(False)
            set_label_state(notice, "Client chưa có controller/socket để tải DICHVU.", "error")

    def _on_menu_updated(self, services):
        self._service_catalog = list(services or [])
        if self._active_service_dialog is not None:
            self._populate_service_catalog(self._active_service_dialog, self._service_catalog)

    def _populate_service_catalog(self, dialog, services):
        search = self.line_edit(dialog, "lineEditServiceSearch")
        keyword = search.text().strip().lower() if search else ""
        filtered_services = []
        for service in services or []:
            haystack = (
                f"{service.get('MADICHVU') or service.get('id') or service.get('service_id') or ''} "
                f"{service.get('TENDICHVU') or service.get('name') or ''}"
            ).lower()
            if keyword and keyword not in haystack:
                continue
            filtered_services.append(service)

        table_names = [
            "tableFoodServices",
            "tableDrinkServices",
            "tableGameCardServices",
            "tableOtherServices",
        ]
        for name in table_names:
            table = dialog.findChild(QtWidgets.QTableWidget, name)
            if table:
                table.setRowCount(0)

        for service in filtered_services:
            table_name = self._service_table_name(service)
            table = dialog.findChild(QtWidgets.QTableWidget, table_name)
            if table is None:
                table = dialog.findChild(QtWidgets.QTableWidget, "tableOtherServices")
            if table is None:
                continue
            self._append_service_row(dialog, table, service)

        empty = self.label(dialog, "labelServiceEmpty")
        if empty:
            empty.setVisible(not bool(filtered_services))
            if services and not filtered_services:
                empty.setText("Không có dịch vụ khớp tìm kiếm.")
            else:
                empty.setText("Chưa có dữ liệu dịch vụ. Backend cần trả danh sách DICHVU còn bán và còn tồn kho.")
        progress = dialog.findChild(QtWidgets.QProgressBar, "progressServiceLoading")
        if progress:
            progress.setVisible(False)

    def _append_service_row(self, dialog, table, service):
        row = table.rowCount()
        table.insertRow(row)

        service_id = service.get("MADICHVU") or service.get("id") or service.get("service_id")
        name = service.get("TENDICHVU") or service.get("name") or ""
        price = self._to_number(service.get("DONGIA") or service.get("price"))
        stock = int(self._to_number(service.get("SOLUONGTON") or service.get("stock") or 0))
        status = service.get("TRANGTHAI") or service.get("status") or "ĐANG BÁN"

        name_item = QtWidgets.QTableWidgetItem(str(name))
        name_item.setData(qt_enum(QtCore.Qt, "ItemDataRole.UserRole", "UserRole"), service_id)
        table.setItem(row, 0, name_item)
        table.setItem(row, 1, QtWidgets.QTableWidgetItem(f"{price:,.0f} VNĐ"))
        table.setItem(row, 2, QtWidgets.QTableWidgetItem(str(stock)))
        table.setItem(row, 3, QtWidgets.QTableWidgetItem(str(status)))

        add_btn = QtWidgets.QPushButton("Thêm")
        add_btn.setEnabled(str(status).upper() == "ĐANG BÁN" and stock > 0)
        add_btn.clicked.connect(lambda _=False, svc=dict(service): self._add_requested_service(dialog, svc))
        table.setCellWidget(row, 4, add_btn)

    def _add_requested_service(self, dialog, service):
        table = dialog.findChild(QtWidgets.QTableWidget, "tableRequestedServices")
        if table is None:
            return

        role = qt_enum(QtCore.Qt, "ItemDataRole.UserRole", "UserRole")
        service_id = service.get("MADICHVU") or service.get("id") or service.get("service_id")
        name = service.get("TENDICHVU") or service.get("name") or ""
        unit = service.get("DONVI") or service.get("unit") or ""
        price = self._to_number(service.get("DONGIA") or service.get("price"))

        for row in range(table.rowCount()):
            item = table.item(row, 0)
            if item and str(item.data(role)) == str(service_id):
                qty_item = table.item(row, 1)
                try:
                    quantity = int(qty_item.text()) + 1 if qty_item else 2
                except ValueError:
                    quantity = 2
                self._set_requested_quantity(table, row, quantity, price)
                self._update_requested_total(dialog)
                return

        row = table.rowCount()
        table.insertRow(row)
        name_item = QtWidgets.QTableWidgetItem(str(name))
        name_item.setData(role, service_id)
        table.setItem(row, 0, name_item)
        table.setItem(row, 1, QtWidgets.QTableWidgetItem("1"))
        table.setItem(row, 2, QtWidgets.QTableWidgetItem(str(unit)))
        price_item = QtWidgets.QTableWidgetItem(f"{price:,.0f} VNĐ")
        price_item.setData(role, price)
        table.setItem(row, 3, price_item)
        table.setItem(row, 4, QtWidgets.QTableWidgetItem(f"{price:,.0f} VNĐ"))
        remove_btn = QtWidgets.QPushButton("Xóa")
        remove_btn.clicked.connect(lambda _=False, tbl=table, btn=remove_btn: self._remove_requested_row(dialog, tbl, btn))
        table.setCellWidget(row, 5, remove_btn)
        self._update_requested_total(dialog)

    def _set_requested_quantity(self, table, row, quantity, price):
        table.setItem(row, 1, QtWidgets.QTableWidgetItem(str(max(1, int(quantity)))))
        table.setItem(row, 4, QtWidgets.QTableWidgetItem(f"{price * max(1, int(quantity)):,.0f} VNĐ"))

    def _remove_requested_row(self, dialog, table, button):
        for row in range(table.rowCount()):
            if table.cellWidget(row, 5) is button:
                table.removeRow(row)
                break
        self._update_requested_total(dialog)

    def _update_requested_total(self, dialog):
        table = dialog.findChild(QtWidgets.QTableWidget, "tableRequestedServices")
        label = self.label(dialog, "labelRequestedTotalValue")
        if table is None or label is None:
            return
        role = qt_enum(QtCore.Qt, "ItemDataRole.UserRole", "UserRole")
        total = 0.0
        for row in range(table.rowCount()):
            price_item = table.item(row, 3)
            qty_item = table.item(row, 1)
            price = self._to_number(price_item.data(role) if price_item else 0)
            try:
                quantity = int(qty_item.text()) if qty_item else 1
            except ValueError:
                quantity = 1
            total += price * quantity
        label.setText(f"{total:,.0f} VNĐ")

    def _service_table_name(self, service):
        text = str(service.get("LOAIDICHVU") or service.get("category") or "").upper()
        if "ĂN" in text or "FOOD" in text:
            return "tableFoodServices"
        if "UỐNG" in text or "NUOC" in text or "DRINK" in text or "NƯỚC" in text:
            return "tableDrinkServices"
        if "THẺ" in text or "THE" in text or "CARD" in text:
            return "tableGameCardServices"
        return "tableOtherServices"

    @staticmethod
    def _to_number(value):
        try:
            return float(str(value or 0).replace(",", "").replace(" VNĐ", "").replace("đ", ""))
        except Exception:
            return 0.0
    
    def _on_utilities_click(self):
        self.open_dialog("client_utilities_dialog.ui")
    
    def _on_chat_click(self):
        self.open_dialog("client_chat_dialog.ui", self.setup_chat_dialog)
    
    def setup_chat_dialog(self, dialog):
        self._active_chat_dialog = dialog
        if hasattr(dialog, "destroyed"):
            dialog.destroyed.connect(lambda *_: setattr(self, "_active_chat_dialog", None))
        self.connect_button(dialog, "btnSendChatMessage", lambda: self.submit_chat_message(dialog))
        empty_label = dialog.findChild(QtWidgets.QLabel, "labelChatEmpty")
        messages = dialog.findChild(QtWidgets.QTextEdit, "textEditChatMessages")
        if messages is not None and self._client_chat_history:
            messages.setPlainText("\n".join(self._client_chat_history))
        if empty_label is not None:
            has_messages = bool(messages and messages.toPlainText().strip())
            empty_label.setVisible(not has_messages)
    
    def submit_chat_message(self, dialog):
        input_box = dialog.findChild(QtWidgets.QTextEdit, "textEditChatInput")
        messages = dialog.findChild(QtWidgets.QTextEdit, "textEditChatMessages")
        empty_label = dialog.findChild(QtWidgets.QLabel, "labelChatEmpty")
        
        text = input_box.toPlainText().strip() if input_box else ""
        if not text:
            return
        
        if messages:
            current = messages.toPlainText().strip()
            next_text = f"{current}\nKhách: {text}".strip()
            messages.setPlainText(next_text)
            self._client_chat_history = next_text.splitlines()
        if empty_label is not None:
            empty_label.setVisible(False)

        if self.controller:
            sent = self.controller.send_chat_message(text)
            if not sent and messages:
                current = messages.toPlainText().strip()
                messages.setPlainText(f"{current}\n[Không gửi được tới Server]".strip())
        
        if input_box:
            input_box.clear()

    def _append_chat_message(self, sender: str, text: str, timestamp: str = ""):
        dialog = self._active_chat_dialog
        sender_label = "Nhân viên" if str(sender or "").lower() in {"admin", "server"} else str(sender or "Nhân viên")
        time_text = f" [{timestamp}]" if timestamp else ""
        line = f"{sender_label}{time_text}: {text}"
        self._client_chat_history.append(line)
        if dialog is None:
            return

        messages = dialog.findChild(QtWidgets.QTextEdit, "textEditChatMessages")
        empty_label = dialog.findChild(QtWidgets.QLabel, "labelChatEmpty")
        if messages is None:
            return

        sender_label = "Nhân viên" if str(sender or "").lower() in {"admin", "server"} else str(sender or "Nhân viên")
        time_text = f" [{timestamp}]" if timestamp else ""
        current = messages.toPlainText().strip()
        next_text = f"{current}\n{line}".strip()
        messages.setPlainText(next_text)
        self._client_chat_history = next_text.splitlines()
        if empty_label is not None:
            empty_label.setVisible(False)
    
    def _on_help_click(self):
        if self.controller and self.controller.send_chat_message("Khách yêu cầu hỗ trợ", category="support"):
            self.show_message("Hỗ trợ", "Đã gửi yêu cầu hỗ trợ tới Server.")
        else:
            self.show_message("Hỗ trợ", "Không gửi được yêu cầu hỗ trợ tới Server.")
    
    def _toggle_panel_body(self):
        panel_body = self.panel.findChild(QtWidgets.QFrame, "clientPanel")
        button = self.button(self.panel, "btnToggleClientPanel")
        if panel_body is None:
            return
        panel_body.setVisible(not panel_body.isVisible())
        if button:
            button.setText("-" if panel_body.isVisible() else "+")
        self.panel.adjustSize()


def main(argv=None):
    """Main entry point"""
    argv = argv or sys.argv
    
    from client.config.settings import resolve_client_runtime_config
    runtime_config = resolve_client_runtime_config(argv[1:])
    computer_id = runtime_config["computer_id"]
    computer_name = runtime_config["computer_name"]
    server_host = runtime_config["server_host"]
    server_port = runtime_config["server_port"]
    use_fullscreen = runtime_config["use_fullscreen"]
    
    app = QtWidgets.QApplication(argv)
    runner = ClientUiRunner(
        app,
        computer_id=computer_id, 
        computer_name=computer_name,
        server_host=server_host,
        server_port=server_port,
        use_fullscreen_login=use_fullscreen,
        auto_select_computer=runtime_config.get("auto_select_computer", False),
    )
    return runner.run()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
        QtWidgets.QMessageBox.critical(None, "Lỗi chạy client", str(exc))
        raise
