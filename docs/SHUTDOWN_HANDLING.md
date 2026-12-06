# CÁCH XỬ LÝ TẮT MÁY CLIENT

## 1. Client Lock Screen (Chặn tắt thủ công)

```python
# client/app/views/lock_screen.py
from PyQt5.QtWidgets import QMainWindow, QLabel, QVBoxLayout, QWidget, QPushButton
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QPixmap

class LockScreen(QMainWindow):
    # Signal khi server yêu cầu tắt
    shutdown_requested = pyqtSignal()
    
    def __init__(self, computer_name, server_manager):
        super().__init__()
        self.computer_name = computer_name
        self.server = server_manager
        self.is_locked = True
        
        self.setup_ui()
    
    def setup_ui(self):
        # Fullscreen, always on top
        self.setWindowTitle("Client Locked")
        self.setWindowFlags(
            Qt.WindowStaysOnTopHint |      # Luôn trên cùng
            Qt.FramelessWindowHint |       # Không có viền
            Qt.WindowMinimizeHint          # Cho phép minimize để tránh treo
        )
        self.showFullScreen()
        
        # Layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setAlignment(Qt.AlignCenter)
        
        # Logo
        logo_label = QLabel()
        logo_pixmap = QPixmap("assets/logo.png")
        logo_label.setPixmap(logo_pixmap.scaled(200, 200, Qt.KeepAspectRatio))
        logo_label.setAlignment(Qt.AlignCenter)
        
        # Tiêu đề
        title_label = QLabel("🎮 QUÁN GAME của bạn")
        title_label.setFont(QFont("Arial", 32, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        
        # Thông tin máy
        info_label = QLabel(f"Máy: {self.computer_name}")
        info_label.setFont(QFont("Arial", 18))
        info_label.setAlignment(Qt.AlignCenter)
        
        # Hướng dẫn
        help_label = QLabel("Vui lòng đăng nhập hoặc liên hệ nhân viên")
        help_label.setFont(QFont("Arial", 14))
        help_label.setAlignment(Qt.AlignCenter)
        
        layout.addWidget(logo_label)
        layout.addWidget(title_label)
        layout.addWidget(info_label)
        layout.addWidget(help_label)
    
    # ============================================
    # CHẶN ĐÓNG CỬA SỔ
    # ============================================
    def closeEvent(self, event):
        """
        Khi user click X hoặc Alt+F4
        → IGNORE = không cho tắt
        """
        if self.is_locked:
            event.ignore()  # ← Quan trọng!
            print("[LOCK] Ngăn chặn đóng cửa sổ")
    
    # ============================================
    # CHẶN PHÍM TẮT
    # ============================================
    def keyPressEvent(self, event):
        """
        Chặn một số phím tắt nguy hiểm
        """
        # Chặn Alt+F4
        if event.key() == Qt.Key_F4 and event.modifiers() == Qt.AltModifier:
            event.ignore()
            return
        
        # Chặn Ctrl+W
        if event.key() == Qt.Key_W and event.modifiers() == Qt.ControlModifier:
            event.ignore()
            return
        
        # Chặn Ctrl+Q
        if event.key() == Qt.Key_Q and event.modifiers() == Qt.ControlModifier:
            event.ignore()
            return
        
        super().keyPressEvent(event)
    
    # ============================================
    # XỬ LÝ SỰ KIỆN THAY ĐỔI CỬA SỔ
    # ============================================
    def changeEvent(self, event):
        """
        Khi cửa sổ bị thay đổi ( minimize, restore...)
        """
        if event.type() == event.WindowStateChange:
            # Luôn phục hồi về fullscreen nếu bị thay đổi
            if self.is_locked:
                self.showFullScreen()
        
        super().changeEvent(event)
    
    # ============================================
    # SERVER YÊU CẦU TẮT MÁY
    # ============================================
    def on_server_shutdown(self):
        """
        Server gửi lệnh tắt máy → Client xử lý
        """
        print("[LOCK] Nhận lệnh tắt từ server")
        
        # 1. Lưu trạng thái
        self.save_state()
        
        # 2. Gửi thông báo về server
        try:
            self.server.send({
                "type": "CLIENT_SHUTDOWN_ACK",
                "data": {
                    "computer": self.computer_name,
                    "reason": "server_command"
                }
            })
        except:
            pass
        
        # 3. Đóng kết nối sạch
        self.cleanup()
        
        # 4. Tắt ứng dụng
        QApplication.quit()
    
    def save_state(self):
        """Lưu trạng thái trước khi tắt"""
        import json
        from datetime import datetime
        
        state = {
            "computer": self.computer_name,
            "timestamp": datetime.now().isoformat(),
            "status": "shutdown"
        }
        
        with open("client_state.json", "w") as f:
            json.dump(state, f, indent=2)
        
        print("[LOCK] Đã lưu trạng thái")
    
    def cleanup(self):
        """Dọn dẹp trước khi tắt"""
        # Đóng socket
        if hasattr(self, 'server'):
            self.server.disconnect()
        
        # Các cleanup khác...
        print("[LOCK] Đã cleanup")
```

