# Phase 4: Socket Server-Client & PyQt6 UI
## Issues cho 4 thành viên + Issue 5 (3 tính năng bổ sung)

---

## TỔNG QUAN QUAN TRỌNG: Server Điều Khiển Client

Phase 4 có **2 chiều** giao tiếp:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         LUỒNG 1: Client ↔ Server                        │
│                                                                         │
│   Client ────────────────────────► Server                               │
│   (gửi yêu cầu)                    (nhận & xử lý)                     │
│                                                                         │
│   Client ◄─────────────────────── Server                               │
│   (nhận phản hồi)                   (gửi phản hồi)                    │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                         LUỒNG 2: Server → Client                      │
│                                                                         │
│   Server ────────────────────────► Client                               │
│   (Admin điều khiển)                (nhận & xử lý)                    │
│                                                                         │
│   Có thể: Khóa máy, Tắt máy, Mở khóa, Thông báo, Ép đăng xuất      │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Tổng quan Phase 4

Phase 4 xây dựng hệ thống Socket Server-Client để kết nối máy quản lý (Server) và máy trạm (Client), cùng với giao diện PyQt6.

**Hệ thống có 2 luồng dữ liệu:**
1. **Luồng 1 (Socket)**: Client ↔ Server qua TCP Socket (JSON messages)
2. **Luồng 2 (Direct)**: Server UI ↔ Controllers gọi trực tiếp

**Đặc biệt - Luồng 3 (Server → Client):**
3. **Luồng 3 (Control)**: Server điều khiển Client (khóa máy, tắt máy, thông báo)

**Cấu trúc thư mục cần tạo:**
```
BTL_PY/
├── server/app/
│   ├── socket/                    # Luồng 1: TCP Server (Socket)
│   │   ├── __init__.py
│   │   ├── server.py             # TCP Server chính (port 9999)
│   │   ├── client_handler.py     # Xử lý kết nối client
│   │   ├── protocol.py           # Message format (CLIENT_ACTIONS + SERVER_ACTIONS)
│   │   └── events.py             # Event handlers (gọi Services)
│   │
│   ├── controllers/              # Luồng 2: Server Controllers (Direct)
│   │   ├── __init__.py
│   │   ├── base_controller.py
│   │   ├── server_controller.py  # Controller chính cho Server UI
│   │   ├── auth_controller.py
│   │   ├── session_controller.py
│   │   ├── service_controller.py
│   │   └── computer_controller.py  # ← CÓ KHÓA/TẮT MÁY
│   │
│   └── views/                    # Luồng 2: PyQt6 Server Dashboard
│       ├── __init__.py
│       ├── main_window.py
│       ├── dashboard_view.py
│       ├── computer_management_view.py  # ← CÓ NÚT KHÓA/TẮT
│       ├── customer_management_view.py
│       ├── invoice_management_view.py
│       ├── service_management_view.py
│       ├── promotion_management_view.py
│       ├── statistics_view.py
│       └── components/
│           ├── computer_button.py
│           ├── summary_card.py
│           └── dialogs/
│
├── client/app/
│   ├── socket/                   # Luồng 1 & 3: TCP Client
│   │   ├── __init__.py
│   │   ├── client.py            # TCP Client + xử lý SERVER_ACTIONS
│   │   ├── protocol.py          # CLIENT_ACTIONS + SERVER_ACTIONS
│   │   └── connection.py
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── auth_service.py
│   │   ├── session_service.py
│   │   └── order_service.py
│   │
│   ├── controllers/
│   │   ├── __init__.py
│   │   └── app_controller.py    # ← CÓ xử lý khóa/tắt máy
│   │
│   ├── views/                   # Luồng 3: Xử lý Server commands
│   │   ├── __init__.py
│   │   ├── lock_screen.py      # Màn hình khóa máy
│   │   ├── login_screen.py
│   │   ├── main_screen.py
│   │   └── service_menu_screen.py
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   └── client_state.py
│   └── config.py
│
├── shared/
│   ├── protocol/
│   │   ├── __init__.py
│   │   └── message.py
│   └── constants/
│       └── message_types.py
```

---

## SƠ ĐỒ 3 LUỒNG DỮ LIỆU

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         LUỒNG 1: Client → Server                          │
│                                                                             │
│   ┌─────────────┐          ┌─────────────┐          ┌─────────────┐      │
│   │   Client    │   JSON   │    TCP      │   JSON   │   Server    │      │
│   │   Views     │────────►│   Client    │────────►│   Events    │      │
│   └─────────────┘          └─────────────┘          └──────┬──────┘      │
│                                                            │              │
│   Actions: LOGIN, LOGOUT, START_SESSION, END_SESSION,      │              │
│            ORDER_SERVICE, GET_SESSION_INFO                 ▼              │
│                                                       ┌─────────────┐   │
│                                                       │  Services   │   │
│                                                       └──────┬──────┘   │
│                                                              │           │
└──────────────────────────────────────────────────────────────▼────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         LUỒNG 2: Server → Client (Response)                │
│                                                                             │
│   ┌─────────────┐          ┌─────────────┐          ┌─────────────┐      │
│   │   Server    │   JSON   │    TCP      │   JSON   │   Client    │      │
│   │   Events    │────────►│   Server    │────────►│   Views     │      │
│   └─────────────┘          └─────────────┘          └──────┬──────┘      │
│                                                            │              │
│   Response: SUCCESS/ERROR cho LOGIN, START_SESSION,        │              │
│            ORDER_SERVICE...                                ▼              │
│                                                       Cập nhật UI         │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         LUỒNG 3: Server → Client (Control)                │
│                        ★ QUAN TRỌNG: Admin điều khiển Client ★             │
│                                                                             │
│   ┌─────────────┐          ┌─────────────┐          ┌─────────────┐      │
│   │   Server    │   JSON   │    TCP      │   JSON   │   Client    │      │
│   │   UI        │────────►│   Server    │────────►│   Client    │      │
│   │  (Admin)    │          │             │          │             │      │
│   └─────────────┘          └─────────────┘          └──────┬──────┘      │
│        │                                                   │              │
│   Admin click                                              │              │
│   "Khóa máy"                                              ▼              │
│   "Tắt máy"                                       ┌─────────────┐     │
│   "Mở khóa"                                        │ Xử lý lệnh  │     │
│   "Thông báo"                                      └──────┬──────┘     │
│   "Ép đăng xuất"                                        │              │
│                                                     Hiển thị/          │
│                                                     Khóa/Tắt           │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## ACTIONS TRONG 3 LUỒNG

### Luồng 1: Client → Server (CLIENT_ACTIONS)

```python
CLIENT_ACTIONS = {
    # Authentication
    "LOGIN": "LOGIN",                    # Client → Server
    "QUICK_LOGIN": "QUICK_LOGIN",        # Client → Server
    "LOGOUT": "LOGOUT",                  # Client → Server
    "REGISTER": "REGISTER",              # Client → Server
    
    # Session
    "START_SESSION": "START_SESSION",    # Client → Server
    "END_SESSION": "END_SESSION",        # Client → Server
    "GET_SESSION_INFO": "GET_SESSION_INFO",  # Client → Server
    
    # ★ TIỀN & THỜI GIAN ★
    "RECHARGE": "RECHARGE",             # Client → Server (Nạp tiền)
    "BUY_TIME": "BUY_TIME",            # Client → Server (Mua thêm giờ)
    "GET_BALANCE": "GET_BALANCE",       # Client → Server (Xem số dư)
    
    # ★ DỊCH VỤ & ĐỒ ĂN ★
    "ORDER_SERVICE": "ORDER_SERVICE",   # Client → Server (Đặt đồ)
    "GET_MENU": "GET_MENU",              # Client → Server (Lấy menu)
    "CANCEL_ORDER": "CANCEL_ORDER",     # Client → Server (Hủy đơn)
    
    # ★ CHAT ★
    "SEND_MESSAGE": "SEND_MESSAGE",      # Client → Server (Gửi tin nhắn)
    "GET_MESSAGES": "GET_MESSAGES",     # Client → Server (Lấy tin nhắn)
    
    # Computer
    "GET_COMPUTER_STATUS": "GET_COMPUTER_STATUS",  # Client → Server
    
    # System
    "HEARTBEAT": "HEARTBEAT",          # Client → Server (định kỳ)
    "REGISTER_COMPUTER": "REGISTER_COMPUTER",  # Client → Server (đăng ký)
}
```

### Luồng 2 & 3: Server → Client (SERVER_ACTIONS)

```python
SERVER_ACTIONS = {
    # Responses - Auth
    "LOGIN_SUCCESS": "LOGIN_SUCCESS",
    "LOGIN_FAILED": "LOGIN_FAILED",
    "LOGOUT_SUCCESS": "LOGOUT_SUCCESS",
    
    # Responses - Session
    "SESSION_STARTED": "SESSION_STARTED",
    "SESSION_ENDED": "SESSION_ENDED",
    "SESSION_UPDATE": "SESSION_UPDATE",  # ★ Cập nhật thời gian/số dư
    
    # ★ Responses - TIỀN & THỜI GIAN ★
    "RECHARGE_SUCCESS": "RECHARGE_SUCCESS",
    "RECHARGE_FAILED": "RECHARGE_FAILED",
    "BUY_TIME_SUCCESS": "BUY_TIME_SUCCESS",
    "BUY_TIME_FAILED": "BUY_TIME_FAILED",
    "BALANCE_UPDATE": "BALANCE_UPDATE",  # ★ Cập nhật số dư mới
    
    # ★ Responses - DỊCH VỤ ★
    "ORDER_CONFIRMED": "ORDER_CONFIRMED",
    "ORDER_FAILED": "ORDER_FAILED",
    "ORDER_DELIVERED": "ORDER_DELIVERED",  # ★ Đơn đã giao
    "ORDER_READY": "ORDER_READY",  # ★ Đơn sẵn sàng
    
    # ★ Responses - CHAT ★
    "NEW_MESSAGE": "NEW_MESSAGE",      # ★ Tin nhắn mới từ server/admin
    "MESSAGE_SENT": "MESSAGE_SENT",    # ★ Xác nhận gửi thành công
    
    # Error
    "ERROR": "ERROR",
    
    # Admin Control ★ ĐIỀU KHIỂN CLIENT ★
    "LOCK_SCREEN": "LOCK_SCREEN",           # Khóa màn hình client
    "UNLOCK_SCREEN": "UNLOCK_SCREEN",       # Mở khóa màn hình client
    "SHUTDOWN_CLIENT": "SHUTDOWN_CLIENT",   # Tắt client
    "RESTART_CLIENT": "RESTART_CLIENT",     # Khởi động lại client
    "FORCE_LOGOUT": "FORCE_LOGOUT",         # Ép đăng xuất
    
    # Notifications
    "NOTIFICATION": "NOTIFICATION",
    "PROMOTION": "PROMOTION",
    "PRICE_UPDATE": "PRICE_UPDATE",
    "SESSION_WARNING": "SESSION_WARNING",
}
```

---

## ISSUE 1: Server Socket & Controllers (Thành viên 1)
### Bao gồm cả Server điều khiển Client

#### A. Server Socket (`server/app/socket/`)

##### 1. protocol.py (CẬP NHẬT - Thêm SERVER_ACTIONS)

```python
# server/app/socket/protocol.py
import json
import uuid
from datetime import datetime
from typing import Optional, Dict, Any

# ============================================================
# CLIENT_ACTIONS: Client gửi lên Server
# ============================================================
CLIENT_ACTIONS = {
    # Authentication
    "LOGIN": "LOGIN",
    "QUICK_LOGIN": "QUICK_LOGIN",
    "LOGOUT": "LOGOUT",
    "REGISTER": "REGISTER",
    
    # Session
    "START_SESSION": "START_SESSION",
    "END_SESSION": "END_SESSION",
    "GET_SESSION_INFO": "GET_SESSION_INFO",
    
    # Service
    "ORDER_SERVICE": "ORDER_SERVICE",
    "GET_MENU": "GET_MENU",
    
    # Computer
    "GET_COMPUTER_STATUS": "GET_COMPUTER_STATUS",
    
    # System
    "HEARTBEAT": "HEARTBEAT",
    "REGISTER_COMPUTER": "REGISTER_COMPUTER",
}

# ============================================================
# SERVER_ACTIONS: Server gửi xuống Client ★ QUAN TRỌNG ★
# ============================================================
SERVER_ACTIONS = {
    # Responses
    "LOGIN_SUCCESS": "LOGIN_SUCCESS",
    "LOGIN_FAILED": "LOGIN_FAILED",
    "SESSION_STARTED": "SESSION_STARTED",
    "SESSION_ENDED": "SESSION_ENDED",
    "ORDER_CONFIRMED": "ORDER_CONFIRMED",
    "ORDER_FAILED": "ORDER_FAILED",
    "ERROR": "ERROR",
    
    # Admin Control ★ ĐIỀU KHIỂN CLIENT ★
    "LOCK_SCREEN": "LOCK_SCREEN",           # Khóa màn hình client
    "UNLOCK_SCREEN": "UNLOCK_SCREEN",       # Mở khóa màn hình client
    "SHUTDOWN_CLIENT": "SHUTDOWN_CLIENT",   # Tắt client
    "RESTART_CLIENT": "RESTART_CLIENT",     # Khởi động lại client
    "FORCE_LOGOUT": "FORCE_LOGOUT",         # Ép đăng xuất
    
    # Notifications
    "NOTIFICATION": "NOTIFICATION",
    "PROMOTION": "PROMOTION",
    "PRICE_UPDATE": "PRICE_UPDATE",
    "SESSION_WARNING": "SESSION_WARNING",
}

MESSAGE_TYPES = {
    "REQUEST": "REQUEST",
    "RESPONSE": "RESPONSE",
    "NOTIFICATION": "NOTIFICATION",
    "COMMAND": "COMMAND",  # ★ Lệnh điều khiển từ Server
    "HEARTBEAT": "HEARTBEAT",
}

# ============================================================
# Message Builder
# ============================================================
class MessageBuilder:
    @staticmethod
    def build_request(action: str, data: dict = None, computer_id: int = None) -> str:
        """Build request message (Client → Server)"""
        message = {
            "type": MESSAGE_TYPES["REQUEST"],
            "action": action,
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "data": data or {},
        }
        if computer_id:
            message["computer_id"] = computer_id
        return json.dumps(message)
    
    @staticmethod
    def build_response(status: str, action: str, data: Any = None, 
                       message: str = "", msg_id: str = None) -> str:
        """Build response message (Server → Client)"""
        response = {
            "type": MESSAGE_TYPES["RESPONSE"],
            "status": status,
            "action": action,
            "id": msg_id or str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "data": data,
            "message": message,
        }
        return json.dumps(response)
    
    @staticmethod
    def build_command(action: str, data: dict = None) -> str:
        """Build command message (Server → Client) ★ ĐIỀU KHIỂN ★"""
        command = {
            "type": MESSAGE_TYPES["COMMAND"],
            "action": action,
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "data": data or {},
        }
        return json.dumps(command)
    
    @staticmethod
    def build_notification(action: str, title: str, content: str, 
                          data: dict = None) -> str:
        """Build notification message"""
        notification = {
            "type": MESSAGE_TYPES["NOTIFICATION"],
            "action": action,
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "data": {
                "title": title,
                "content": content,
                **(data or {})
            }
        }
        return json.dumps(notification)
    
    @staticmethod
    def parse(raw: str) -> Optional[dict]:
        """Parse incoming message"""
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None
```

