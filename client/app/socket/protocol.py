# Client Socket Protocol - Message Definitions
# Sử dụng chung protocol với Server qua shared module

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from shared.protocol.message import MessageBuilder
from shared.constants.message_types import MessageType

# Import các trạng thái
from shared.constants.message_types import (
    ComputerStatus,
    SessionStatus,
    InvoiceStatus,
    OrderStatus,
    ServiceType
)

# Định nghĩa thêm các CLIENT_ACTIONS và SERVER_ACTIONS cho Phase 4
# (Bổ sung cho MessageType đã có trong shared)

# CLIENT_ACTIONS - Client gửi lên Server
CLIENT_ACTIONS = {
    # Authentication
    "LOGIN": MessageType.LOGIN,
    "LOGOUT": MessageType.LOGOUT,
    "REGISTER": MessageType.REGISTER,
    "CHANGE_PASSWORD": MessageType.CHANGE_PASSWORD,
    
    # Session
    "START_SESSION": MessageType.START_SESSION,
    "END_SESSION": MessageType.END_SESSION,
    "GET_SESSION_INFO": MessageType.GET_SESSION,
    
    # Customer
    "GET_CUSTOMER": MessageType.GET_CUSTOMER,
    "GET_CUSTOMER_BALANCE": MessageType.GET_CUSTOMER_BALANCE,
    "RECHARGE": MessageType.RECHARGE,
    "UPDATE_CUSTOMER": MessageType.UPDATE_CUSTOMER,
    
    # Service/Order
    "ORDER_SERVICE": MessageType.CREATE_ORDER,
    "GET_SERVICES": MessageType.GET_SERVICES,
    "CANCEL_ORDER": MessageType.CANCEL_INVOICE,
    
    # History (bổ sung cho Phase 4)
    "GET_TRANSACTION_HISTORY": "GET_TRANSACTION_HISTORY",
    "GET_SESSION_HISTORY": "GET_SESSION_HISTORY",
    
    # Chat (bổ sung cho Phase 4)
    "SEND_MESSAGE": "SEND_MESSAGE",
    "GET_MESSAGES": "GET_MESSAGES",
    
    # System
    "HEARTBEAT": MessageType.PING,
    "REGISTER_COMPUTER": "REGISTER_COMPUTER",
}

# SERVER_ACTIONS - Server gửi xuống Client (bổ sung cho Phase 4)
SERVER_ACTIONS = {
    # Success responses
    "LOGIN_SUCCESS": "LOGIN_SUCCESS",
    "LOGOUT_SUCCESS": "LOGOUT_SUCCESS",
    "SESSION_STARTED": "SESSION_STARTED",
    "SESSION_ENDED": "SESSION_ENDED",
    "SESSION_UPDATE": "SESSION_UPDATE",
    "PASSWORD_CHANGED": "PASSWORD_CHANGED",
    "RECHARGE_SUCCESS": "RECHARGE_SUCCESS",
    "RECHARGE_FAILED": "RECHARGE_FAILED",
    "BUY_TIME_SUCCESS": "BUY_TIME_SUCCESS",
    "BUY_TIME_FAILED": "BUY_TIME_FAILED",
    "BALANCE_UPDATE": "BALANCE_UPDATE",
    "ORDER_CONFIRMED": "ORDER_CONFIRMED",
    "ORDER_FAILED": "ORDER_FAILED",
    "ORDER_DELIVERED": "ORDER_DELIVERED",
    "ORDER_READY": "ORDER_READY",
    
    # History responses
    "TRANSACTION_HISTORY": "TRANSACTION_HISTORY",
    "SESSION_HISTORY": "SESSION_HISTORY",
    
    # Chat responses
    "NEW_MESSAGE": "NEW_MESSAGE",
    "MESSAGE_SENT": "MESSAGE_SENT",
    
    # Error
    "ERROR": MessageType.ERROR,
    "SUCCESS": MessageType.SUCCESS,
    
    # Server Control Commands ★ QUAN TRỌNG ★
    "LOCK_SCREEN": "LOCK_SCREEN",
    "UNLOCK_SCREEN": "UNLOCK_SCREEN",
    "SHUTDOWN_CLIENT": "SHUTDOWN_CLIENT",
    "RESTART_CLIENT": "RESTART_CLIENT",
    "FORCE_LOGOUT": "FORCE_LOGOUT",
    
    # Notifications
    "NOTIFICATION": "NOTIFICATION",
    "PROMOTION": "PROMOTION",
    "PRICE_UPDATE": "PRICE_UPDATE",
    "SESSION_WARNING": "SESSION_WARNING",
    
    # Broadcast
    "BROADCAST_NOTIFICATION": "BROADCAST_NOTIFICATION",
    "BROADCAST_PROMOTION": "BROADCAST_PROMOTION",
}

# MESSAGE_TYPES - Phân loại message
MESSAGE_TYPES = {
    "REQUEST": "REQUEST",
    "RESPONSE": "RESPONSE",
    "NOTIFICATION": "NOTIFICATION",
    "COMMAND": "COMMAND",  # ★ Lệnh điều khiển từ Server
    "HEARTBEAT": "HEARTBEAT",
}

__all__ = [
    'MessageBuilder',
    'MessageType',
    'CLIENT_ACTIONS',
    'SERVER_ACTIONS',
    'MESSAGE_TYPES',
    'ComputerStatus',
    'SessionStatus',
    'InvoiceStatus',
    'OrderStatus',
    'ServiceType',
]
