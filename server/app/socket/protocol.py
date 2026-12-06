"""
Protocol - Định nghĩa message protocol cho Client ↔ Server
"""
from enum import Enum


class MessageType(Enum):
    """Loại message từ Client"""
    REGISTER = "register"
    LOGIN = "login"
    QUICK_LOGIN = "quick_login"
    LOGOUT = "logout"
    START_SESSION = "start_session"
    END_SESSION = "end_session"
    GET_SESSION_INFO = "get_session_info"
    ORDER_SERVICE = "order_service"
    GET_MENU = "get_menu"
    CANCEL_ORDER = "cancel_order"
    RECHARGE = "recharge"
    BUY_TIME = "buy_time"
    GET_BALANCE = "get_balance"
    CHANGE_PASSWORD = "change_password"
    GET_TRANSACTION_HISTORY = "get_transaction_history"
    GET_SESSION_HISTORY = "get_session_history"
    SEND_MESSAGE = "send_message"
    GET_MESSAGES = "get_messages"
    HEARTBEAT = "heartbeat"
    PING = "ping"


class ClientActions(Enum):
    """Actions từ Client gửi lên Server"""
    # Auth
    LOGIN = "login"
    QUICK_LOGIN = "quick_login"
    LOGOUT = "logout"
    REGISTER = "register"
    CHANGE_PASSWORD = "change_password"
    
    # Session
    START_SESSION = "start_session"
    END_SESSION = "end_session"
    GET_SESSION_INFO = "get_session_info"
    CANCEL_SESSION = "cancel_session"
    
    # Tiền
    RECHARGE = "recharge"
    BUY_TIME = "buy_time"
    GET_BALANCE = "get_balance"
    
    # Dịch vụ
    ORDER_SERVICE = "order_service"
    GET_MENU = "get_menu"
    CANCEL_ORDER = "cancel_order"
    
    # Lịch sử
    GET_TRANSACTION_HISTORY = "get_transaction_history"
    GET_SESSION_HISTORY = "get_session_history"
    
    # Chat
    SEND_MESSAGE = "send_message"
    GET_MESSAGES = "get_messages"
    
    # System
    HEARTBEAT = "heartbeat"
    PING = "ping"


class ServerActions(Enum):
    """Actions từ Server gửi xuống Client"""
    # Responses
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILED = "login_failed"
    LOGOUT_SUCCESS = "logout_success"
    
    SESSION_STARTED = "session_started"
    SESSION_ENDED = "session_ended"
    SESSION_INFO = "session_info"
    
    RECHARGE_SUCCESS = "recharge_success"
    RECHARGE_FAILED = "recharge_failed"
    BALANCE_UPDATE = "balance_update"
    
    ORDER_CONFIRMED = "order_confirmed"
    ORDER_FAILED = "order_failed"
    ORDER_DELIVERED = "order_delivered"
    
    MENU_DATA = "menu_data"
    
    TRANSACTION_HISTORY = "transaction_history"
    SESSION_HISTORY = "session_history"
    
    # Control Commands
    LOCK = "lock"                    # Khóa màn hình
    UNLOCK = "unlock"                # Mở khóa
    SHUTDOWN = "shutdown"            # Tắt máy
    RESTART = "restart"              # Khởi động lại
    FORCE_LOGOUT = "force_logout"    # Ép đăng xuất
    
    # Notifications
    NOTIFICATION = "notification"     # Thông báo
    PROMOTION = "promotion"           # Khuyến mãi
    SESSION_WARNING = "session_warning"  # Cảnh báo sắp hết tiền
    
    # Chat
    NEW_MESSAGE = "new_message"
    MESSAGE_SENT = "message_sent"
    
    # System
    REGISTERED = "registered"         # Đăng ký thành công
    HEARTBEAT_ACK = "heartbeat_ack"
    PONG = "pong"
    ERROR = "error"


class MessageProtocol:
    """
    Protocol xử lý message
    """
    
    # Response thành công
    @staticmethod
    def success_response(message_type: str, data: dict = None, message: str = "") -> dict:
        """
        Tạo response thành công
        
        Args:
            message_type: Loại message gốc
            data: Dữ liệu trả về
            message: Thông điệp
            
        Returns:
            Dict response
        """
        response = {
            "type": f"{message_type}_success",
            "status": "success",
            "message": message,
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
        if data:
            response["data"] = data
        return response
    
    # Response lỗi
    @staticmethod
    def error_response(message_type: str, error_message: str, error_code: str = "") -> dict:
        """
        Tạo response lỗi
        
        Args:
            message_type: Loại message gốc
            error_message: Thông điệp lỗi
            error_code: Mã lỗi
            
        Returns:
            Dict response
        """
        return {
            "type": f"{message_type}_failed",
            "status": "error",
            "message": error_message,
            "error_code": error_code,
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
    
    # Login Response
    @staticmethod
    def login_response(success: bool, data: dict = None, message: str = "") -> dict:
        if success:
            return {
                "type": "login_response",
                "status": "success",
                "data": data,
                "message": message or "Đăng nhập thành công",
                "timestamp": __import__('datetime').datetime.now().isoformat()
            }
        else:
            return {
                "type": "login_response",
                "status": "error",
                "message": message or "Đăng nhập thất bại",
                "timestamp": __import__('datetime').datetime.now().isoformat()
            }
    
    # Register Response
    @staticmethod
    def register_response(success: bool, computer_id: int = None, computer_name: str = "") -> dict:
        return {
            "type": "registered" if success else "register_failed",
            "status": "success" if success else "error",
            "computer_id": computer_id,
            "computer_name": computer_name,
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
    
    # Session Response
    @staticmethod
    def session_response(action: str, success: bool, data: dict = None, message: str = "") -> dict:
        return {
            "type": f"session_{action}_response",
            "status": "success" if success else "error",
            "data": data,
            "message": message,
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
    
    # Lock/Unlock
    @staticmethod
    def lock_command(reason: str = "", message: str = "") -> dict:
        return {
            "type": ServerActions.LOCK.value,
            "reason": reason,
            "message": message,
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
    
    @staticmethod
    def unlock_command() -> dict:
        return {
            "type": ServerActions.UNLOCK.value,
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
    
    # Notification
    @staticmethod
    def notification(title: str, content: str) -> dict:
        return {
            "type": ServerActions.NOTIFICATION.value,
            "title": title,
            "message": content,
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
    
    # Heartbeat
    @staticmethod
    def heartbeat() -> dict:
        return {
            "type": "heartbeat",
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
    
    @staticmethod
    def heartbeat_ack() -> dict:
        return {
            "type": "heartbeat_ack",
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
