"""
Message Protocol - Định dạng message giao tiếp giữa Client và Server
"""
import json
from dataclasses import dataclass, field
from typing import Any, Optional, Dict
from datetime import datetime
from shared.constants.message_types import MessageType


@dataclass
class Message:
    """
    Message class cho socket communication
    Format:
    {
        "type": "LOGIN",
        "data": {...},
        "timestamp": "2024-01-01T12:00:00",
        "message_id": "uuid"
    }
    """
    
    msg_type: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: Optional[str] = None
    message_id: Optional[str] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert message sang dictionary"""
        return {
            "type": self.msg_type,
            "data": self.data,
            "timestamp": self.timestamp,
            "message_id": self.message_id
        }
    
    def to_json(self) -> str:
        """Convert message sang JSON string"""
        return json.dumps(self.to_dict(), ensure_ascii=False)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> Optional['Message']:
        """Tạo message từ dictionary"""
        if not data:
            return None
        return cls(
            msg_type=data.get("type", ""),
            data=data.get("data", {}),
            timestamp=data.get("timestamp"),
            message_id=data.get("message_id")
        )
    
    @classmethod
    def from_json(cls, json_str: str) -> Optional['Message']:
        """Tạo message từ JSON string"""
        try:
            data = json.loads(json_str)
            return cls.from_dict(data)
        except (json.JSONDecodeError, TypeError):
            return None
    
    def is_success(self) -> bool:
        """Kiểm tra message có phải success response không"""
        return self.msg_type == MessageType.SUCCESS
    
    def is_error(self) -> bool:
        """Kiểm tra message có phải error response không"""
        return self.msg_type == MessageType.ERROR
    
    def get_error_message(self) -> str:
        """Lấy error message từ data"""
        return self.data.get("message", self.data.get("error", "Unknown error"))
    
    def get_data_value(self, key: str, default: Any = None) -> Any:
        """Lấy giá trị từ data"""
        return self.data.get(key, default)


class MessageBuilder:
    """Builder class để tạo message dễ dàng hơn"""
    
    @staticmethod
    def success(data: Dict[str, Any] = None, message: str = "Thành công") -> Message:
        """Tạo success message"""
        msg_data = data or {}
        msg_data["message"] = message
        return Message(
            msg_type=MessageType.SUCCESS,
            data=msg_data
        )
    
    @staticmethod
    def error(message: str = "Đã xảy ra lỗi", error_code: str = None) -> Message:
        """Tạo error message"""
        data = {"message": message}
        if error_code:
            data["error_code"] = error_code
        return Message(
            msg_type=MessageType.ERROR,
            data=data
        )
    
    @staticmethod
    def request(msg_type: str, data: Dict[str, Any] = None) -> Message:
        """Tạo request message"""
        return Message(
            msg_type=msg_type,
            data=data or {}
        )
    
    @staticmethod
    def response(msg_type: str, data: Dict[str, Any] = None) -> Message:
        """Tạo response message"""
        return Message(
            msg_type=msg_type,
            data=data or {}
        )
    
    @staticmethod
    def pong() -> Message:
        """Tạo pong message"""
        return Message(msg_type=MessageType.PONG)
    
    # ========== Authentication ==========
    
    @staticmethod
    def login_request(username: str, password: str) -> Message:
        """Tạo login request"""
        return MessageBuilder.request(MessageType.LOGIN, {
            "username": username,
            "password": password
        })
    
    @staticmethod
    def login_success(customer_id: int, balance: float, customer_name: str) -> Message:
        """Tạo login success response"""
        return MessageBuilder.success({
            "customer_id": customer_id,
            "balance": balance,
            "customer_name": customer_name
        }, "Đăng nhập thành công")
    
    @staticmethod
    def logout_request(customer_id: int) -> Message:
        """Tạo logout request"""
        return MessageBuilder.request(MessageType.LOGOUT, {
            "customer_id": customer_id
        })
    
    # ========== Session ==========
    
    @staticmethod
    def start_session_request(customer_id: int, computer_id: int) -> Message:
        """Tạo start session request"""
        return MessageBuilder.request(MessageType.START_SESSION, {
            "customer_id": customer_id,
            "computer_id": computer_id
        })
    
    @staticmethod
    def end_session_request(session_id: int, payment_method: str = "TIỀN MẶT") -> Message:
        """Tạo end session request"""
        return MessageBuilder.request(MessageType.END_SESSION, {
            "session_id": session_id,
            "payment_method": payment_method
        })
    
    # ========== Computer ==========
    
    @staticmethod
    def get_computers_request() -> Message:
        """Tạo get computers request"""
        return MessageBuilder.request(MessageType.GET_COMPUTERS)
    
    @staticmethod
    def update_computer_status_request(computer_id: int, status: str) -> Message:
        """Tạo update computer status request"""
        return MessageBuilder.request(MessageType.UPDATE_COMPUTER_STATUS, {
            "computer_id": computer_id,
            "status": status
        })
    
    # ========== Service ==========
    
    @staticmethod
    def order_service_request(
        customer_id: int,
        session_id: int,
        computer_id: int,
        items: list
    ) -> Message:
        """Tạo order service request"""
        return MessageBuilder.request(MessageType.CREATE_ORDER, {
            "customer_id": customer_id,
            "session_id": session_id,
            "computer_id": computer_id,
            "items": items  # [{"service_id": 1, "quantity": 2}, ...]
        })
    
    # ========== Statistics ==========
    
    @staticmethod
    def get_statistics_request(start_date: str, end_date: str) -> Message:
        """Tạo get statistics request"""
        return MessageBuilder.request(MessageType.GET_STATISTICS, {
            "start_date": start_date,
            "end_date": end_date
        })