##### 2. server.py (CẬP NHẬT - Thêm gửi lệnh cho Client)

```python
# server/app/socket/server.py
import socket
import threading
import json
from typing import Dict, Optional
from client_handler import ClientHandler
from protocol import MessageBuilder, CLIENT_ACTIONS, SERVER_ACTIONS

class TCPServer:
    """TCP Server cho máy trạm kết nối"""
    
    def __init__(self, host='0.0.0.0', port=9999):
        self.host = host
        self.port = port
        self.server_socket = None
        self.clients: Dict[str, ClientHandler] = {}  # {computer_name: ClientHandler}
        self.running = False
        self._lock = threading.Lock()
    
    def start(self):
        """Khởi động server"""
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen(50)
        self.running = True
        
        print(f"[SERVER] Đang lắng nghe trên {self.host}:{self.port}")
        
        # Accept connections in thread
        accept_thread = threading.Thread(target=self._accept_loop)
        accept_thread.daemon = True
        accept_thread.start()
    
    def _accept_loop(self):
        """Vòng lặp chấp nhận kết nối"""
        while self.running:
            try:
                client_socket, address = self.server_socket.accept()
                handler = ClientHandler(client_socket, address, self)
                
                # Start handling in thread
                thread = threading.Thread(target=handler.handle)
                thread.daemon = True
                thread.start()
                
            except Exception as e:
                if self.running:
                    print(f"[SERVER] Lỗi accept: {e}")
    
    def stop(self):
        """Dừng server"""
        self.running = False
        if self.server_socket:
            self.server_socket.close()
    
    # ============================================================
    # ★ QUAN TRỌNG: GỬI LỆNH CHO CLIENT ★
    # ============================================================
    
    def send_to_client(self, computer_name: str, message: str) -> bool:
        """
        Gửi message cho một client cụ thể
        
        Args:
            computer_name: Tên máy (VD: "PC-01")
            message: JSON message string
        
        Returns:
            True nếu gửi thành công
        """
        with self._lock:
            if computer_name in self.clients:
                try:
                    self.clients[computer_name].socket.send(message.encode('utf-8'))
                    print(f"[SERVER] Đã gửi '{message[:50]}...' cho {computer_name}")
                    return True
                except Exception as e:
                    print(f"[SERVER] Lỗi gửi cho {computer_name}: {e}")
                    return False
            else:
                print(f"[SERVER] Không tìm thấy client: {computer_name}")
                return False
    
    def broadcast(self, message: str):
        """Gửi message cho tất cả clients"""
        for computer_name in list(self.clients.keys()):
            self.send_to_client(computer_name, message)
    
    def register_client(self, computer_name: str, handler: 'ClientHandler'):
        """Đăng ký client"""
        with self._lock:
            self.clients[computer_name] = handler
            print(f"[SERVER] Client đăng ký: {computer_name}")
    
    def unregister_client(self, computer_name: str):
        """Xóa client khỏi danh sách"""
        with self._lock:
            if computer_name in self.clients:
                del self.clients[computer_name]
                print(f"[SERVER] Client ngắt kết nối: {computer_name}")
    
    # ============================================================
    # ★ LỆNH ĐIỀU KHIỂN CLIENT ★
    # ============================================================
    
    def lock_computer(self, computer_name: str, reason: str = "admin_lock", 
                      message: str = "Máy đã bị khóa bởi quản trị viên") -> bool:
        """Khóa màn hình client"""
        return self.send_to_client(
            computer_name,
            MessageBuilder.build_command(
                SERVER_ACTIONS["LOCK_SCREEN"],
                {
                    "reason": reason,
                    "message": message,
                    "timeout": 0  # Không có timeout
                }
            )
        )
    
    def unlock_computer(self, computer_name: str) -> bool:
        """Mở khóa màn hình client"""
        return self.send_to_client(
            computer_name,
            MessageBuilder.build_command(
                SERVER_ACTIONS["UNLOCK_SCREEN"],
                {}
            )
        )
    
    def shutdown_client(self, computer_name: str, timeout: int = 5,
                       reason: str = "admin_shutdown") -> bool:
        """Yêu cầu client tắt ứng dụng"""
        return self.send_to_client(
            computer_name,
            MessageBuilder.build_command(
                SERVER_ACTIONS["SHUTDOWN_CLIENT"],
                {
                    "timeout": timeout,
                    "reason": reason
                }
            )
        )
    
    def restart_client(self, computer_name: str, timeout: int = 5) -> bool:
        """Yêu cầu client khởi động lại"""
        return self.send_to_client(
            computer_name,
            MessageBuilder.build_command(
                SERVER_ACTIONS["RESTART_CLIENT"],
                {"timeout": timeout}
            )
        )
    
    def force_logout(self, computer_name: str, reason: str = "") -> bool:
        """Ép client đăng xuất"""
        return self.send_to_client(
            computer_name,
            MessageBuilder.build_command(
                SERVER_ACTIONS["FORCE_LOGOUT"],
                {"reason": reason}
            )
        )
    
    def send_notification(self, computer_name: str, title: str, 
                         content: str, persistent: bool = False) -> bool:
        """Gửi thông báo cho client"""
        return self.send_to_client(
            computer_name,
            MessageBuilder.build_notification(
                SERVER_ACTIONS["NOTIFICATION"],
                title, content,
                {"persistent": persistent}
            )
        )
    
    def send_promotion(self, computer_name: str, promotion_text: str) -> bool:
        """Gửi thông báo khuyến mãi"""
        return self.send_to_client(
            computer_name,
            MessageBuilder.build_notification(
                SERVER_ACTIONS["PROMOTION"],
                "🎁 Khuyến mãi",
                promotion_text,
                {}
            )
        )
    
    def send_session_warning(self, computer_name: str, remaining_balance: float) -> bool:
        """Cảnh báo sắp hết tiền"""
        return self.send_to_client(
            computer_name,
            MessageBuilder.build_command(
                SERVER_ACTIONS["SESSION_WARNING"],
                {
                    "remaining_balance": remaining_balance,
                    "message": f"Số dư của bạn chỉ còn {remaining_balance:,.0f}đ"
                }
            )
        )
```

##### 3. client_handler.py

```python
# server/app/socket/client_handler.py
import socket
import threading
from typing import Optional
from protocol import MessageBuilder, CLIENT_ACTIONS, SERVER_ACTIONS, MESSAGE_TYPES

class ClientHandler:
    """Xử lý kết nối từ một client"""
    
    def __init__(self, client_socket: socket.socket, address, server: 'TCPServer'):
        self.socket = client_socket
        self.address = address
        self.server = server
        self.computer_name: Optional[str] = None
        self.computer_id: Optional[int] = None
        self.session_id: Optional[int] = None
        self.customer_id: Optional[int] = None
        self.is_authenticated = False
        self._running = True
    
    def handle(self):
        """Xử lý message từ client"""
        try:
            while self._running:
                data = self.socket.recv(4096).decode('utf-8')
                if not data:
                    break
                
                # Xử lý từng message (có thể nhiều message cùng lúc)
                messages = data.split('\n')
                for raw_msg in messages:
                    if raw_msg.strip():
                        self._process_message(raw_msg)
                        
        except Exception as e:
            print(f"[HANDLER] Lỗi từ {self.address}: {e}")
        finally:
            self._cleanup()
    
    def _process_message(self, raw: str):
        """Xử lý một message"""
        message = MessageBuilder.parse(raw)
        if not message:
            return
        
        msg_type = message.get('type')
        action = message.get('action')
        msg_id = message.get('id')
        data = message.get('data', {})
        
        # Xử lý đăng ký computer đầu tiên
        if action == CLIENT_ACTIONS["REGISTER_COMPUTER"]:
            self.computer_name = data.get('computer_name')
            self.computer_id = data.get('computer_id')
            self.server.register_client(self.computer_name, self)
            self._send_response("success", action, msg_id, 
                               {"status": "registered"})
            return
        
        # Xử lý heartbeat
        if action == CLIENT_ACTIONS["HEARTBEAT"]:
            self._send_response("success", action, msg_id, 
                               {"alive": True})
            return
        
        # Xử lý các action khác (chuyển sang Events)
        from events import EventHandler
        event_handler = EventHandler(self)
        
        handler_map = {
            # Auth
            CLIENT_ACTIONS["LOGIN"]: event_handler.handle_login,
            CLIENT_ACTIONS["QUICK_LOGIN"]: event_handler.handle_quick_login,
            CLIENT_ACTIONS["LOGOUT"]: event_handler.handle_logout,
            
            # Session
            CLIENT_ACTIONS["START_SESSION"]: event_handler.handle_start_session,
            CLIENT_ACTIONS["END_SESSION"]: event_handler.handle_end_session,
            
            # ★ TIỀN & THỜI GIAN ★
            CLIENT_ACTIONS["RECHARGE"]: event_handler.handle_recharge,
            CLIENT_ACTIONS["BUY_TIME"]: event_handler.handle_buy_time,
            CLIENT_ACTIONS["GET_BALANCE"]: event_handler.handle_get_balance,
            
            # ★ DỊCH VỤ ★
            CLIENT_ACTIONS["ORDER_SERVICE"]: event_handler.handle_create_order,
            CLIENT_ACTIONS["GET_MENU"]: event_handler.handle_get_menu,
            CLIENT_ACTIONS["CANCEL_ORDER"]: event_handler.handle_cancel_order,
            
            # ★ CHAT ★
            CLIENT_ACTIONS["SEND_MESSAGE"]: event_handler.handle_send_message,
            CLIENT_ACTIONS["GET_MESSAGES"]: event_handler.handle_get_messages,
        }
        
        handler = handler_map.get(action)
        if handler:
            response = handler(data)
            self._send_response(response['status'], action, msg_id, 
                              response.get('data'), response.get('message'))
        else:
            self._send_response("error", action, msg_id, None, 
                              f"Unknown action: {action}")
    
    def _send_response(self, status: str, action: str, msg_id: str,
                       data=None, message: str = ""):
        """Gửi response về client"""
        try:
            response = MessageBuilder.build_response(
                status, action, data, message, msg_id
            )
            self.socket.send(response.encode('utf-8'))
        except Exception as e:
            print(f"[HANDLER] Lỗi gửi response: {e}")
    
    def _cleanup(self):
        """Dọn dẹp khi disconnect"""
        self._running = False
        if self.computer_name:
            self.server.unregister_client(self.computer_name)
        try:
            self.socket.close()
        except:
            pass
```

##### 4. events.py (CẬP NHẬT)