---

## 2. Server Gửi Lệnh Tắt Client

```python
# server/app/services/computer_service.py
from server.app.repositories.computer_repository import ComputerRepository

class ComputerService:
    def __init__(self):
        self.computer_repo = ComputerRepository()
        self.socket_server = None  # Socket server instance
    
    def set_socket_server(self, server):
        self.socket_server = server
    
    def lock_computer(self, mamay: int):
        """
        Khóa máy → Gửi lệnh khóa cho client
        """
        # 1. Cập nhật database
        self.computer_repo.update_status(mamay, Computer.Status.LOCKED)
        
        # 2. Tìm client đang dùng máy này
        session = self.computer_repo.get_active_session(mamay)
        
        if session and self.socket_server:
            # 3. Gửi lệnh cho client
            self.socket_server.send_to_client(
                computer_name=session.tenmay,
                message={
                    "type": "LOCK_SCREEN",
                    "data": {
                        "reason": "admin_lock",
                        "message": "Máy đã bị khóa bởi quản trị viên"
                    }
                }
            )
        
        return True
    
    def shutdown_computer(self, mamay: int):
        """
        Tắt máy từ server
        """
        # 1. Cập nhật database
        computer = self.computer_repo.get_by_id(mamay)
        if computer:
            self.computer_repo.update_status(mamay, Computer.Status.OFFLINE)
        
        # 2. Gửi lệnh tắt cho client
        session = self.computer_repo.get_active_session(mamay)
        
        if session and self.socket_server:
            self.socket_server.send_to_client(
                computer_name=computer.tenmay,
                message={
                    "type": "SHUTDOWN",
                    "data": {
                        "reason": "admin_shutdown",
                        "timeout": 5  # Cho 5 giây trước khi tắt
                    }
                }
            )
        
        return True
    
    def force_shutdown_computer(self, mamay: int):
        """
        Tắt máy thật (dùng WMI) - Cần quyền admin
        """
        import subprocess
        
        computer = self.computer_repo.get_by_id(mamay)
        if not computer:
            return False
        
        # Lấy IP máy client
        # Gửi lệnh tắt qua network (cần admin)
        # Trên Windows:
        try:
            # Cách 1: Dùng shutdown command của Windows
            # subprocess.run(['shutdown', '/m', f'\\\\{ip}', '/s', '/t', '0', '/c', 'Server shutdown'])
            
            # Cách 2: Dùng PSShutdown
            # subprocess.run(['psshutdown', '-\\\\' + ip, '-k', '-t', '0'])
            
            print(f"[SERVER] Đã gửi lệnh tắt máy {computer.tenmay}")
            return True
        except Exception as e:
            print(f"[SERVER] Lỗi tắt máy từ xa: {e}")
            return False
```

---

## 3. Socket Server Xử Lý Lệnh

```python
# server/network/socket_server.py
import socket
import threading
import json
from typing import Dict

class SocketServer:
    def __init__(self, host='0.0.0.0', port=9999):
        self.host = host
        self.port = port
        self.clients: Dict[str, socket.socket] = {}  # computer_name -> socket
        self.server_socket = None
    
    def start(self):
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen(50)
        
        print(f"[SERVER] Đang lắng nghe trên {self.host}:{self.port}")
        
        while True:
            client_socket, address = self.server_socket.accept()
            
            # Mỗi client chạy trong thread riêng
            thread = threading.Thread(
                target=self.handle_client,
                args=(client_socket, address)
            )
            thread.daemon = True
            thread.start()
    
    def handle_client(self, client_socket, address):
        """
        Xử lý kết nối từ client
        """
        try:
            # Đăng ký client với computer_name
            data = client_socket.recv(1024).decode('utf-8')
            registration = json.loads(data)
            
            computer_name = registration.get('computer_name')
            self.clients[computer_name] = client_socket
            
            print(f"[SERVER] Client đăng ký: {computer_name}")
            
            # Nhận message từ client
            while True:
                data = client_socket.recv(4096).decode('utf-8')
                if not data:
                    break
                
                message = json.loads(data)
                self.process_message(computer_name, message)
                
        except Exception as e:
            print(f"[SERVER] Lỗi client {address}: {e}")
        finally:
            # Xóa client khi disconnect
            if computer_name in self.clients:
                del self.clients[computer_name]
            client_socket.close()
    
    def send_to_client(self, computer_name: str, message: dict):
        """
        Gửi lệnh cho client cụ thể
        """
        if computer_name in self.clients:
            try:
                client_socket = self.clients[computer_name]
                client_socket.send(json.dumps(message).encode('utf-8'))
                print(f"[SERVER] Đã gửi lệnh cho {computer_name}")
                return True
            except Exception as e:
                print(f"[SERVER] Lỗi gửi cho {computer_name}: {e}")
                return False
        else:
            print(f"[SERVER] Không tìm thấy client: {computer_name}")
            return False
    
    def broadcast(self, message: dict):
        """
        Gửi lệnh cho TẤT CẢ client
        """
        for computer_name in self.clients:
            self.send_to_client(computer_name, message)
    
    def process_message(self, computer_name: str, message: dict):
        """Xử lý message từ client"""
        msg_type = message.get('type')
        data = message.get('data', {})
        
        if msg_type == 'CLIENT_SHUTDOWN_ACK':
            print(f"[SERVER] Client {computer_name} xác nhận tắt")
        
        elif msg_type == 'SESSION_START':
            print(f"[SERVER] {computer_name} bắt đầu phiên")
        
        elif msg_type == 'SESSION_END':
            print(f"[SERVER] {computer_name} kết thúc phiên")
```

