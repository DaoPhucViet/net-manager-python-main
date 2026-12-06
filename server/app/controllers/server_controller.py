"""
Server Controller - Kết nối Socket Server với UI Dashboard
"""
from PyQt6.QtCore import QObject, pyqtSignal
from typing import Optional, Dict, Any

from ..socket import SocketServer


class ServerController(QObject):
    """
    Controller chính của Server Dashboard
    
    Kết nối:
    - Socket Server (nhận events từ Clients)
    - UI Dashboard (cập nhật giao diện)
    - Services (xử lý nghiệp vụ)
    """
    
    # Signals cho UI
    client_connected = pyqtSignal(str)           # computer_name
    client_disconnected = pyqtSignal(str)        # computer_name
    client_count_updated = pyqtSignal(int)       # count
    message_received = pyqtSignal(str, dict)     # computer_name, message
    
    session_started = pyqtSignal(str, dict)      # computer_name, session_data
    session_ended = pyqtSignal(str, dict)        # computer_name, session_data
    order_received = pyqtSignal(str, dict)       # computer_name, order_data
    
    # Signals cập nhật bảng
    computers_updated = pyqtSignal(list)          # List of computer status
    customers_updated = pyqtSignal(list)          # List of customers
    sessions_updated = pyqtSignal(list)           # List of active sessions
    orders_updated = pyqtSignal(list)             # List of pending orders
    
    def __init__(self, socket_server: Optional[SocketServer] = None):
        super().__init__()
        
        self.socket_server = socket_server
        
        # State
        self._connected_computers: Dict[str, dict] = {}
        self._active_sessions: Dict[str, dict] = {}
        self._pending_orders: list = []
        
        # Kết nối Socket Server callbacks
        if self.socket_server:
            self._setup_socket_callbacks()
    
    def _setup_socket_callbacks(self):
        """Thiết lập callbacks từ Socket Server"""
        self.socket_server.on_client_connected = self._on_client_connected
        self.socket_server.on_client_disconnected = self._on_client_disconnected
        self.socket_server.on_message_received = self._on_message_received
    
    # ==================== SOCKET CALLBACKS ====================
    
    def _on_client_connected(self, computer_name: str, client):
        """Callback khi Client kết nối"""
        self._connected_computers[computer_name] = {
            'name': computer_name,
            'status': 'ONLINE',
            'connected_at': client.address,
            'session': None
        }
        
        self.client_connected.emit(computer_name)
        self.client_count_updated.emit(self.get_connected_count())
        self._update_computers_list()
    
    def _on_client_disconnected(self, computer_name: str):
        """Callback khi Client ngắt kết nối"""
        if computer_name in self._connected_computers:
            self._connected_computers[computer_name]['status'] = 'OFFLINE'
            self._connected_computers[computer_name]['session'] = None
        
        self.client_disconnected.emit(computer_name)
        self.client_count_updated.emit(self.get_connected_count())
        self._update_computers_list()
    
    def _on_message_received(self, computer_name: str, message: dict, response: dict):
        """Callback khi nhận message từ Client"""
        msg_type = message.get('type', '')
        
        # Emit signal
        self.message_received.emit(computer_name, message)
        
        # Xử lý theo loại message
        if msg_type == 'start_session':
            self._on_session_started(computer_name, message)
        elif msg_type == 'end_session':
            self._on_session_ended(computer_name, message)
        elif msg_type == 'order_service':
            self._on_order_received(computer_name, message)
    
    def _on_session_started(self, computer_name: str, message: dict):
        """Xử lý bắt đầu phiên"""
        if computer_name in self._connected_computers:
            self._connected_computers[computer_name]['session'] = {
                'customer_id': message.get('customer_id'),
                'customer_name': message.get('customer_name'),
                'start_time': message.get('timestamp')
            }
        
        session_data = {
            'computer_name': computer_name,
            'customer_id': message.get('customer_id'),
            'customer_name': message.get('customer_name')
        }
        
        self.session_started.emit(computer_name, session_data)
        self._update_computers_list()
    
    def _on_session_ended(self, computer_name: str, message: dict):
        """Xử lý kết thúc phiên"""
        if computer_name in self._connected_computers:
            self._connected_computers[computer_name]['session'] = None
        
        session_data = {
            'computer_name': computer_name,
            'duration': message.get('duration'),
            'total': message.get('total')
        }
        
        self.session_ended.emit(computer_name, session_data)
        self._update_computers_list()
    
    def _on_order_received(self, computer_name: str, message: dict):
        """Xử lý đơn hàng mới"""
        order = {
            'computer_name': computer_name,
            'items': message.get('items', []),
            'timestamp': message.get('timestamp')
        }
        
        self._pending_orders.append(order)
        self.order_received.emit(computer_name, order)
        self.orders_updated.emit(self._pending_orders)
    
    def _update_computers_list(self):
        """Cập nhật danh sách máy"""
        computers = []
        for name, info in self._connected_computers.items():
            computers.append(info)
        self.computers_updated.emit(computers)
    
    # ==================== GỬI LỆNH TỚI CLIENT ====================
    
    def lock_computer(self, computer_name: str, reason: str = "", message: str = ""):
        """Khóa máy"""
        if self.socket_server:
            return self.socket_server.lock_computer(computer_name, reason, message)
        return False
    
    def unlock_computer(self, computer_name: str):
        """Mở khóa máy"""
        if self.socket_server:
            return self.socket_server.unlock_computer(computer_name)
        return False
    
    def shutdown_computer(self, computer_name: str, timeout: int = 5, reason: str = ""):
        """Tắt máy"""
        if self.socket_server:
            return self.socket_server.shutdown_client(computer_name, timeout, reason)
        return False
    
    def restart_computer(self, computer_name: str, timeout: int = 30, reason: str = ""):
        """Khởi động lại máy"""
        if self.socket_server:
            return self.socket_server.restart_client(computer_name, timeout, reason)
        return False
    
    def force_logout(self, computer_name: str, reason: str = ""):
        """Ép đăng xuất"""
        if self.socket_server:
            return self.socket_server.force_logout(computer_name, reason)
        return False
    
    def send_notification(self, computer_name: str, title: str, content: str):
        """Gửi thông báo tới máy"""
        if self.socket_server:
            return self.socket_server.send_notification(computer_name, title, content)
        return False
    
    def send_promotion(self, computer_name: str, title: str, content: str, discount: int = 0):
        """Gửi khuyến mãi tới máy"""
        if self.socket_server:
            return self.socket_server.send_promotion(computer_name, title, content, discount)
        return False
    
    def broadcast_notification(self, title: str, content: str):
        """Gửi thông báo tới tất cả máy"""
        if self.socket_server:
            return self.socket_server.broadcast_notification(title, content)
        return False
    
    def broadcast_promotion(self, title: str, content: str, discount: int = 0):
        """Gửi khuyến mãi tới tất cả máy"""
        if self.socket_server:
            return self.socket_server.broadcast_promotion(title, content, discount)
        return False
    
    # ==================== TRẠNG THÁI ====================
    
    def get_connected_computers(self) -> Dict[str, dict]:
        """Lấy danh sách máy đang kết nối"""
        return self._connected_computers
    
    def get_computer_status(self, computer_name: str) -> Optional[dict]:
        """Lấy trạng thái một máy"""
        return self._connected_computers.get(computer_name)
    
    def is_computer_online(self, computer_name: str) -> bool:
        """Kiểm tra máy có online không"""
        info = self._connected_computers.get(computer_name)
        return info and info.get('status') == 'ONLINE'
    
    def get_pending_orders(self) -> list:
        """Lấy danh sách đơn hàng chờ"""
        return self._pending_orders
    
    def get_connected_count(self) -> int:
        """Đếm số máy đang kết nối"""
        return sum(1 for info in self._connected_computers.values() if info.get('status') == 'ONLINE')
    
    def get_active_sessions(self) -> Dict[str, dict]:
        """Lấy danh sách phiên đang hoạt động"""
        from ..services import SessionService
        service = SessionService()
        result = service.get_all_active_sessions()
        if result.get('status') == 'success':
            return result.get('data', [])
        return []
    
    def notify_computer(self, computer_name: str, message: str) -> bool:
        """Gửi thông báo tới máy"""
        return self.send_notification(computer_name, "Thông báo", message)
    
    def mark_order_delivered(self, index: int):
        """Đánh dấu đơn đã giao"""
        if 0 <= index < len(self._pending_orders):
            self._pending_orders.pop(index)
            self.orders_updated.emit(self._pending_orders)
    
    # ==================== REFRESH DATA ====================
    
    def refresh_computers(self):
        """Làm mới danh sách máy"""
        # Lấy từ database
        from ..services import ComputerService
        service = ComputerService()
        result = service.get_all()
        
        if result['status'] == 'success':
            computers = result.get('data', [])
            # Merge với trạng thái online
            for comp in computers:
                name = comp.get('TENMAY')
                if name in self._connected_computers:
                    comp['online'] = True
                    comp['session'] = self._connected_computers[name].get('session')
                else:
                    comp['online'] = False
                    comp['session'] = None
            
            self.computers_updated.emit(computers)
    
    def refresh_customers(self):
        """Làm mới danh sách khách hàng"""
        from ..services import CustomerService
        service = CustomerService()
        result = service.get_all()
        
        if result['status'] == 'success':
            self.customers_updated.emit(result.get('data', []))
    
    def refresh_sessions(self):
        """Làm mới danh sách phiên"""
        from ..services import SessionService
        service = SessionService()
        result = service.get_all_active_sessions()
        
        if result['status'] == 'success':
            self.sessions_updated.emit(result.get('data', []))