```python
# server/app/socket/events.py
from typing import Optional
from server.app.services import (
    AuthService, SessionService, ComputerService, 
    ServiceOrderService, CustomerService
)
from server.app.repositories import (
    CustomerRepository, ComputerRepository, SessionRepository,
    ServiceRepository
)

class EventHandler:
    """Xử lý events từ client"""
    
    def __init__(self, client_handler):
        self.handler = client_handler
        # Lazy load services
        self._customer_repo = None
        self._computer_repo = None
        self._session_repo = None
        self._service_repo = None
    
    @property
    def customer_repo(self):
        if self._customer_repo is None:
            self._customer_repo = CustomerRepository()
        return self._customer_repo
    
    @property
    def computer_repo(self):
        if self._computer_repo is None:
            self._computer_repo = ComputerRepository()
        return self._computer_repo
    
    @property
    def session_repo(self):
        if self._session_repo is None:
            self._session_repo = SessionRepository()
        return self._session_repo
    
    @property
    def service_repo(self):
        if self._service_repo is None:
            self._service_repo = ServiceRepository()
        return self._service_repo
    
    def handle_login(self, data: dict) -> dict:
        """Xử lý đăng nhập"""
        username = data.get('username')
        password = data.get('password')
        
        customer = self.customer_repo.authenticate(username, password)
        if customer:
            self.handler.is_authenticated = True
            self.handler.customer_id = customer.makhachhang
            return {
                'status': 'success',
                'data': {
                    'customer_id': customer.makhachhang,
                    'customer_name': customer.hoten,
                    'balance': customer.sodu,
                    'customer_type': customer.loaikhach
                }
            }
        return {'status': 'error', 'message': 'Tên đăng nhập hoặc mật khẩu không đúng'}
    
    def handle_quick_login(self, data: dict) -> dict:
        """Xử lý đăng nhập nhanh bằng mã thẻ"""
        customer_id = data.get('customer_id')
        
        customer = self.customer_repo.get_by_id(customer_id)
        if customer and customer.is_active:
            self.handler.is_authenticated = True
            self.handler.customer_id = customer.makhachhang
            return {
                'status': 'success',
                'data': {
                    'customer_id': customer.makhachhang,
                    'customer_name': customer.hoten,
                    'balance': customer.sodu,
                    'customer_type': customer.loaikhach
                }
            }
        return {'status': 'error', 'message': 'Mã thẻ không hợp lệ'}
    
    def handle_logout(self, data: dict) -> dict:
        """Xử lý đăng xuất"""
        if self.handler.session_id:
            self.session_repo.end_session(self.handler.session_id)
        self.handler.is_authenticated = False
        self.handler.customer_id = None
        self.handler.session_id = None
        return {'status': 'success', 'message': 'Đăng xuất thành công'}
    
    def handle_start_session(self, data: dict) -> dict:
        """Xử lý bắt đầu phiên"""
        computer_id = data.get('computer_id', self.handler.computer_id)
        
        # Kiểm tra máy có trống không
        computer = self.computer_repo.get_by_id(computer_id)
        if not computer:
            return {'status': 'error', 'message': 'Máy không tồn tại'}
        
        if computer.trangthai != 'TRỐNG':
            return {'status': 'error', 'message': 'Máy đang được sử dụng'}
        
        # Lấy giá
        price = self.computer_repo.get_current_price(computer.loaimay)
        dongia = price.dongiagio if price else 5000
        
        # Bắt đầu phiên
        session_id = self.session_repo.start_session(
            makhachhang=self.handler.customer_id,
            mamay=computer_id,
            dongiagio=dongia
        )
        
        # Cập nhật trạng thái máy
        self.computer_repo.update_status(computer_id, 'ĐANG SỬ DỤNG')
        
        self.handler.session_id = session_id
        
        return {
            'status': 'success',
            'data': {
                'session_id': session_id,
                'computer_name': computer.tenmay,
                'price_per_hour': dongia,
                'start_time': self.session_repo.get_by_id(session_id).thoigianbatdau.isoformat()
            }
        }
    
    def handle_end_session(self, data: dict) -> dict:
        """Xử lý kết thúc phiên"""
        if not self.handler.session_id:
            return {'status': 'error', 'message': 'Không có phiên đang hoạt động'}
        
        session = self.session_repo.end_session(self.handler.session_id)
        
        # Cập nhật trạng thái máy
        if session:
            self.computer_repo.update_status(session.mamay, 'TRỐNG')
        
        self.handler.session_id = None
        
        return {
            'status': 'success',
            'data': {
                'session_id': self.handler.session_id,
                'total_time': session.tongthoigianphut if session else 0,
                'total_cost': session.thanhtien if session else 0
            }
        }
    
    def handle_order_service(self, data: dict) -> dict:
        """Xử lý đặt dịch vụ"""
        items = data.get('items', [])  # [{'madichvu': 1, 'soluong': 2}]
        
        if not items:
            return {'status': 'error', 'message': 'Danh sách món trống'}
        
        # Tính tổng tiền
        total = 0
        order_items = []
        for item in items:
            service = self.service_repo.get_by_id(item['madichvu'])
            if service:
                thanhtien = service.dongia * item['soluong']
                total += thanhtien
                order_items.append({
                    'madichvu': item['madichvu'],
                    'tendichvu': service.tendichvu,
                    'soluong': item['soluong'],
                    'dongia': service.dongia,
                    'thanhtien': thanhtien
                })
        
        return {
            'status': 'success',
            'data': {
                'order_items': order_items,
                'total': total
            }
        }
    
    def handle_get_menu(self, data: dict) -> dict:
        """Xử lý lấy danh sách dịch vụ"""
        services = self.service_repo.get_available()
        
        menu = {}
        for service in services:
            loai = service.loaidichvu
            if loai not in menu:
                menu[loai] = []
            menu[loai].append({
                'madichvu': service.madichvu,
                'tendichvu': service.tendichvu,
                'dongia': service.dongia,
                'soluongton': service.soluongton
            })
        
        return {
            'status': 'success',
            'data': {'menu': menu}
        }
    
    # ============================================================
    # ★ XỬ LÝ NẠP TIỀN ★
    # ============================================================
    
    def handle_recharge(self, data: dict) -> dict:
        """
        Xử lý nạp tiền
        Client gửi: {amount: 100000}
        """
        amount = data.get('amount', 0)
        
        if amount <= 0:
            return {'status': 'error', 'message': 'Số tiền nạp phải lớn hơn 0'}
        
        if not self.handler.customer_id:
            return {'status': 'error', 'message': 'Chưa đăng nhập'}
        
        # Lấy thông tin khách hàng
        customer = self.customer_repo.get_by_id(self.handler.customer_id)
        if not customer:
            return {'status': 'error', 'message': 'Không tìm thấy khách hàng'}
        
        # Nạp tiền (cập nhật số dư)
        new_balance = self.customer_repo.add_balance(self.handler.customer_id, amount)
        
        # Ghi log giao dịch
        self._log_transaction('NAPTIEN', amount, f"Nạp tiền tại máy {self.handler.computer_name}")
        
        return {
            'status': 'success',
            'message': f'Nạp tiền thành công {amount:,.0f}đ',
            'data': {
                'old_balance': customer.sodu,
                'amount': amount,
                'new_balance': new_balance
            }
        }
    
    # ============================================================
    # ★ XỬ LÝ MUA THÊM GIỜ ★
    # ============================================================
    
    def handle_buy_time(self, data: dict) -> dict:
        """
        Xử lý mua thêm giờ chơi
        Client gửi: {minutes: 60} hoặc {hours: 1}
        """
        minutes = data.get('minutes', 0)
        hours = data.get('hours', 0)
        
        # Tính tổng phút
        total_minutes = minutes + (hours * 60)
        
        if total_minutes <= 0:
            return {'status': 'error', 'message': 'Thời gian phải lớn hơn 0'}
        
        if not self.handler.customer_id:
            return {'status': 'error', 'message': 'Chưa đăng nhập'}
        
        if not self.handler.session_id:
            return {'status': 'error', 'message': 'Không có phiên đang hoạt động'}
        
        # Lấy thông tin phiên và giá
        session = self.session_repo.get_by_id(self.handler.session_id)
        if not session:
            return {'status': 'error', 'message': 'Không tìm thấy phiên'}
        
        # Tính tiền
        price_per_minute = session.dongiagio / 60
        amount = int(total_minutes * price_per_minute)
        
        # Kiểm tra số dư
        customer = self.customer_repo.get_by_id(self.handler.customer_id)
        if customer.sodu < amount:
            return {
                'status': 'error',
                'message': f'Số dư không đủ. Cần {amount:,.0f}đ, có {customer.sodu:,.0f}đ'
            }
        
        # Trừ tiền
        new_balance = self.customer_repo.deduct_balance(self.handler.customer_id, amount)
        
        # Cộng thêm thời gian vào phiên (kéo dài thời gian kết thúc)
        self.session_repo.extend_session(self.handler.session_id, total_minutes)
        
        # Ghi log
        self._log_transaction('MUA_GIO', amount, f"Mua thêm {total_minutes} phút")
        
        # Lấy thông tin phiên mới
        session = self.session_repo.get_by_id(self.handler.session_id)
        
        return {
            'status': 'success',
            'message': f'Mua thêm {total_minutes} phút thành công',
            'data': {
                'minutes_added': total_minutes,
                'amount': amount,
                'new_balance': new_balance,
                'session_end': session.thoigianketthuc.isoformat() if session.thoigianketthuc else None
            }
        }
    
    # ============================================================
    # ★ XỬ LÝ CHAT ★
    # ============================================================
    
    def handle_send_message(self, data: dict) -> dict:
        """
        Xử lý gửi tin nhắn từ Client
        Client gửi: {message: "Cần hỗ trợ", type: "help"}
        """
        message_text = data.get('message', '')
        
        if not message_text.strip():
            return {'status': 'error', 'message': 'Tin nhắn trống'}
        
        if not self.handler.customer_id:
            return {'status': 'error', 'message': 'Chưa đăng nhập'}
        
        # Lưu tin nhắn vào database
        from datetime import datetime
        message_data = {
            'makhachhang': self.handler.customer_id,
            'mamay': self.handler.computer_id,
            'noidung': message_text,
            'loai': data.get('type', 'help'),  # 'help', 'order', 'complaint'
            'thoigian': datetime.now(),
            'dadoc': False
        }
        
        # Lưu vào database
        message_id = self._save_message(message_data)
        
        # Gửi notification cho admin (hiển thị trên Dashboard)
        if self.server:
            self.server.broadcast_notification(
                title=f"📨 Tin nhắn từ {self.handler.computer_name}",
                content=message_text,
                priority='normal'
            )
        
        return {
            'status': 'success',
            'message': 'Đã gửi tin nhắn',
            'data': {
                'message_id': message_id,
                'sent_at': datetime.now().isoformat()
            }
        }
    
    def handle_get_messages(self, data: dict) -> dict:
        """
        Xử lý lấy tin nhắn
        Client gửi: {} hoặc {last_id: 123}
        """
        last_id = data.get('last_id', 0)
        
        # Lấy tin nhắn mới từ last_id
        messages = self._get_new_messages(last_id)
        
        return {
            'status': 'success',
            'data': {
                'messages': messages,
                'count': len(messages)
            }
        }
    
    # ============================================================
    # ★ XỬ LÝ ĐẶT ĐỒ ĂN ★
    # ============================================================
    
    def handle_create_order(self, data: dict) -> dict:
        """
        Xử lý tạo đơn dịch vụ
        Client gửi: {items: [{madichvu: 1, soluong: 2}], note: "Ít đường"}
        """
        items = data.get('items', [])
        note = data.get('note', '')
        
        if not items:
            return {'status': 'error', 'message': 'Danh sách món trống'}
        
        if not self.handler.customer_id:
            return {'status': 'error', 'message': 'Chưa đăng nhập'}
        
        # Kiểm tra số dư
        customer = self.customer_repo.get_by_id(self.handler.customer_id)
        if not customer:
            return {'status': 'error', 'message': 'Không tìm thấy khách hàng'}
        
        # Tính tổng tiền và kiểm tra tồn kho
        total = 0
        order_items = []
        for item in items:
            service = self.service_repo.get_by_id(item['madichvu'])
            if not service:
                return {'status': 'error', 'message': f'Không tìm thấy dịch vụ ID {item["madichvu"]}'}
            
            if service.soluongton < item['soluong']:
                return {
                    'status': 'error',
                    'message': f'{service.tendichvu} chỉ còn {service.soluongton} cái'
                }
            
            thanhtien = service.dongia * item['soluong']
            total += thanhtien
            order_items.append({
                'madichvu': service.madichvu,
                'tendichvu': service.tendichvu,
                'soluong': item['soluong'],
                'dongia': service.dongia,
                'thanhtien': thanhtien
            })
        
        # Kiểm tra số dư
        if customer.sodu < total:
            return {
                'status': 'error',
                'message': f'Số dư không đủ. Cần {total:,.0f}đ, có {customer.sodu:,.0f}đ'
            }
        
        # Tạo đơn hàng trong database
        from datetime import datetime
        order_id = self._create_service_order(
            customer_id=self.handler.customer_id,
            computer_id=self.handler.computer_id,
            items=order_items,
            note=note,
            total=total
        )
        
        # Trừ tiền
        new_balance = self.customer_repo.deduct_balance(self.handler.customer_id, total)
        
        # Gửi notification cho nhân viên
        if self.server:
            item_names = ', '.join([f"{i['soluong']}x {i['tendichvu']}" for i in order_items])
            self.server.broadcast_notification(
                title=f"🛒 Đơn mới từ {self.handler.computer_name}",
                content=item_names,
                priority='high'
            )
        
        return {
            'status': 'success',
            'message': 'Đặt hàng thành công',
            'data': {
                'order_id': order_id,
                'items': order_items,
                'total': total,
                'new_balance': new_balance
            }
        }
    
    def handle_cancel_order(self, data: dict) -> dict:
        """
        Xử lý hủy đơn hàng
        Client gửi: {order_id: 123}
        """
        order_id = data.get('order_id')
        
        if not order_id:
            return {'status': 'error', 'message': 'Thiếu mã đơn'}
        
        # Kiểm tra đơn hàng có thuộc về khách hàng này không
        order = self._get_order(order_id)
        if not order:
            return {'status': 'error', 'message': 'Không tìm thấy đơn hàng'}
        
        if order.makhachhang != self.handler.customer_id:
            return {'status': 'error', 'message': 'Không có quyền hủy đơn này'}
        
        # Kiểm tra trạng thái đơn (chỉ hủy được đơn chờ xử lý)
        if order.trangthai not in ['CHỜ XỬ LÝ', 'ĐANG CHUẨN BỊ']:
            return {'status': 'error', 'message': 'Đơn hàng không thể hủy'}
        
        # Hủy đơn và hoàn tiền
        refund_amount = self._cancel_order(order_id)
        
        if refund_amount > 0:
            self.customer_repo.add_balance(self.handler.customer_id, refund_amount)
        
        return {
            'status': 'success',
            'message': f'Hủy đơn thành công, đã hoàn {refund_amount:,.0f}đ',
            'data': {
                'refund_amount': refund_amount,
                'new_balance': self.customer_repo.get_by_id(self.handler.customer_id).sodu
            }
        }
    
    # ============================================================
    # HELPER METHODS
    # ============================================================
    
    def _log_transaction(self, loai: str, sotien: float, ghichu: str):
        """Ghi log giao dịch"""
        from datetime import datetime
        # Lưu vào bảng log hoặc lichsugiaodich
        print(f"[LOG] {loai}: {sotien}đ - {ghichu}")
    
    def _save_message(self, message_data: dict) -> int:
        """Lưu tin nhắn vào database"""
        # TODO: Implement database save
        return 1  # Return message ID
    
    def _get_new_messages(self, last_id: int) -> list:
        """Lấy tin nhắn mới"""
        # TODO: Implement database query
        return []
    
    def _create_service_order(self, customer_id: int, computer_id: int,
                             items: list, note: str, total: float) -> int:
        """Tạo đơn dịch vụ trong database"""
        # TODO: Implement database insert
        return 1  # Return order ID
    
    def _get_order(self, order_id: int):
        """Lấy thông tin đơn hàng"""
        # TODO: Implement database query
        return None
    
    def _cancel_order(self, order_id: int) -> float:
        """Hủy đơn hàng, trả về số tiền hoàn"""
        # TODO: Implement database update
        return 0.0
```

#### B. Computer Controller (`server/app/controllers/computer_controller.py`)
### ★ CÓ KHÓA MÁY VÀ TẮT MÁY ★