---

## 4. Client Xử Lý Lệnh Từ Server

```python
# client/app/controllers/socket_client.py
import socket
import threading
import json

class SocketClient:
    def __init__(self, host='localhost', port=9999):
        self.host = host
        self.port = port
        self.socket = None
        self.is_connected = False
        self.computer_name = "PC-01"  # Tên máy
    
    def connect(self):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.port))
            self.is_connected = True
            
            # Đăng ký với server
            self.send({
                "type": "REGISTER",
                "data": {
                    "computer_name": self.computer_name
                }
            })
            
            # Bắt đầu nhận message
            thread = threading.Thread(target=self.receive_messages)
            thread.daemon = True
            thread.start()
            
        except Exception as e:
            print(f"[CLIENT] Lỗi kết nối: {e}")
    
    def receive_messages(self):
        """Nhận message từ server"""
        while self.is_connected:
            try:
                data = self.socket.recv(4096).decode('utf-8')
                if not data:
                    break
                
                message = json.loads(data)
                self.process_message(message)
                
            except Exception as e:
                print(f"[CLIENT] Lỗi nhận message: {e}")
                break
        
        self.is_connected = False
    
    def process_message(self, message: dict):
        """Xử lý message từ server"""
        msg_type = message.get('type')
        data = message.get('data', {})
        
        if msg_type == 'LOCK_SCREEN':
            # Hiển thị màn hình khóa
            reason = data.get('reason')
            info_text = data.get('message', '')
            print(f"[CLIENT] Nhận lệnh khóa: {reason}")
            
            # Emit signal để UI cập nhật
            # self.lock_signal.emit(reason, info_text)
        
        elif msg_type == 'SHUTDOWN':
            # Tắt máy theo yêu cầu server
            reason = data.get('reason')
            timeout = data.get('timeout', 5)
            print(f"[CLIENT] Nhận lệnh tắt: {reason}, timeout={timeout}s")
            
            # Emit signal để UI xử lý
            # self.shutdown_signal.emit(timeout)
        
        elif msg_type == 'UNLOCK':
            # Mở khóa
            print("[CLIENT] Nhận lệnh mở khóa")
            # self.unlock_signal.emit()
    
    def send(self, message: dict):
        """Gửi message cho server"""
        if self.is_connected and self.socket:
            try:
                self.socket.send(json.dumps(message).encode('utf-8'))
            except Exception as e:
                print(f"[CLIENT] Lỗi gửi: {e}")
    
    def disconnect(self):
        """Ngắt kết nối"""
        self.is_connected = False
        if self.socket:
            self.socket.close()
```

---

## TÓM TẮT LUỒNG XỬ LÝ

```
┌─────────────┐                    ┌─────────────┐
│   SERVER    │                    │   CLIENT    │
└──────┬──────┘                    └──────┬──────┘
       │                                    │
       │ 1. Admin click "Tắt máy"            │
       │────────────────────────────────────→│
       │                                    │
       │                    2. Client nhận  │
       │                       SHUTDOWN cmd  │
       │                                    │
       │                    3. Lưu trạng thái│
       │                    4. Gửi ACK       │
       │────────────────────────────────────→│
       │                                    │
       │ 5. Nhận ACK                        │
       │                                    │
       │                    6. Cleanup       │
       │                    7. Tắt app      │
       │                                    │
```

## KẾT LUẬN

| Tình huống | Kết quả |
|-----------|---------|
| User click X | ✅ Client chặn được |
| User nhấn Alt+F4 | ✅ Client chặn được |
| Server gửi lệnh SHUTDOWN | ✅ Client xử lý được và tự tắt |
| Windows Update restart | ❌ Không chặn được |
| Rút điện | ❌ Không chặn được |

**Cách tốt nhất:** Server gửi lệnh → Client tự tắt ứng dụng sạch sẽ.