```python
# server/app/controllers/computer_controller.py
from typing import List, Optional
from server.app.repositories import ComputerRepository, SessionRepository
from server.app.socket.server import TCPServer
from protocol import SERVER_ACTIONS, MessageBuilder

class ComputerController:
    """Xử lý máy trạm - BAO GỒM ĐIỀU KHIỂN CLIENT"""
    
    def __init__(self):
        self.computer_repo = ComputerRepository()
        self.session_repo = SessionRepository()
        self.socket_server: Optional[TCPServer] = None
    
    def set_socket_server(self, server: TCPServer):
        """Set socket server để gửi lệnh cho client"""
        self.socket_server = server
    
    def get_all_computers(self) -> List:
        """Lấy tất cả máy"""
        return self.computer_repo.get_all()
    
    def get_computer_by_id(self, computer_id: int):
        """Lấy máy theo ID"""
        return self.computer_repo.get_by_id(computer_id)
    
    def get_available_computers(self) -> List:
        """Lấy danh sách máy trống"""
        return self.computer_repo.get_available()
    
    # ============================================================
    # ★ ĐIỀU KHIỂN CLIENT ★
    # ============================================================
    
    def lock_computer(self, computer_id: int, reason: str = "admin_lock",
                      message: str = "Máy đã bị khóa bởi quản trị viên") -> dict:
        """
        Khóa máy - Gửi lệnh LOCK_SCREEN cho client
        
        Args:
            computer_id: Mã máy cần khóa
            reason: Lý do khóa
            message: Thông báo hiển thị trên client
        
        Returns:
            Kết quả thao tác
        """
        computer = self.computer_repo.get_by_id(computer_id)
        if not computer:
            return self._error_response("Máy không tồn tại")
        
        # Kiểm tra phiên đang chạy
        session = self.session_repo.get_active_session_by_computer(computer_id)
        
        # Cập nhật trạng thái máy trong database
        self.computer_repo.update_status(computer_id, 'KHÓA')
        
        # Gửi lệnh cho client
        if self.socket_server:
            success = self.socket_server.lock_computer(
                computer_name=computer.tenmay,
                reason=reason,
                message=message
            )
            if success:
                return self._success_response(
                    data={'computer_id': computer_id, 'sent': True},
                    message=f"Đã gửi lệnh khóa cho {computer.tenmay}"
                )
            else:
                return self._success_response(
                    data={'computer_id': computer_id, 'sent': False},
                    message=f"Không thể gửi lệnh cho {computer.tenmay} (client offline)"
                )
        
        return self._success_response(message="Đã khóa máy")
    
    def unlock_computer(self, computer_id: int) -> dict:
        """
        Mở khóa máy - Gửi lệnh UNLOCK_SCREEN cho client
        
        Args:
            computer_id: Mã máy cần mở khóa
        
        Returns:
            Kết quả thao tác
        """
        computer = self.computer_repo.get_by_id(computer_id)
        if not computer:
            return self._error_response("Máy không tồn tại")
        
        # Cập nhật trạng thái máy trong database
        self.computer_repo.update_status(computer_id, 'TRỐNG')
        
        # Gửi lệnh cho client
        if self.socket_server:
            success = self.socket_server.unlock_computer(computer_name=computer.tenmay)
            if success:
                return self._success_response(
                    message=f"Đã gửi lệnh mở khóa cho {computer.tenmay}"
                )
            else:
                return self._success_response(
                    message=f"Không thể gửi lệnh cho {computer.tenmay}"
                )
        
        return self._success_response(message="Đã mở khóa máy")
    
    def shutdown_computer(self, computer_id: int, timeout: int = 5,
                         reason: str = "admin_shutdown") -> dict:
        """
        Tắt máy client - Gửi lệnh SHUTDOWN_CLIENT cho client
        
        Args:
            computer_id: Mã máy cần tắt
            timeout: Thời gian chờ trước khi tắt (giây)
            reason: Lý do tắt máy
        
        Returns:
            Kết quả thao tác
        """
        computer = self.computer_repo.get_by_id(computer_id)
        if not computer:
            return self._error_response("Máy không tồn tại")
        
        # Kiểm tra phiên đang chạy
        session = self.session_repo.get_active_session_by_computer(computer_id)
        if session:
            # Kết thúc phiên trước
            self.session_repo.end_session(session.maphien)
        
        # Cập nhật trạng thái máy
        self.computer_repo.update_status(computer_id, 'TRỐNG')
        
        # Gửi lệnh tắt cho client
        if self.socket_server:
            success = self.socket_server.shutdown_client(
                computer_name=computer.tenmay,
                timeout=timeout,
                reason=reason
            )
            if success:
                return self._success_response(
                    message=f"Đã gửi lệnh tắt máy {computer.tenmay}"
                )
            else:
                return self._error_response(f"Không thể gửi lệnh cho {computer.tenmay}")
        
        return self._success_response(message="Đã tắt máy")
    
    def restart_computer(self, computer_id: int, timeout: int = 5) -> dict:
        """
        Khởi động lại máy client
        
        Args:
            computer_id: Mã máy cần restart
            timeout: Thời gian chờ (giây)
        
        Returns:
            Kết quả thao tác
        """
        computer = self.computer_repo.get_by_id(computer_id)
        if not computer:
            return self._error_response("Máy không tồn tại")
        
        if self.socket_server:
            success = self.socket_server.restart_client(
                computer_name=computer.tenmay,
                timeout=timeout
            )
            if success:
                return self._success_response(
                    message=f"Đã gửi lệnh khởi động lại cho {computer.tenmay}"
                )
        
        return self._error_response("Không thể gửi lệnh")
    
    def force_logout_computer(self, computer_id: int, 
                              reason: str = "admin_force_logout") -> dict:
        """
        Ép đăng xuất client
        
        Args:
            computer_id: Mã máy cần ép đăng xuất
            reason: Lý do
        
        Returns:
            Kết quả thao tác
        """
        computer = self.computer_repo.get_by_id(computer_id)
        if not computer:
            return self._error_response("Máy không tồn tại")
        
        # Kết thúc phiên nếu có
        session = self.session_repo.get_active_session_by_computer(computer_id)
        if session:
            self.session_repo.end_session(session.maphien)
            self.computer_repo.update_status(computer_id, 'TRỐNG')
        
        # Gửi lệnh cho client
        if self.socket_server:
            success = self.socket_server.force_logout(
                computer_name=computer.tenmay,
                reason=reason
            )
            if success:
                return self._success_response(
                    message=f"Đã gửi lệnh đăng xuất cho {computer.tenmay}"
                )
        
        return self._error_response("Không thể gửi lệnh")
    
    def send_notification(self, computer_id: int, title: str, 
                         content: str) -> dict:
        """Gửi thông báo cho client"""
        computer = self.computer_repo.get_by_id(computer_id)
        if not computer:
            return self._error_response("Máy không tồn tại")
        
        if self.socket_server:
            success = self.socket_server.send_notification(
                computer_name=computer.tenmay,
                title=title,
                content=content
            )
            if success:
                return self._success_response(message="Đã gửi thông báo")
        
        return self._error_response("Không thể gửi thông báo")
    
    def send_promotion_to_all(self, promotion_text: str) -> dict:
        """Gửi khuyến mãi cho tất cả client"""
        if self.socket_server:
            count = len(self.socket_server.clients)
            self.socket_server.broadcast(
                MessageBuilder.build_notification(
                    SERVER_ACTIONS["PROMOTION"],
                    "🎁 Khuyến mãi đặc biệt!",
                    promotion_text,
                    {}
                )
            )
            return self._success_response(
                message=f"Đã gửi khuyến mãi cho {count} máy"
            )
        
        return self._error_response("Socket server chưa khởi động")
    
    # ============================================================
    # Các method cơ bản
    # ============================================================
    
    def set_maintenance(self, computer_id: int) -> dict:
        """Đặt máy vào chế độ bảo trì"""
        self.computer_repo.update_status(computer_id, 'BẢO TRÌ')
        return self._success_response(message="Đã đặt máy vào bảo trì")
    
    def update_computer(self, computer_id: int, data: dict) -> dict:
        """Cập nhật thông tin máy"""
        # Implementation
        return self._success_response(message="Đã cập nhật máy")
    
    def get_computer_status_summary(self) -> dict:
        """Lấy tổng quan trạng thái các máy"""
        total = len(self.computer_repo.get_all())
        available = len(self.computer_repo.get_available())
        in_use = self.session_repo.count_active()
        maintenance = len([c for c in self.computer_repo.get_all() 
                          if c.trangthai == 'BẢO TRÌ'])
        locked = len([c for c in self.computer_repo.get_all() 
                     if c.trangthai == 'KHÓA'])
        
        return self._success_response(data={
            'total': total,
            'available': available,
            'in_use': in_use,
            'maintenance': maintenance,
            'locked': locked
        })
    
    def _success_response(self, data=None, message="Thành công"):
        return {"status": "success", "data": data, "message": message}
    
    def _error_response(self, message):
        return {"status": "error", "message": message}
```

---

## ISSUE 2: Client Socket & Services (Thành viên 2)
### Xử lý các lệnh từ Server

#### A. Client Socket (`client/app/socket/`)

##### 1. client.py (CẬP NHẬT - Xử lý SERVER_ACTIONS)

```python
# client/app/socket/client.py
import socket
import threading
import time
import json
from typing import Optional, Callable, Dict
from connection import ConnectionManager, ConnectionState
from protocol import MessageBuilder, CLIENT_ACTIONS, SERVER_ACTIONS, MESSAGE_TYPES

class TCPClient:
    """TCP Client cho máy trạm - XỬ LÝ LỆNH TỪ SERVER"""
    
    def __init__(self, host='localhost', port=9999):
        self.host = host
        self.port = port
        self.connection = ConnectionManager(host, port)
        self.running = False
        self.heartbeat_thread = None
        self.receive_thread = None
        
        # Computer info
        self.computer_id = 1
        self.computer_name = "PC-01"
        
        # Session info
        self.session_id = None
        self.customer_id = None
        
        # ============================================================
        # ★ CALLBACKS ĐỂ UI XỬ LÝ ★
        # ============================================================
        self.on_lock_screen_requested: Optional[Callable] = None
        self.on_unlock_screen_requested: Optional[Callable] = None
        self.on_shutdown_requested: Optional[Callable] = None
        self.on_restart_requested: Optional[Callable] = None
        self.on_force_logout_requested: Optional[Callable] = None
        self.on_notification_received: Optional[Callable] = None
        self.on_promotion_received: Optional[Callable] = None
        self.on_session_warning: Optional[Callable] = None
        # ★ CALLBACKS MỚI ★
        self.on_new_message: Optional[Callable] = None  # Tin nhắn mới từ admin
        self.on_order_delivered: Optional[Callable] = None  # Đơn hàng đã giao
        self.on_balance_update: Optional[Callable] = None  # Số dư thay đổi
    
    def connect(self) -> bool:
        """Kết nối tới server"""
        if self.connection.connect():
            self.running = True
            
            # Đăng ký computer với server
            self._send(MessageBuilder.build_request(
                CLIENT_ACTIONS["REGISTER_COMPUTER"],
                {
                    'computer_id': self.computer_id,
                    'computer_name': self.computer_name
                }
            ))
            
            # Bắt đầu nhận message
            self.receive_thread = threading.Thread(target=self._receive_loop)
            self.receive_thread.daemon = True
            self.receive_thread.start()
            
            # Bắt đầu heartbeat
            self.start_heartbeat()
            
            return True
        return False
    
    def disconnect(self):
        """Ngắt kết nối"""
        self.running = False
        self.stop_heartbeat()
        self.connection.disconnect()
    
    def _receive_loop(self):
        """Vòng lặp nhận message"""
        buffer = ""
        while self.running:
            data = self.connection.receive()
            if not data:
                time.sleep(0.1)
                continue
            
            buffer += data
            
            # Xử lý từng message (phân tách bằng \n)
            while '\n' in buffer:
                message_str, buffer = buffer.split('\n', 1)
                if message_str.strip():
                    self._process_message(message_str)
    
    def _process_message(self, raw: str):
        """Xử lý message từ server"""
        message = MessageBuilder.parse(raw)
        if not message:
            return
        
        msg_type = message.get('type')
        action = message.get('action')
        data = message.get('data', {})
        
        # ============================================================
        # ★ XỬ LÝ LỆNH TỪ SERVER ★
        # ============================================================
        
        if action == SERVER_ACTIONS["LOCK_SCREEN"]:
            self._handle_lock_screen(data)
            return
        
        elif action == SERVER_ACTIONS["UNLOCK_SCREEN"]:
            self._handle_unlock_screen(data)
            return
        
        elif action == SERVER_ACTIONS["SHUTDOWN_CLIENT"]:
            self._handle_shutdown(data)
            return
        
        elif action == SERVER_ACTIONS["RESTART_CLIENT"]:
            self._handle_restart(data)
            return
        
        elif action == SERVER_ACTIONS["FORCE_LOGOUT"]:
            self._handle_force_logout(data)
            return
        
        elif action == SERVER_ACTIONS["NOTIFICATION"]:
            self._handle_notification(data)
            return
        
        elif action == SERVER_ACTIONS["PROMOTION"]:
            self._handle_promotion(data)
            return
        
        elif action == SERVER_ACTIONS["SESSION_WARNING"]:
            self._handle_session_warning(data)
            return
        
        # ★ XỬ LÝ MESSAGE TỪ SERVER (CHAT) ★
        elif action == SERVER_ACTIONS["NEW_MESSAGE"]:
            self._handle_new_message(data)
            return
        
        # ★ XỬ LÝ ĐƠN HÀNG ĐÃ GIAO ★
        elif action == SERVER_ACTIONS["ORDER_DELIVERED"]:
            self._handle_order_delivered(data)
            return
        
        # ★ XỬ LÝ CẬP NHẬT SỐ DƯ ★
        elif action == SERVER_ACTIONS["BALANCE_UPDATE"]:
            self._handle_balance_update(data)
            return
        
        # ============================================================
        # XỬ LÝ RESPONSES (Luồng 2)
        # ============================================================
        elif msg_type == MESSAGE_TYPES["RESPONSE"]:
            self._handle_response(action, message)
    
    # ============================================================
    # ★ XỬ LÝ LỆNH ĐIỀU KHIỂN TỪ SERVER ★
    # ============================================================
    
    def _handle_lock_screen(self, data: dict):
        """Xử lý lệnh khóa màn hình"""
        reason = data.get('reason', 'admin_lock')
        message = data.get('message', 'Máy đã bị khóa')
        
        print(f"[CLIENT] Nhận lệnh khóa màn hình: {reason} - {message}")
        
        # Gọi callback để UI xử lý
        if self.on_lock_screen_requested:
            self.on_lock_screen_requested(reason, message)
    
    def _handle_unlock_screen(self, data: dict):
        """Xử lý lệnh mở khóa màn hình"""
        print("[CLIENT] Nhận lệnh mở khóa màn hình")
        
        if self.on_unlock_screen_requested:
            self.on_unlock_screen_requested()
    
    def _handle_shutdown(self, data: dict):
        """Xử lý lệnh tắt máy"""
        timeout = data.get('timeout', 5)
        reason = data.get('reason', 'admin_shutdown')
        
        print(f"[CLIENT] Nhận lệnh tắt máy: timeout={timeout}s, reason={reason}")
        
        # Gọi callback để UI xử lý
        if self.on_shutdown_requested:
            self.on_shutdown_requested(timeout, reason)
        else:
            # Default: tự tắt sau timeout
            def delayed_shutdown():
                time.sleep(timeout)
                self._perform_shutdown()
            threading.Thread(target=delayed_shutdown, daemon=True).start()
    
    def _handle_restart(self, data: dict):
        """Xử lý lệnh khởi động lại"""
        timeout = data.get('timeout', 5)
        
        print(f"[CLIENT] Nhận lệnh khởi động lại: timeout={timeout}s")
        
        if self.on_restart_requested:
            self.on_restart_requested(timeout)
    
    def _handle_force_logout(self, data: dict):
        """Xử lý lệnh ép đăng xuất"""
        reason = data.get('reason', '')
        
        print(f"[CLIENT] Nhận lệnh ép đăng xuất: {reason}")
        
        # Reset session
        self.session_id = None
        self.customer_id = None
        
        if self.on_force_logout_requested:
            self.on_force_logout_requested(reason)
    
    def _handle_notification(self, data: dict):
        """Xử lý thông báo"""
        title = data.get('title', 'Thông báo')
        content = data.get('content', '')
        
        print(f"[CLIENT] Thông báo: {title} - {content}")
        
        if self.on_notification_received:
            self.on_notification_received(title, content)
    
    def _handle_promotion(self, data: dict):
        """Xử lý thông báo khuyến mãi"""
        title = data.get('title', 'Khuyến mãi')
        content = data.get('content', '')
        
        print(f"[CLIENT] Khuyến mãi: {title} - {content}")
        
        if self.on_promotion_received:
            self.on_promotion_received(title, content)
    
    def _handle_session_warning(self, data: dict):
        """Xử lý cảnh báo sắp hết tiền"""
        remaining = data.get('remaining_balance', 0)
        message = data.get('message', '')
        
        print(f"[CLIENT] Cảnh báo: {message}")
        
        if self.on_session_warning:
            self.on_session_warning(remaining, message)
    
    # ============================================================
    # ★ XỬ LÝ TIN NHẮN TỪ SERVER (CHAT) ★
    # ============================================================
    
    def _handle_new_message(self, data: dict):
        """Xử lý tin nhắn mới từ admin"""
        message_id = data.get('id')
        sender = data.get('sender', 'Admin')
        content = data.get('content', '')
        timestamp = data.get('timestamp')
        
        print(f"[CLIENT] Tin nhắn mới từ {sender}: {content}")
        
        if self.on_new_message:
            self.on_new_message(message_id, sender, content, timestamp)
    
    def _handle_order_delivered(self, data: dict):
        """Xử lý thông báo đơn hàng đã giao"""
        order_id = data.get('order_id')
        items = data.get('items', [])
        
        print(f"[CLIENT] Đơn hàng #{order_id} đã được giao")
        
        if self.on_order_delivered:
            self.on_order_delivered(order_id, items)
    
    def _handle_balance_update(self, data: dict):
        """Xử lý cập nhật số dư"""
        old_balance = data.get('old_balance', 0)
        new_balance = data.get('new_balance', 0)
        change = data.get('change', 0)
        
        print(f"[CLIENT] Số dư: {old_balance:,.0f} → {new_balance:,.0f} ({change:+,.0f})")
        
        if self.on_balance_update:
            self.on_balance_update(old_balance, new_balance, change)
    
    def _perform_shutdown(self):
        """Thực hiện tắt máy"""
        print("[CLIENT] Thực hiện tắt ứng dụng...")
        
        # Lưu trạng thái
        self._save_state_before_shutdown()
        
        # Gửi thông báo về server
        try:
            self._send(MessageBuilder.build_request(
                "CLIENT_SHUTDOWN_ACK",
                {'computer': self.computer_name, 'reason': 'shutdown'}
            ))
        except:
            pass
        
        # Đóng kết nối
        self.disconnect()
        
        # Tắt ứng dụng
        import sys
        sys.exit(0)
    
    def _save_state_before_shutdown(self):
        """Lưu trạng thái trước khi tắt"""
        import json
        from datetime import datetime
        
        state = {
            'computer': self.computer_name,
            'session_id': self.session_id,
            'customer_id': self.customer_id,
            'timestamp': datetime.now().isoformat(),
            'status': 'shutdown'
        }
        
        try:
            with open('client_state.json', 'w') as f:
                json.dump(state, f, indent=2)
        except:
            pass
    
    # ============================================================
    # XỬ LÝ RESPONSES
    # ============================================================
    
    def _handle_response(self, action: str, message: dict):
        """Xử lý response từ server"""
        # Lưu response để các method gọi có thể đợi
        response_key = f"{action}_response"
        self._last_response = message
    
    def _send(self, message: str) -> bool:
        """Gửi message cho server"""
        return self.connection.send(message)
    
    # ============================================================
    # CÁC METHOD GỌI TỪ UI
    # ============================================================
    
    def login(self, username: str, password: str) -> dict:
        """Đăng nhập"""
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["LOGIN"],
            {'username': username, 'password': password},
            self.computer_id
        )
        self._send(msg)
        # Đợi response (sẽ cải thiện với asyncio)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    def logout(self) -> dict:
        """Đăng xuất"""
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["LOGOUT"],
            {},
            self.computer_id
        )
        self._send(msg)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    def start_session(self) -> dict:
        """Bắt đầu phiên chơi"""
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["START_SESSION"],
            {'computer_id': self.computer_id},
            self.computer_id
        )
        self._send(msg)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    def end_session(self) -> dict:
        """Kết thúc phiên chơi"""
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["END_SESSION"],
            {},
            self.computer_id
        )
        self._send(msg)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    def order_service(self, items: list) -> dict:
        """Đặt dịch vụ"""
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["ORDER_SERVICE"],
            {'items': items},
            self.computer_id
        )
        self._send(msg)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    # ============================================================
    # ★ CÁC METHOD MỚI ★
    # ============================================================
    
    def recharge(self, amount: int) -> dict:
        """
        Nạp tiền
        Args:
            amount: Số tiền nạp (VNĐ)
        """
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["RECHARGE"],
            {'amount': amount},
            self.computer_id
        )
        self._send(msg)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    def buy_time(self, minutes: int) -> dict:
        """
        Mua thêm giờ
        Args:
            minutes: Số phút muốn mua thêm
        """
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["BUY_TIME"],
            {'minutes': minutes},
            self.computer_id
        )
        self._send(msg)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    def get_balance(self) -> dict:
        """Lấy số dư hiện tại"""
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["GET_BALANCE"],
            {},
            self.computer_id
        )
        self._send(msg)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    def send_message(self, text: str, msg_type: str = "help") -> dict:
        """
        Gửi tin nhắn cho admin
        Args:
            text: Nội dung tin nhắn
            msg_type: Loại ('help', 'order', 'complaint')
        """
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["SEND_MESSAGE"],
            {'message': text, 'type': msg_type},
            self.computer_id
        )
        self._send(msg)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    def get_messages(self, last_id: int = 0) -> dict:
        """
        Lấy tin nhắn mới
        Args:
            last_id: ID của tin nhắn cuối cùng đã nhận
        """
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["GET_MESSAGES"],
            {'last_id': last_id},
            self.computer_id
        )
        self._send(msg)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    def create_order(self, items: list, note: str = "") -> dict:
        """
        Tạo đơn dịch vụ
        Args:
            items: [{madichvu: 1, soluong: 2}, ...]
            note: Ghi chú
        """
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["ORDER_SERVICE"],
            {'items': items, 'note': note},
            self.computer_id
        )
        self._send(msg)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    def cancel_order(self, order_id: int) -> dict:
        """
        Hủy đơn hàng
        Args:
            order_id: Mã đơn hàng
        """
        msg = MessageBuilder.build_request(
            CLIENT_ACTIONS["CANCEL_ORDER"],
            {'order_id': order_id},
            self.computer_id
        )
        self._send(msg)
        time.sleep(0.5)
        return getattr(self, '_last_response', {'status': 'error', 'message': 'Timeout'})
    
    # ============================================================
    
    def start_heartbeat(self):
        """Bắt đầu heartbeat"""
        def heartbeat_loop():
            while self.running:
                self._send(MessageBuilder.build_request(
                    CLIENT_ACTIONS["HEARTBEAT"],
                    {'timestamp': time.time()}
                ))
                time.sleep(30)  # 30 giây
        
        self.heartbeat_thread = threading.Thread(target=heartbeat_loop)
        self.heartbeat_thread.daemon = True
        self.heartbeat_thread.start()
    
    def stop_heartbeat(self):
        """Dừng heartbeat"""
        self.running = False
```

---

## ISSUE 3: Client PyQt6 Views (Thành viên 3)

### Xử lý các lệnh từ Server

#### A. App Controller (`client/app/controllers/app_controller.py`)
### ★ CÓ XỬ LÝ KHÓA/TẮT MÁY TỪ SERVER ★

```python
# client/app/controllers/app_controller.py
from PyQt6.QtCore import QObject, pyqtSignal
from client.app.socket import TCPClient
from client.app.services import AuthService, SessionService, OrderService
from client.app.models import ClientState

class AppController(QObject):
    """
    Main controller điều phối mọi thứ
    ★ XỬ LÝ LỆNH TỪ SERVER (Khóa/Tắt máy) ★
    """
    
    # Signals cho UI
    lock_screen_requested = pyqtSignal(str, str)  # reason, message
    unlock_screen_requested = pyqtSignal()
    shutdown_requested = pyqtSignal(int, str)  # timeout, reason
    force_logout_requested = pyqtSignal(str)  # reason
    notification_received = pyqtSignal(str, str)  # title, content
    promotion_received = pyqtSignal(str, str)  # title, content
    session_warning = pyqtSignal(float, str)  # balance, message
    # ★ SIGNALS MỚI ★
    new_message_received = pyqtSignal(str, str, str)  # sender, content, timestamp
    order_delivered = pyqtSignal(int, list)  # order_id, items
    balance_updated = pyqtSignal(float, float, float)  # old, new, change
    recharge_success = pyqtSignal(float, float)  # amount, new_balance
    buy_time_success = pyqtSignal(int, float)  # minutes, new_balance
    
    def __init__(self, server_host='localhost', server_port=9999, computer_id=1):
        super().__init__()
        
        # State
        self.state = ClientState.get_instance()
        self.state.computer_id = computer_id
        self.state.computer_name = f"PC-{computer_id:02d}"
        
        # Socket
        self.client = TCPClient(server_host, server_port)
        self.client.computer_id = computer_id
        self.client.computer_name = self.state.computer_name
        
        # ★ ĐĂNG KÝ CALLBACKS ĐỂ XỬ LÝ LỆNH TỪ SERVER ★
        self._setup_server_command_callbacks()
        
        # Services
        self.auth_service = AuthService(self.client)
        self.session_service = SessionService(self.client)
        self.order_service = OrderService(self.client)
    
    def _setup_server_command_callbacks(self):
        """Đăng ký callbacks để xử lý lệnh từ Server"""
        self.client.on_lock_screen_requested = self._on_server_lock_screen
        self.client.on_unlock_screen_requested = self._on_server_unlock_screen
        self.client.on_shutdown_requested = self._on_server_shutdown
        self.client.on_restart_requested = self._on_server_restart
        self.client.on_force_logout_requested = self._on_server_force_logout
        self.client.on_notification_received = self._on_server_notification
        self.client.on_promotion_received = self._on_server_promotion
        self.client.on_session_warning = self._on_server_session_warning
        # ★ CALLBACKS MỚI ★
        self._setup_new_callbacks()
    
    # ============================================================
    # ★ XỬ LÝ LỆNH TỪ SERVER ★
    # ============================================================
    
    def _on_server_lock_screen(self, reason: str, message: str):
        """Server yêu cầu khóa màn hình"""
        print(f"[CONTROLLER] Server lock: {reason} - {message}")
        
        # Kết thúc phiên nếu đang chơi
        if self.state.session_id:
            self.session_service.end_session()
            self.state.session_id = None
        
        # Reset trạng thái
        self.state.is_logged_in = False
        
        # Emit signal để UI hiển thị màn hình khóa
        self.lock_screen_requested.emit(reason, message)
    
    def _on_server_unlock_screen(self):
        """Server yêu cầu mở khóa màn hình"""
        print("[CONTROLLER] Server unlock")
        self.unlock_screen_requested.emit()
    
    def _on_server_shutdown(self, timeout: int, reason: str):
        """Server yêu cầu tắt máy"""
        print(f"[CONTROLLER] Server shutdown: timeout={timeout}s, reason={reason}")
        
        # Emit signal để UI hiển thị thông báo và tắt
        self.shutdown_requested.emit(timeout, reason)
    
    def _on_server_restart(self, timeout: int):
        """Server yêu cầu khởi động lại"""
        print(f"[CONTROLLER] Server restart: timeout={timeout}s")
        
        # TODO: Implement restart logic
    
    def _on_server_force_logout(self, reason: str):
        """Server yêu cầu ép đăng xuất"""
        print(f"[CONTROLLER] Server force logout: {reason}")
        
        # Reset trạng thái
        self.state.is_logged_in = False
        self.state.session_id = None
        
        # Emit signal để UI hiển thị màn hình khóa
        self.force_logout_requested.emit(reason)
    
    def _on_server_notification(self, title: str, content: str):
        """Server gửi thông báo"""
        print(f"[CONTROLLER] Notification: {title} - {content}")
        self.notification_received.emit(title, content)
    
    def _on_server_promotion(self, title: str, content: str):
        """Server gửi thông báo khuyến mãi"""
        print(f"[CONTROLLER] Promotion: {title} - {content}")
        self.promotion_received.emit(title, content)
    
    def _on_server_session_warning(self, remaining_balance: float, message: str):
        """Server cảnh báo sắp hết tiền"""
        print(f"[CONTROLLER] Session warning: {message}")
        self.session_warning.emit(remaining_balance, message)
    
    # ============================================================
    # ★ XỬ LÝ CALLBACKS MỚI ★
    # ============================================================
    
    def _on_new_message(self, message_id: str, sender: str, content: str, timestamp: str):
        """Nhận tin nhắn mới từ admin"""
        print(f"[CONTROLLER] New message from {sender}: {content}")
        self.new_message_received.emit(sender, content, timestamp)
    
    def _on_order_delivered(self, order_id: int, items: list):
        """Nhận thông báo đơn hàng đã giao"""
        print(f"[CONTROLLER] Order #{order_id} delivered: {items}")
        self.order_delivered.emit(order_id, items)
    
    def _on_balance_update(self, old_balance: float, new_balance: float, change: float):
        """Cập nhật số dư"""
        print(f"[CONTROLLER] Balance update: {old_balance:,.0f} → {new_balance:,.0f}")
        self.state.customer_balance = new_balance
        self.balance_updated.emit(old_balance, new_balance, change)
    
    def _setup_new_callbacks(self):
        """Đăng ký callbacks mới"""
        self.client.on_new_message = self._on_new_message
        self.client.on_order_delivered = self._on_order_delivered
        self.client.on_balance_update = self._on_balance_update
    
    # ============================================================
    # CÁC METHOD CƠ BẢN
    # ============================================================
    
    def connect(self) -> bool:
        """Kết nối tới server"""
        return self.client.connect()
    
    def disconnect(self):
        """Ngắt kết nối"""
        self.client.disconnect()
    
    def login(self, username: str, password: str) -> bool:
        """Đăng nhập"""
        result = self.auth_service.login(username, password)
        if result.get('status') == 'success':
            data = result.get('data', {})
            self.state.is_logged_in = True
            self.state.customer_id = data.get('customer_id')
            self.state.customer_name = data.get('customer_name')
            self.state.customer_balance = data.get('balance', 0)
            return True
        return False
    
    def logout(self):
        """Đăng xuất"""
        if self.state.session_id:
            self.end_session()
        self.auth_service.logout()
        self.state.reset()
    
    def start_session(self) -> bool:
        """Bắt đầu phiên chơi"""
        result = self.session_service.start_session()
        if result.get('status') == 'success':
            data = result.get('data', {})
            self.state.session_id = data.get('session_id')
            self.state.session_start = data.get('start_time')
            return True
        return False
    
    def end_session(self) -> dict:
        """Kết thúc phiên chơi"""
        result = self.session_service.end_session()
        if result.get('status') == 'success':
            self.state.session_id = None
            self.state.session_start = None
        return result
    
    def order_service(self, items: list, note: str = "") -> bool:
        """Đặt dịch vụ"""
        result = self.client.create_order(items, note)
        if result.get('status') == 'success':
            data = result.get('data', {})
            self.state.customer_balance = data.get('new_balance', self.state.customer_balance)
            return True
        return False
    
    # ============================================================
    # ★ METHOD MỚI: NẠP TIỀN, MUA GIỜ, CHAT ★
    # ============================================================
    
    def recharge(self, amount: int) -> dict:
        """
        Nạp tiền
        Args:
            amount: Số tiền nạp (VNĐ)
        Returns:
            dict với status, new_balance
        """
        result = self.client.recharge(amount)
        if result.get('status') == 'success':
            data = result.get('data', {})
            self.state.customer_balance = data.get('new_balance', self.state.customer_balance)
            self.recharge_success.emit(amount, self.state.customer_balance)
        return result
    
    def buy_time(self, minutes: int) -> dict:
        """
        Mua thêm giờ chơi
        Args:
            minutes: Số phút muốn mua thêm
        Returns:
            dict với status, minutes_added, new_balance
        """
        result = self.client.buy_time(minutes)
        if result.get('status') == 'success':
            data = result.get('data', {})
            self.state.customer_balance = data.get('new_balance', self.state.customer_balance)
            minutes_added = data.get('minutes_added', 0)
            self.buy_time_success.emit(minutes_added, self.state.customer_balance)
        return result
    
    def send_chat_message(self, text: str, msg_type: str = "help") -> dict:
        """
        Gửi tin nhắn cho admin
        Args:
            text: Nội dung tin nhắn
            msg_type: Loại ('help', 'order', 'complaint')
        """
        return self.client.send_message(text, msg_type)
    
    def get_new_messages(self, last_id: int = 0) -> dict:
        """Lấy tin nhắn mới từ admin"""
        return self.client.get_messages(last_id)
        return result.get('status') == 'success'
    
    def is_playing(self) -> bool:
        """Đang trong phiên chơi"""
        return self.state.session_id is not None
```

#### B. Lock Screen (`client/app/views/lock_screen.py`)
### ★ CÓ CHẶN TẮT MÁY THỦ CÔNG ★

```python
# client/app/views/lock_screen.py
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QMessageBox, QFrame
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QPalette, QColor

class LockScreen(QWidget):
    """Màn hình khóa máy - HIỂN THỊ KHI SERVER KHÓA HOẶC KHÔNG CÓ NGƯỜI CHƠI"""
    
    # Signals
    login_requested = pyqtSignal(str, str)  # username, password
    quick_login_requested = pyqtSignal()  # Mã thẻ
    back_to_main = pyqtSignal()
    
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.is_locked_by_admin = False
        self.lock_reason = ""
        self.lock_message = ""
        self.setup_ui()
        self.connect_signals()
        self.start_clock()
    
    def setup_ui(self):
        """Thiết lập giao diện"""
        # Fullscreen
        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowMinimizeHint
        )
        
        # Background gradient effect
        self.setStyleSheet("""
            QWidget {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #1a1a2e,
                    stop:1 #16213e
                );
            }
            QLabel {
                color: white;
            }
            QPushButton {
                background-color: #0f3460;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 15px 30px;
                font-size: 14pt;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #e94560;
            }
            QLineEdit {
                background-color: rgba(255,255,255,0.1);
                color: white;
                border: 2px solid #0f3460;
                border-radius: 10px;
                padding: 10px;
                font-size: 12pt;
            }
            QLineEdit:focus {
                border: 2px solid #e94560;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(100, 50, 100, 50)
        
        # Title
        title = QLabel("🎮 QUÁN GAME")
        title.setFont(QFont("Arial", 48, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        # Computer info
        self.computer_label = QLabel(f"Máy: {self.controller.state.computer_name}")
        self.computer_label.setFont(QFont("Arial", 18))
        self.computer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.computer_label)
        
        # Lock message (hiển thị khi bị admin khóa)
        self.lock_info_label = QLabel("")
        self.lock_info_label.setFont(QFont("Arial", 14))
        self.lock_info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lock_info_label.setStyleSheet("color: #e94560;")
        self.lock_info_label.setVisible(False)
        layout.addWidget(self.lock_info_label)
        
        layout.addSpacing(50)
        
        # Quick login button
        quick_btn = QPushButton("🎫 ĐĂNG NHẬP NHANH (Quẹt thẻ)")
        quick_btn.setFixedWidth(400)
        quick_btn.clicked.connect(self.on_quick_login)
        layout.addWidget(quick_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        
        layout.addSpacing(20)
        
        # Username/Password form
        form_frame = QFrame()
        form_frame.setStyleSheet("""
            QFrame {
                background-color: rgba(255,255,255,0.05);
                border-radius: 15px;
                padding: 30px;
            }
        """)
        form_layout = QVBoxLayout(form_frame)
        
        username_input = QLineEdit()
        username_input.setPlaceholderText("Tên đăng nhập")
        username_input.setMaxLength(50)
        self.username_input = username_input
        
        password_input = QLineEdit()
        password_input.setPlaceholderText("Mật khẩu")
        password_input.setEchoMode(QLineEdit.EchoMode.Password)
        password_input.returnPressed.connect(self.on_login)
        self.password_input = password_input
        
        login_btn = QPushButton("🔐 ĐĂNG NHẬP")
        login_btn.clicked.connect(self.on_login)
        
        form_layout.addWidget(username_input)
        form_layout.addWidget(password_input)
        form_layout.addWidget(login_btn)
        
        layout.addWidget(form_frame, alignment=Qt.AlignmentFlag.AlignCenter)
        
        layout.addStretch()
        
        # Clock
        self.clock_label = QLabel()
        self.clock_label.setFont(QFont("Arial", 24))
        self.clock_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.clock_label)
        
        # Promotion banner
        self.promo_label = QLabel("🎁 Nạp 100K - Tặng 20K! Liên hệ nhân viên!")
        self.promo_label.setFont(QFont("Arial", 14))
        self.promo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.promo_label.setStyleSheet("color: #f39c12;")
        layout.addWidget(self.promo_label)
    
    def connect_signals(self):
        """Kết nối signals"""
        # Controller callbacks
        self.controller.lock_screen_requested.connect(self.show_lock_message)
    
    def on_login(self):
        """Xử lý đăng nhập"""
        username = self.username_input.text().strip()
        password = self.password_input.text()
        
        if not username or not password:
            QMessageBox.warning(self, "Lỗi", "Vui lòng nhập đầy đủ thông tin")
            return
        
        self.login_requested.emit(username, password)
    
    def on_quick_login(self):
        """Xử lý đăng nhập nhanh (quẹt thẻ)"""
        self.quick_login_requested.emit()
    
    def start_clock(self):
        """Cập nhật đồng hồ"""
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_clock)
        self.timer.start(1000)
        self.update_clock()
    
    def update_clock(self):
        """Cập nhật giờ"""
        from datetime import datetime
        self.clock_label.setText(datetime.now().strftime("%H:%M:%S"))
    
    # ============================================================
    # ★ XỬ LÝ KHI SERVER KHÓA MÁY ★
    # ============================================================
    
    def show_lock_message(self, reason: str, message: str):
        """
        Hiển thị thông báo khi bị server khóa
        Được gọi khi nhận lệnh LOCK_SCREEN từ server
        """
        self.is_locked_by_admin = True
        self.lock_reason = reason
        self.lock_message = message
        
        self.lock_info_label.setText(f"🔒 {message}")
        self.lock_info_label.setVisible(True)
        
        # Disable login buttons
        # self.username_input.setEnabled(False)
        # self.password_input.setEnabled(False)
    
    def clear_lock_message(self):
        """Xóa thông báo khóa"""
        self.is_locked_by_admin = False
        self.lock_reason = ""
        self.lock_message = ""
        self.lock_info_label.setVisible(False)
    
    def show_promotion(self, text: str):
        """Hiển thị khuyến mãi"""
        self.promo_label.setText(f"🎁 {text}")
    
    # ============================================================
    # ★ CHẶN ĐÓNG CỬA SỔ ★
    # ============================================================
    
    def closeEvent(self, event):
        """Chặn đóng cửa sổ"""
        if not self.is_locked_by_admin:
            # Nếu không bị khóa bởi admin, có thể đóng (để test)
            event.accept()
        else:
            # Bị khóa bởi admin → không cho đóng
            event.ignore()
    
    def keyPressEvent(self, event):
        """Chặn một số phím tắt nguy hiểm"""
        key = event.key()
        modifiers = event.modifiers()
        
        # Chặn Alt+F4
        if key == Qt.Key.Key_F4 and modifiers == Qt.KeyboardModifier.AltModifier:
            if self.is_locked_by_admin:
                event.ignore()
                return
        
        # Chặn Ctrl+W
        if key == Qt.Key.Key_W and modifiers == Qt.KeyboardModifier.ControlModifier:
            if self.is_locked_by_admin:
                event.ignore()
                return
        
        super().keyPressEvent(event)
```

---

## ISSUE 4: Server PyQt6 Views (Thành viên 1/3)

### Computer Management View - CÓ NÚT KHÓA/TẮT MÁY

```python
# server/app/views/computer_management_view.py
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QPushButton, QLabel, QTableWidget, QTableWidgetItem,
    QMessageBox, QDialog, QFormLayout, QLineEdit, QComboBox
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QPalette
from server.app.views.components.computer_button import ComputerButton

class ComputerManagementView(QWidget):
    """Quản lý máy trạm - BAO GỒM ĐIỀU KHIỂN CLIENT"""
    
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.selected_computer = None
        self.setup_ui()
        self.refresh()
        
        # Auto refresh
        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh)
        self.timer.start(5000)  # 5 giây
    
    def setup_ui(self):
        """Thiết lập giao diện"""
        layout = QVBoxLayout(self)
        
        # Header với summary
        header_layout = QHBoxLayout()
        
        self.summary_label = QLabel("Đang tải...")
        self.summary_label.setStyleSheet("font-size: 14pt; font-weight: bold;")
        header_layout.addWidget(self.summary_label)
        
        header_layout.addStretch()
        
        # Nút refresh
        refresh_btn = QPushButton("🔄 Làm mới")
        refresh_btn.clicked.connect(self.refresh)
        header_layout.addWidget(refresh_btn)
        
        layout.addLayout(header_layout)
        
        # Grid máy trạm
        self.computer_grid = QGridLayout()
        self.computer_buttons = {}
        layout.addLayout(self.computer_grid)
        
        # Panel điều khiển
        control_panel = QWidget()
        control_panel.setStyleSheet("""
            QWidget {
                background-color: #2d2d2d;
                border-radius: 10px;
                padding: 15px;
            }
            QLabel {
                color: white;
            }
        """)
        control_layout = QVBoxLayout(control_panel)
        
        control_layout.addWidget(QLabel("Điều khiển máy đã chọn:"))
        
        # Các nút điều khiển
        btn_layout = QHBoxLayout()
        
        # ★ NÚT KHÓA MÁY ★
        self.lock_btn = QPushButton("🔒 Khóa máy")
        self.lock_btn.setStyleSheet("""
            QPushButton {
                background-color: #e74c3c;
                color: white;
                padding: 10px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #c0392b;
            }
            QPushButton:disabled {
                background-color: #7f8c8d;
            }
        """)
        self.lock_btn.clicked.connect(self.on_lock_computer)
        self.lock_btn.setEnabled(False)
        btn_layout.addWidget(self.lock_btn)
        
        # ★ NÚT MỞ KHÓA MÁY ★
        self.unlock_btn = QPushButton("🔓 Mở khóa")
        self.unlock_btn.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                padding: 10px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #229954;
            }
            QPushButton:disabled {
                background-color: #7f8c8d;
            }
        """)
        self.unlock_btn.clicked.connect(self.on_unlock_computer)
        self.unlock_btn.setEnabled(False)
        btn_layout.addWidget(self.unlock_btn)
        
        # ★ NÚT TẮT MÁY ★
        self.shutdown_btn = QPushButton("⏻ Tắt máy")
        self.shutdown_btn.setStyleSheet("""
            QPushButton {
                background-color: #8e44ad;
                color: white;
                padding: 10px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #732d91;
            }
            QPushButton:disabled {
                background-color: #7f8c8d;
            }
        """)
        self.shutdown_btn.clicked.connect(self.on_shutdown_computer)
        self.shutdown_btn.setEnabled(False)
        btn_layout.addWidget(self.shutdown_btn)
        
        # ★ NÚT ÉP ĐĂNG XUẤT ★
        self.logout_btn = QPushButton("🚪 Ép đăng xuất")
        self.logout_btn.setStyleSheet("""
            QPushButton {
                background-color: #f39c12;
                color: white;
                padding: 10px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #d68910;
            }
            QPushButton:disabled {
                background-color: #7f8c8d;
            }
        """)
        self.logout_btn.clicked.connect(self.on_force_logout)
        self.logout_btn.setEnabled(False)
        btn_layout.addWidget(self.logout_btn)
        
        control_layout.addLayout(btn_layout)
        
        # Thông tin máy
        self.info_label = QLabel("Chọn một máy để xem thông tin")
        control_layout.addWidget(self.info_label)
        
        # ★ GỬI THÔNG BÁO ★
        noti_layout = QHBoxLayout()
        self.noti_input = QLineEdit()
        self.noti_input.setPlaceholderText("Nhập thông báo gửi cho máy...")
        noti_btn = QPushButton("📢 Gửi thông báo")
        noti_btn.clicked.connect(self.on_send_notification)
        noti_layout.addWidget(self.noti_input)
        noti_layout.addWidget(noti_btn)
        control_layout.addLayout(noti_layout)
        
        layout.addWidget(control_panel)
    
    def refresh(self):
        """Làm mới danh sách máy"""
        computers = self.controller.get_all_computers()
        
        # Clear grid
        while self.computer_grid.count():
            item = self.computer_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # Add computers
        for i, computer in enumerate(computers):
            btn = ComputerButton(computer)
            btn.clicked.connect(lambda checked, c=computer: self.select_computer(c))
            
            row = i // 5
            col = i % 5
            self.computer_grid.addWidget(btn, row, col)
            self.computer_buttons[computer.mamay] = btn
        
        # Update summary
        available = len([c for c in computers if c.trangthai == 'TRỐNG'])
        in_use = len([c for c in computers if c.trangthai == 'ĐANG SỬ DỤNG'])
        self.summary_label.setText(
            f"Tổng: {len(computers)} | "
            f"Trống: {available} | "
            f"Đang dùng: {in_use}"
        )
    
    def select_computer(self, computer):
        """Chọn máy"""
        self.selected_computer = computer
        
        # Enable buttons
        self.lock_btn.setEnabled(True)
        self.unlock_btn.setEnabled(True)
        self.shutdown_btn.setEnabled(True)
        self.logout_btn.setEnabled(True)
        
        # Update info
        self.info_label.setText(
            f"Máy: {computer.tenmay} | "
            f"Loại: {computer.loaimay} | "
            f"Trạng thái: {computer.trangthai} | "
            f"Vị trí: {computer.vitri or 'N/A'}"
        )
    
    # ============================================================
    # ★ XỬ LÝ ĐIỀU KHIỂN CLIENT ★
    # ============================================================
    
    def on_lock_computer(self):
        """Khóa máy - Gửi lệnh cho client"""
        if not self.selected_computer:
            return
        
        reply = QMessageBox.question(
            self, "Xác nhận",
            f"Bạn có chắc muốn khóa máy {self.selected_computer.tenmay}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            result = self.controller.lock_computer(
                self.selected_computer.mamay,
                reason="admin_lock",
                message="Máy đã bị khóa bởi quản trị viên"
            )
            
            if result['status'] == 'success':
                QMessageBox.information(self, "Thành công", result['message'])
                self.refresh()
            else:
                QMessageBox.warning(self, "Lỗi", result.get('message', 'Lỗi không xác định'))
    
    def on_unlock_computer(self):
        """Mở khóa máy - Gửi lệnh cho client"""
        if not self.selected_computer:
            return
        
        result = self.controller.unlock_computer(self.selected_computer.mamay)
        
        if result['status'] == 'success':
            QMessageBox.information(self, "Thành công", result['message'])
            self.refresh()
        else:
            QMessageBox.warning(self, "Lỗi", result.get('message', 'Lỗi không xác định'))
    
    def on_shutdown_computer(self):
        """Tắt máy - Gửi lệnh cho client"""
        if not self.selected_computer:
            return
        
        reply = QMessageBox.warning(
            self, "Cảnh báo",
            f"Tắt máy {self.selected_computer.tenmay}?\n"
            f"Phiên chơi hiện tại sẽ bị kết thúc!",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            result = self.controller.shutdown_computer(
                self.selected_computer.mamay,
                timeout=5,
                reason="admin_shutdown"
            )
            
            if result['status'] == 'success':
                QMessageBox.information(self, "Thành công", result['message'])
                self.refresh()
            else:
                QMessageBox.warning(self, "Lỗi", result.get('message', 'Lỗi không xác định'))
    
    def on_force_logout(self):
        """Ép đăng xuất - Gửi lệnh cho client"""
        if not self.selected_computer:
            return
        
        reply = QMessageBox.question(
            self, "Xác nhận",
            f"Ép đăng xuất máy {self.selected_computer.tenmay}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            result = self.controller.force_logout_computer(
                self.selected_computer.mamay,
                reason="admin_force_logout"
            )
            
            if result['status'] == 'success':
                QMessageBox.information(self, "Thành công", result['message'])
                self.refresh()
            else:
                QMessageBox.warning(self, "Lỗi", result.get('message', 'Lỗi không xác định'))
    
    def on_send_notification(self):
        """Gửi thông báo cho máy"""
        if not self.selected_computer:
            QMessageBox.warning(self, "Lỗi", "Vui lòng chọn máy trước")
            return
        
        message = self.noti_input.text().strip()
        if not message:
            QMessageBox.warning(self, "Lỗi", "Vui lòng nhập nội dung thông báo")
            return
        
        result = self.controller.send_notification(
            self.selected_computer.mamay,
            "Thông báo từ quản trị viên",
            message
        )
        
        if result['status'] == 'success':
            QMessageBox.information(self, "Thành công", "Đã gửi thông báo")
            self.noti_input.clear()
        else:
            QMessageBox.warning(self, "Lỗi", result.get('message', 'Lỗi không xác định'))
```

---

## ISSUE 5: 3 Tính Năng Bổ Sung (Thành viên 2)
### 1. Đổi mật khẩu  2. Xem lịch sử  3. Broadcast tin nhắn

---

### A. Thêm CLIENT_ACTIONS

```python
# Thêm vào CLIENT_ACTIONS trong protocol.py

CLIENT_ACTIONS_EXTRA = {
    # ★ ĐỔI MẬT KHẨU ★
    "CHANGE_PASSWORD": "CHANGE_PASSWORD",        # Client → Server
    
    # ★ XEM LỊCH SỬ ★
    "GET_TRANSACTION_HISTORY": "GET_TRANSACTION_HISTORY",  # Client → Server
    "GET_SESSION_HISTORY": "GET_SESSION_HISTORY",          # Client → Server
    
    # ★ BROADCAST (Admin → Tất cả máy) ★
    "BROADCAST_MESSAGE": "BROADCAST_MESSAGE",  # Server → All Clients
}
```

---

### B. Thêm SERVER_ACTIONS

```python
# Thêm vào SERVER_ACTIONS trong protocol.py

SERVER_ACTIONS_EXTRA = {
    # ★ ĐỔI MẬT KHẨU ★
    "PASSWORD_CHANGED": "PASSWORD_CHANGED",        # Server → Client
    "PASSWORD_CHANGE_FAILED": "PASSWORD_CHANGE_FAILED",  # Server → Client
    
    # ★ LỊCH SỬ ★
    "TRANSACTION_HISTORY": "TRANSACTION_HISTORY",  # Server → Client
    "SESSION_HISTORY": "SESSION_HISTORY",          # Server → Client
    
    # ★ BROADCAST TIN NHẮN ★
    "BROADCAST_NOTIFICATION": "BROADCAST_NOTIFICATION",  # Server → All Clients
    "BROADCAST_PROMOTION": "BROADCAST_PROMOTION",        # Server → All Clients
}
```

---

### C. Server Events - Xử lý mới

```python
# Thêm vào server/app/socket/events.py

# ============================================================
# ★ XỬ LÝ ĐỔI MẬT KHẨU ★
# ============================================================

def handle_change_password(self, data: dict) -> dict:
    """
    Xử lý đổi mật khẩu
    Client gửi: {old_password: "...", new_password: "..."}
    """
    old_password = data.get('old_password', '')
    new_password = data.get('new_password', '')
    
    if not self.handler.customer_id:
        return {'status': 'error', 'message': 'Chưa đăng nhập'}
    
    if len(new_password) < 6:
        return {'status': 'error', 'message': 'Mật khẩu mới phải có ít nhất 6 ký tự'}
    
    # Lấy thông tin khách hàng
    customer = self.customer_repo.get_by_id(self.handler.customer_id)
    if not customer:
        return {'status': 'error', 'message': 'Không tìm thấy khách hàng'}
    
    # Kiểm tra mật khẩu cũ
    if not self.customer_repo.verify_password(self.handler.customer_id, old_password):
        return {'status': 'error', 'message': 'Mật khẩu cũ không đúng'}
    
    # Đổi mật khẩu
    success = self.customer_repo.change_password(self.handler.customer_id, new_password)
    
    if success:
        return {
            'status': 'success',
            'message': 'Đổi mật khẩu thành công'
        }
    
    return {'status': 'error', 'message': 'Không thể đổi mật khẩu'}

# ============================================================
# ★ XỬ LÝ LẤY LỊCH SỬ GIAO DỊCH ★
# ============================================================

def handle_get_transaction_history(self, data: dict) -> dict:
    """
    Xử lý lấy lịch sử giao dịch
    Client gửi: {from_date: "2024-01-01", to_date: "2024-01-31", limit: 50}
    """
    if not self.handler.customer_id:
        return {'status': 'error', 'message': 'Chưa đăng nhập'}
    
    from_date = data.get('from_date')
    to_date = data.get('to_date')
    limit = data.get('limit', 50)
    
    # Lấy lịch sử từ database
    transactions = self._get_transaction_history(
        customer_id=self.handler.customer_id,
        from_date=from_date,
        to_date=to_date,
        limit=limit
    )
    
    return {
        'status': 'success',
        'data': {
            'transactions': transactions,
            'count': len(transactions)
        }
    }

# ============================================================
# ★ XỬ LÝ LẤY LỊCH SỬ PHIÊN CHƠI ★
# ============================================================

def handle_get_session_history(self, data: dict) -> dict:
    """
    Xử lý lấy lịch sử phiên chơi
    Client gửi: {from_date: "2024-01-01", to_date: "2024-01-31", limit: 50}
    """
    if not self.handler.customer_id:
        return {'status': 'error', 'message': 'Chưa đăng nhập'}
    
    from_date = data.get('from_date')
    to_date = data.get('to_date')
    limit = data.get('limit', 50)
    
    # Lấy lịch sử từ database
    sessions = self._get_session_history(
        customer_id=self.handler.customer_id,
        from_date=from_date,
        to_date=to_date,
        limit=limit
    )
    
    return {
        'status': 'success',
        'data': {
            'sessions': sessions,
            'count': len(sessions)
        }
    }

# ============================================================
# HELPER METHODS
# ============================================================

def _get_transaction_history(self, customer_id: int, from_date: str = None,
                            to_date: str = None, limit: int = 50) -> list:
    """
    Lấy lịch sử giao dịch của khách hàng
    Bao gồm: Nạp tiền, Mua giờ, Đặt đồ ăn, Hoàn tiền
    """
    # TODO: Implement database query
    # SELECT * FROM LICHSUGIAODICH 
    # WHERE makhachhang = customer_id
    # AND thoigian BETWEEN from_date AND to_date
    # ORDER BY thoigian DESC
    # LIMIT limit
    
    return [
        {
            'id': 1,
            'loai': 'NAPTIEN',
            'sotien': 100000,
            'ghichu': 'Nạp tiền tại quầy',
            'thoigian': '2024-01-15 14:30:00',
            'congtien': True
        },
        {
            'id': 2,
            'loai': 'MUA_GIO',
            'sotien': 15000,
            'ghichu': 'Mua thêm 60 phút',
            'thoigian': '2024-01-15 15:00:00',
            'congtien': False
        },
        {
            'id': 3,
            'loai': 'DICHVU',
            'sotien': 35000,
            'ghichu': 'Mì tôm + Coca',
            'thoigian': '2024-01-15 16:00:00',
            'congtien': False
        }
    ]

def _get_session_history(self, customer_id: int, from_date: str = None,
                         to_date: str = None, limit: int = 50) -> list:
    """
    Lấy lịch sử phiên chơi của khách hàng
    """
    # TODO: Implement database query
    # SELECT * FROM PHIEN 
    # WHERE makhachhang = customer_id
    # AND thoigianbatdau BETWEEN from_date AND to_date
    # ORDER BY thoigianbatdau DESC
    # LIMIT limit
    
    return [
        {
            'id': 1,
            'mamay': 'PC-05',
            'dongiagio': 5000,
            'tongthoigianphut': 120,
            'thanhtien': 10000,
            'thoigianbatdau': '2024-01-15 10:00:00',
            'thoigianketthuc': '2024-01-15 12:00:00',
            'trangthai': 'Đã thanh toán'
        }
    ]
```

---

### D. Server TCPServer - Broadcast

```python
# Thêm vào server/app/socket/server.py

# ============================================================
# ★ BROADCAST TIN NHẮN CHO TẤT CẢ CLIENTS ★
# ============================================================

def broadcast_message(self, title: str, content: str, 
                     action: str = SERVER_ACTIONS["BROADCAST_NOTIFICATION"]) -> int:
    """
    Gửi tin nhắn BROADCAST cho TẤT CẢ clients đang kết nối
    
    Args:
        title: Tiêu đề thông báo
        content: Nội dung thông báo
        action: Loại thông báo (BROADCAST_NOTIFICATION hoặc BROADCAST_PROMOTION)
    
    Returns:
        Số lượng clients nhận được thông báo
    """
    message = MessageBuilder.build_notification(
        action,
        title,
        content,
        {"broadcast": True, "timestamp": datetime.now().isoformat()}
    )
    
    count = 0
    for computer_name in list(self.clients.keys()):
        try:
            self.clients[computer_name].socket.send(message.encode('utf-8'))
            count += 1
            print(f"[SERVER] Broadcast gửi cho {computer_name}")
        except Exception as e:
            print(f"[SERVER] Lỗi broadcast cho {computer_name}: {e}")
    
    return count

def broadcast_promotion(self, promotion_text: str) -> int:
    """
    Gửi thông báo khuyến mãi cho tất cả clients
    
    Args:
        promotion_text: Nội dung khuyến mãi
    
    Returns:
        Số lượng clients nhận được
    """
    return self.broadcast_message(
        title="🎁 KHUYẾN MÃI ĐẶC BIỆT!",
        content=promotion_text,
        action=SERVER_ACTIONS["BROADCAST_PROMOTION"]
    )

def broadcast_notification(self, title: str, content: str) -> int:
    """
    Gửi thông báo cho tất cả clients
    
    Args:
        title: Tiêu đề
        content: Nội dung
    
    Returns:
        Số lượng clients nhận được
    """
    return self.broadcast_message(
        title=title,
        content=content,
        action=SERVER_ACTIONS["BROADCAST_NOTIFICATION"]
    )

def broadcast_to_active_only(self, title: str, content: str) -> int:
    """
    Gửi broadcast CHỈ cho các máy đang có người chơi (đang login)
    
    Returns:
        Số lượng clients nhận được
    """
    count = 0
    message = MessageBuilder.build_notification(
        SERVER_ACTIONS["BROADCAST_NOTIFICATION"],
        title,
        content,
        {"broadcast": True, "active_only": True}
    )
    
    for computer_name, handler in self.clients.items():
        # Chỉ gửi cho máy có người đang đăng nhập
        if handler.is_authenticated:
            try:
                handler.socket.send(message.encode('utf-8'))
                count += 1
            except Exception as e:
                print(f"[SERVER] Lỗi broadcast cho {computer_name}: {e}")
    
    return count
```

---

### E. Server Controller - Broadcast Methods

```python
# Thêm vào server/app/controllers/computer_controller.py

def broadcast_to_all(self, title: str, content: str) -> dict:
    """
    Gửi thông báo cho tất cả máy trạm
    """
    if not self.socket_server:
        return self._error_response("Socket server chưa khởi động")
    
    count = self.socket_server.broadcast_notification(title, content)
    
    return self._success_response(
        data={'count': count},
        message=f"Đã gửi cho {count} máy"
    )

def broadcast_promotion_to_all(self, promotion_text: str) -> dict:
    """
    Gửi khuyến mãi cho tất cả máy trạm
    """
    if not self.socket_server:
        return self._error_response("Socket server chưa khởi động")
    
    count = self.socket_server.broadcast_promotion(promotion_text)
    
    return self._success_response(
        data={'count': count},
        message=f"Đã gửi khuyến mãi cho {count} máy"
    )

def broadcast_to_playing_only(self, title: str, content: str) -> dict:
    """
    Gửi thông báo chỉ cho máy đang có người chơi
    """
    if not self.socket_server:
        return self._error_response("Socket server chưa khởi động")
    
    count = self.socket_server.broadcast_to_active_only(title, content)
    
    return self._success_response(
        data={'count': count},
        message=f"Đã gửi cho {count} máy đang chơi"
    )
```

---

### F. Client TCPClient - Nhận Broadcast

```python
# Thêm vào client/app/socket/client.py

# Thêm callbacks
self.on_broadcast_received: Optional[Callable] = None
self.on_broadcast_promotion: Optional[Callable] = None

# Thêm handlers
elif action == SERVER_ACTIONS["BROADCAST_NOTIFICATION"]:
    self._handle_broadcast(data)
    return
elif action == SERVER_ACTIONS["BROADCAST_PROMOTION"]:
    self._handle_broadcast_promotion(data)
    return

# Handler methods
def _handle_broadcast(self, data: dict):
    """Xử lý thông báo broadcast từ server"""
    title = data.get('title', 'Thông báo')
    content = data.get('content', '')
    is_active_only = data.get('active_only', False)
    
    print(f"[CLIENT] Broadcast: {title} - {content}")
    
    if self.on_broadcast_received:
        self.on_broadcast_received(title, content, is_active_only)

def _handle_broadcast_promotion(self, data: dict):
    """Xử lý khuyến mãi broadcast"""
    title = data.get('title', 'Khuyến mãi')
    content = data.get('content', '')
    
    print(f"[CLIENT] Broadcast Promotion: {content}")
    
    if self.on_broadcast_promotion:
        self.on_broadcast_promotion(title, content)
```

---

### G. Client AppController - Signals mới

```python
# Thêm signals
broadcast_received = pyqtSignal(str, str)  # title, content
broadcast_promotion = pyqtSignal(str, str)  # title, content

# Thêm callbacks
def _setup_extra_callbacks(self):
    self.client.on_broadcast_received = self._on_broadcast
    self.client.on_broadcast_promotion = self._on_broadcast_promotion

# Handler methods
def _on_broadcast(self, title: str, content: str):
    """Nhận thông báo broadcast"""
    print(f"[CONTROLLER] Broadcast: {title} - {content}")
    self.broadcast_received.emit(title, content)

def _on_broadcast_promotion(self, title: str, content: str):
    """Nhận khuyến mãi broadcast"""
    print(f"[CONTROLLER] Broadcast Promotion: {content}")
    self.broadcast_promotion.emit(title, content)
```

---

### H. Server Dashboard - Broadcast Panel

```python
# server/app/views/dashboard_view.py (thêm vào)

class DashboardBroadcastPanel(QWidget):
    """Panel gửi Broadcast cho tất cả máy"""
    
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Tiêu đề
        title = QLabel("📢 GỬI THÔNG BÁO CHO TẤT CẢ MÁY")
        title.setStyleSheet("font-size: 14pt; font-weight: bold;")
        layout.addWidget(title)
        
        # Nội dung thông báo
        self.message_input = QTextEdit()
        self.message_input.setPlaceholderText("Nhập nội dung thông báo...")
        self.message_input.setMaximumHeight(100)
        layout.addWidget(self.message_input)
        
        # Nút gửi
        btn_layout = QHBoxLayout()
        
        broadcast_all_btn = QPushButton("📢 Gửi tất cả")
        broadcast_all_btn.clicked.connect(self.on_broadcast_all)
        btn_layout.addWidget(broadcast_all_btn)
        
        broadcast_active_btn = QPushButton("🎮 Chỉ máy đang chơi")
        broadcast_active_btn.clicked.connect(self.on_broadcast_active)
        btn_layout.addWidget(broadcast_active_btn)
        
        promotion_btn = QPushButton("🎁 Gửi khuyến mãi")
        promotion_btn.clicked.connect(self.on_broadcast_promotion)
        btn_layout.addWidget(promotion_btn)
        
        layout.addLayout(btn_layout)
        
        # Số máy online
        self.online_label = QLabel("0 máy online")
        layout.addWidget(self.online_label)
    
    def on_broadcast_all(self):
        """Gửi cho tất cả máy"""
        message = self.message_input.toPlainText().strip()
        if not message:
            QMessageBox.warning(self, "Lỗi", "Nhập nội dung thông báo")
            return
        
        result = self.controller.broadcast_to_all("Thông báo", message)
        
        if result['status'] == 'success':
            QMessageBox.information(
                self, "Thành công", 
                f"Đã gửi cho {result['data']['count']} máy"
            )
        else:
            QMessageBox.warning(self, "Lỗi", result.get('message'))
    
    def on_broadcast_active(self):
        """Gửi chỉ máy đang chơi"""
        message = self.message_input.toPlainText().strip()
        if not message:
            QMessageBox.warning(self, "Lỗi", "Nhập nội dung thông báo")
            return
        
        result = self.controller.broadcast_to_playing_only("Thông báo", message)
        
        if result['status'] == 'success':
            QMessageBox.information(
                self, "Thành công",
                f"Đã gửi cho {result['data']['count']} máy đang chơi"
            )
    
    def on_broadcast_promotion(self):
        """Gửi khuyến mãi"""
        message = self.message_input.toPlainText().strip()
        if not message:
            QMessageBox.warning(self, "Lỗi", "Nhập nội dung khuyến mãi")
            return
        
        result = self.controller.broadcast_promotion_to_all(message)
        
        if result['status'] == 'success':
            QMessageBox.information(
                self, "Thành công",
                f"Đã gửi khuyến mãi cho {result['data']['count']} máy"
            )
    
    def update_online_count(self, count: int):
        """Cập nhật số máy online"""
        self.online_label.setText(f"{count} máy đang online")
```

---

### I. Client View - Hiển thị Broadcast

```python
# client/app/views/main_screen.py (thêm vào)

class MainScreen(QWidget):
    """Màn hình chính của Client - CÓ XỬ LÝ BROADCAST"""
    
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setup_ui()
        self.connect_signals()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Banner thông báo (hiển thị khi có broadcast)
        self.banner = QLabel()
        self.banner.setStyleSheet("""
            QLabel {
                background-color: #e74c3c;
                color: white;
                padding: 10px;
                border-radius: 5px;
                font-size: 12pt;
            }
        """)
        self.banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.banner.setVisible(False)
        layout.addWidget(self.banner)
        
        # ... các thành phần khác ...
    
    def connect_signals(self):
        """Kết nối signals"""
        self.controller.broadcast_received.connect(self.on_broadcast)
        self.controller.broadcast_promotion.connect(self.on_broadcast_promotion)
    
    def on_broadcast(self, title: str, content: str):
        """Hiển thị thông báo broadcast"""
        self.banner.setText(f"📢 {title}: {content}")
        self.banner.setVisible(True)
        self.banner.setStyleSheet("""
            QLabel {
                background-color: #e74c3c;
                color: white;
                padding: 10px;
                border-radius: 5px;
                font-size: 12pt;
            }
        """)
        
        # Tự động ẩn sau 10 giây
        QTimer.singleShot(10000, lambda: self.banner.setVisible(False))
    
    def on_broadcast_promotion(self, title: str, content: str):
        """Hiển thị khuyến mãi broadcast"""
        self.banner.setText(f"🎁 {title}: {content}")
        self.banner.setVisible(True)
        self.banner.setStyleSheet("""
            QLabel {
                background-color: #27ae60;
                color: white;
                padding: 10px;
                border-radius: 5px;
                font-size: 12pt;
            }
        """)
        
        # Tự động ẩn sau 15 giây
        QTimer.singleShot(15000, lambda: self.banner.setVisible(False))
```

---

## TỔNG KẾT PHÂN CÔNG

| Issue | Thành viên | Nội dung | Files |
|-------|------------|----------|-------|
| #1 | Thành viên 1 | Server Socket + Controllers (có lock/shutdown) | ~6 files |
| #2 | Thành viên 2 | Client Socket + Services (xử lý lệnh server) | ~8 files |
| #3 | Thành viên 3 | Client PyQt6 Views (chặn tắt, xử lý lock) | ~6 files |
| #4 | Thành viên 1/3 | Server PyQt6 Views (nút khóa/tắt) | ~10 files |
| **#5** | **Thành viên 2** | **Đổi mật khẩu, Lịch sử, Broadcast** | **~5 files** |

---

## TỔNG HỢP ACTIONS

### CLIENT_ACTIONS (Client → Server)

```python
CLIENT_ACTIONS = {
    # Auth
    "LOGIN": "LOGIN",
    "QUICK_LOGIN": "QUICK_LOGIN",
    "LOGOUT": "LOGOUT",
    "REGISTER": "REGISTER",
    
    # ★ Đổi mật khẩu
    "CHANGE_PASSWORD": "CHANGE_PASSWORD",
    
    # Session
    "START_SESSION": "START_SESSION",
    "END_SESSION": "END_SESSION",
    
    # Tiền & giờ
    "RECHARGE": "RECHARGE",
    "BUY_TIME": "BUY_TIME",
    
    # Dịch vụ
    "ORDER_SERVICE": "ORDER_SERVICE",
    "GET_MENU": "GET_MENU",
    
    # ★ Lịch sử
    "GET_TRANSACTION_HISTORY": "GET_TRANSACTION_HISTORY",
    "GET_SESSION_HISTORY": "GET_SESSION_HISTORY",
    
    # Chat
    "SEND_MESSAGE": "SEND_MESSAGE",
    "GET_MESSAGES": "GET_MESSAGES",
    
    # System
    "HEARTBEAT": "HEARTBEAT",
    "REGISTER_COMPUTER": "REGISTER_COMPUTER",
}
```

### SERVER_ACTIONS (Server → Client)

```python
SERVER_ACTIONS = {
    # Responses
    "LOGIN_SUCCESS": "LOGIN_SUCCESS",
    "SESSION_STARTED": "SESSION_STARTED",
    
    # ★ Đổi mật khẩu
    "PASSWORD_CHANGED": "PASSWORD_CHANGED",
    "PASSWORD_CHANGE_FAILED": "PASSWORD_CHANGE_FAILED",
    
    # Tiền & giờ
    "RECHARGE_SUCCESS": "RECHARGE_SUCCESS",
    "BUY_TIME_SUCCESS": "BUY_TIME_SUCCESS",
    
    # ★ Lịch sử
    "TRANSACTION_HISTORY": "TRANSACTION_HISTORY",
    "SESSION_HISTORY": "SESSION_HISTORY",
    
    # Dịch vụ
    "ORDER_CONFIRMED": "ORDER_CONFIRMED",
    "ORDER_DELIVERED": "ORDER_DELIVERED",
    
    # Chat
    "NEW_MESSAGE": "NEW_MESSAGE",
    "MESSAGE_SENT": "MESSAGE_SENT",
    
    # ★ BROADCAST
    "BROADCAST_NOTIFICATION": "BROADCAST_NOTIFICATION",
    "BROADCAST_PROMOTION": "BROADCAST_PROMOTION",
    
    # Control
    "LOCK_SCREEN": "LOCK_SCREEN",
    "SHUTDOWN_CLIENT": "SHUTDOWN_CLIENT",
    "FORCE_LOGOUT": "FORCE_LOGOUT",
}
```

---

## TÍNH NĂNG ĐẦY ĐỦ PHASE 4

| STT | Tính năng | Client | Server |
|-----|-----------|--------|--------|
| 1 | Đăng nhập/đăng xuất | ✅ | ✅ |
| 2 | Quẹt thẻ nhanh | ✅ | ✅ |
| 3 | **Đổi mật khẩu** | ✅ | ✅ |
| 4 | Bắt đầu/kết thúc phiên | ✅ | ✅ |
| 5 | Nạp tiền | ✅ | ✅ |
| 6 | Mua thêm giờ | ✅ | ✅ |
| 7 | Đặt đồ ăn | ✅ | ✅ |
| 8 | Hủy đơn hàng | ✅ | ✅ |
| 9 | **Xem lịch sử giao dịch** | ✅ | ✅ |
| 10 | **Xem lịch sử phiên chơi** | ✅ | ✅ |
| 11 | Chat với admin | ✅ | ✅ |
| 12 | **Broadcast thông báo** | ✅ | ✅ |
| 13 | **Broadcast khuyến mãi** | ✅ | ✅ |
| 14 | Khóa máy từ xa | ✅ | ✅ |
| 15 | Tắt máy từ xa | ✅ | ✅ |
| 16 | Ép đăng xuất | ✅ | ✅ |

---

**PHASE 4 ĐÃ HOÀN CHỈNH! 🎉**

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    SERVER ĐIỀU KHIỂN CLIENT                                 │
│                                                                             │
│  Admin click "Khóa máy"                                                    │
│           │                                                                 │
│           ▼                                                                 │
│  ┌─────────────────────┐                                                   │
│  │ ComputerController  │                                                   │
│  │ .lock_computer()    │                                                   │
│  └──────────┬──────────┘                                                   │
│             │                                                               │
│             ▼                                                               │
│  ┌─────────────────────┐                                                   │
│  │ TCPServer          │                                                   │
│  │ .lock_computer()    │                                                   │
│  └──────────┬──────────┘                                                   │
│             │                                                               │
│             ▼                                                               │
│  ┌─────────────────────┐                                                   │
│  │ TCP Socket         │                                                   │
│  │ JSON Message       │────────────────────────► Client                    │
│  │ {action: LOCK}     │                                                   │
│  └─────────────────────┘                                                   │
│                                                                            │
│  Client nhận message                                                       │
│           │                                                                 │
│           ▼                                                                 │
│  ┌─────────────────────┐                                                   │
│  │ TCPClient          │                                                   │
│  │._handle_lock_screen│                                                   │
│  └──────────┬──────────┘                                                   │
│             │                                                               │
│             ▼                                                               │
│  ┌─────────────────────┐                                                   │
│  │ AppController      │                                                   │
│  │._on_server_lock()  │                                                   │
│  └──────────┬──────────┘                                                   │
│             │                                                               │
│             ▼                                                               │
│  ┌─────────────────────┐                                                   │
│  │ LockScreen         │                                                   │
│  │ .show_lock_message()│                                                   │
│  │ (Hiển thị khóa)    │                                                   │
│  └─────────────────────┘                                                   │
│                                                                            │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## CÁC BƯỚC TRIỂN KHAI

### Thành viên 1 (Issue #1):
1. Cập nhật `server/app/socket/protocol.py` - Thêm SERVER_ACTIONS
2. Cập nhật `server/app/socket/server.py` - Thêm methods gửi lệnh
3. Cập nhật `server/app/socket/client_handler.py` - Xử lý client
4. Cập nhật `server/app/socket/events.py` - Event handlers
5. Cập nhật `server/app/controllers/computer_controller.py` - Thêm lock/unlock/shutdown

### Thành viên 2 (Issue #2):
1. Cập nhật `client/app/socket/client.py` - Xử lý SERVER_ACTIONS
2. Cập nhật `client/app/controllers/app_controller.py` - Callbacks xử lý
3. Tạo `client/app/services/*.py`

### Thành viên 3 (Issue #3):
1. Cập nhật `client/app/views/lock_screen.py` - Chặn tắt, xử lý lock
2. Tạo các view khác

### Thành viên 1/3 (Issue #4):
1. Tạo `server/app/views/computer_management_view.py` - Nút khóa/tắt
2. Tạo các view khác
