"""Controller for the legacy Giaodien TCP client."""
from __future__ import annotations

import socket
from types import SimpleNamespace
from typing import Any, Iterable, Optional

try:  # pragma: no cover - real client path
    from PyQt6.QtCore import QObject, pyqtSignal
except Exception:  # pragma: no cover - reuse the TCP client's headless shim
    from client.app.socket.legacy_tcp_client import QObject, pyqtSignal  # type: ignore

from client.app.socket.legacy_tcp_client import LegacyTcpClient


def _fallback_computer_name(computer_id: int = 0) -> str:
    if computer_id:
        return f"PC-{int(computer_id):02d}"
    return socket.gethostname() or "CLIENT-LOCAL"


class LegacyClientController(QObject):
    """Stateful bridge between Giaodien widgets and the TCP socket."""

    login_success = pyqtSignal(dict)
    login_failed = pyqtSignal(str)
    logout_success = pyqtSignal()
    logout_failed = pyqtSignal(str)
    order_success = pyqtSignal(dict)
    order_failed = pyqtSignal(str)
    menu_updated = pyqtSignal(list)
    playtime_update = pyqtSignal(dict)
    balance_update = pyqtSignal(dict)
    notification_received = pyqtSignal(str, str)
    lock_screen_requested = pyqtSignal(str, str)
    unlock_screen_requested = pyqtSignal()
    shutdown_requested = pyqtSignal(int, str)
    force_logout_requested = pyqtSignal(str)
    chat_message_received = pyqtSignal(str, str, str)  # sender, message, timestamp
    update_customer_success = pyqtSignal(dict)
    update_customer_failed = pyqtSignal(str)
    change_password_success = pyqtSignal(str)
    change_password_failed = pyqtSignal(str)

    def __init__(
        self,
        computer_id: int = 0,
        computer_name: str = "",
        server_host: str = "127.0.0.1",
        server_port: int = 9999,
        *,
        auto_select_computer: bool = False,
        socket_client: Optional[LegacyTcpClient] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent) if parent is not None else super().__init__()
        self.computer_id = computer_id
        self.auto_select_computer = bool(auto_select_computer)
        self.computer_name = computer_name or ("" if self.auto_select_computer else _fallback_computer_name(computer_id))
        self.server_host = server_host or "127.0.0.1"
        self.server_port = int(server_port or 9999)

        self.customer_id: Optional[int] = None
        self.customer_name = ""
        self.balance = 0
        self.session_id: Optional[int] = None
        self.service_menu: list[dict] = []
        self.state = SimpleNamespace(customer_name="", customer_id=None, session_id=None)
        self.phone = ""
        self.username = ""
        self.customer_type = ""
        self.status = ""

        self.socket_client = socket_client or LegacyTcpClient(
            server_host=self.server_host,
            server_port=self.server_port,
            computer_id=self.computer_id,
            computer_name=self.computer_name,
            auto_select_computer=self.auto_select_computer,
        )
        self.socket_client.message_received.connect(self._on_message_received)
        self.socket_client.registered.connect(self._on_registered)

    def set_computer_info(self, computer_id: int, computer_name: str) -> None:
        self.computer_id = computer_id
        self.auto_select_computer = False
        self.computer_name = computer_name or _fallback_computer_name(computer_id)
        self.socket_client.set_computer_info(self.computer_id, self.computer_name)

    def connect(self) -> bool:
        return self.socket_client.connect_to_server()

    def disconnect(self) -> None:
        self.socket_client.disconnect()

    def reconnect_with_computer(self, computer_id: int, computer_name: str) -> bool:
        self.disconnect()
        self.set_computer_info(computer_id, computer_name)
        return self.connect()

    def login(self, username: str, password: str) -> bool:
        if not self._ensure_connected():
            return False
        return self.socket_client.send_message({
            "type": "login",
            "username": str(username or "").strip(),
            "password": str(password or "").strip(),
            "computer_id": self.computer_id,
            "computer_name": self.computer_name,
        })

    def logout(self) -> bool:
        if not self._ensure_connected():
            self.logout_failed.emit("Không kết nối được Server")
            return False
        return self.socket_client.send_message({
            "type": "logout",
            "customer_id": self.customer_id,
            "session_id": self.session_id,
            "computer_id": self.computer_id,
            "computer_name": self.computer_name,
        })

    def request_menu(self) -> bool:
        if not self._ensure_connected():
            return False
        return self.socket_client.send_message({"type": "get_menu"})

    def order_service(self, items: Iterable[dict]) -> bool:
        canonical = self._canonical_items(items)
        if not canonical:
            self.order_failed.emit("Chưa có dịch vụ hợp lệ trong đơn")
            return False
        if not self.session_id:
            self.order_failed.emit("Chưa có phiên chơi đang hoạt động")
            return False
        if not self._ensure_connected():
            self.order_failed.emit("Không kết nối được Server")
            return False
        return self.socket_client.send_message({
            "type": "order_service",
            "customer_id": self.customer_id,
            "session_id": self.session_id,
            "computer_id": self.computer_id,
            "items": canonical,
        })

    def send_chat_message(self, text: str, *, category: str = "chat") -> bool:
        text = str(text or "").strip()
        if not text:
            return False
        if not self._ensure_connected():
            return False
        return self.socket_client.send_message({
            "type": "client_message" if category == "support" else "chat",
            "category": category,
            "computer_id": self.computer_id,
            "computer_name": self.computer_name,
            "customer_id": self.customer_id,
            "session_id": self.session_id,
            "message": text,
        })

    def send_chat(self, message: str) -> bool:
        return self.send_chat_message(message)

    def lock_computer_request(self) -> bool:
        return self.send_chat_message("Khách yêu cầu khóa máy", category="support")

    def change_password(self, old_password: str, new_password: str) -> bool:
        if not self.customer_id:
            self.change_password_failed.emit("Chua xac dinh duoc khach hang dang dang nhap")
            return False
        if not self._ensure_connected():
            self.change_password_failed.emit("Khong ket noi duoc Server")
            return False
        return self.socket_client.send_message({
            "type": "change_password",
            "customer_id": self.customer_id,
            "old_password": old_password,
            "new_password": new_password,
        })

    def deposit(self, amount: int, method: str = "TIỀN MẶT") -> bool:
        if not self._ensure_connected():
            return False
        return self.socket_client.send_message({
            "type": "recharge",
            "customer_id": self.customer_id,
            "computer_id": self.computer_id,
            "computer_name": self.computer_name,
            "amount": amount,
            "payment_method": method,
        })

    def update_customer(self, **data: Any) -> bool:
        if not self._ensure_connected():
            return False
        payload = {"type": "update_customer", "customer_id": self.customer_id}
        payload.update(data)
        return self.socket_client.send_message(payload)

    def _ensure_connected(self) -> bool:
        if self.socket_client.connected_flag:
            return True
        return self.connect()

    def _on_registered(self, message: dict) -> None:
        self.computer_id = message.get("computer_id") or self.computer_id
        self.computer_name = message.get("computer_name") or self.computer_name
        self.auto_select_computer = False

    def _on_message_received(self, message: dict) -> None:
        msg_type = str(message.get("type", "")).lower()
        status = str(message.get("status", "")).lower()
        data = message.get("data") if isinstance(message.get("data"), dict) else {}

        if msg_type == "login_response":
            if status == "success":
                self._apply_login_data(data)
                self.login_success.emit(dict(data))
            else:
                self.login_failed.emit(message.get("message", "Đăng nhập thất bại"))
        elif msg_type == "session_started":
            self._apply_login_data(data)
        elif msg_type == "logout_response":
            if status == "success":
                self._clear_session()
                self.logout_success.emit()
            else:
                self.logout_failed.emit(message.get("message", "Đăng xuất thất bại"))
        elif msg_type in {"order_confirmed", "order_success"}:
            self.order_success.emit(dict(data))
        elif msg_type in {"order_service_failed", "order_failed"}:
            self.order_failed.emit(message.get("message", "Đặt dịch vụ thất bại"))
        elif msg_type == "menu_data":
            menu = message.get("data", [])
            self.service_menu = list(menu) if isinstance(menu, list) else []
            self.menu_updated.emit(self.service_menu)
        elif msg_type == "playtime_update":
            payload = dict(data)
            payload.update({k: v for k, v in message.items() if k != "data"})
            remaining_balance = payload.get("remaining_balance", payload.get("balance", self.balance))
            self.balance = remaining_balance
            self.balance_update.emit({
                "remaining_balance": remaining_balance,
                "balance": remaining_balance,
            })
            self.playtime_update.emit(payload)
        elif msg_type == "balance_update":
            payload = dict(data)
            payload.update({k: v for k, v in message.items() if k != "data"})
            remaining_balance = payload.get(
                "remaining_balance",
                payload.get("balance", data.get("balance", self.balance)),
            )
            self.balance = remaining_balance
            payload["remaining_balance"] = remaining_balance
            payload["balance"] = remaining_balance
            self.balance_update.emit(payload)
        elif msg_type == "lock":
            self.lock_screen_requested.emit(
                message.get("reason", ""),
                message.get("message", ""),
            )
        elif msg_type == "unlock":
            self.unlock_screen_requested.emit()
        elif msg_type == "shutdown":
            self.shutdown_requested.emit(
                int(message.get("timeout", 5) or 5),
                message.get("reason", ""),
            )
        elif msg_type == "force_logout":
            reason = message.get("reason", message.get("message", ""))
            self._clear_session()
            self.force_logout_requested.emit(reason)
        elif msg_type == "notification":
            self.notification_received.emit(
                message.get("title", "Thông báo"),
                message.get("message", ""),
            )
        elif msg_type in {"server_message", "chat_message", "new_message"}:
            payload = data if data else message
            text = (
                payload.get("message")
                or payload.get("msg")
                or payload.get("content")
                or ""
            )
            if text:
                self.chat_message_received.emit(
                    str(payload.get("sender") or payload.get("from") or "Admin"),
                    str(text),
                    str(payload.get("timestamp") or message.get("timestamp") or ""),
                )
        elif msg_type == "update_customer_response":
            if status == "success":
                self._apply_login_data(data)
                self.update_customer_success.emit(dict(data))
            else:
                self.update_customer_failed.emit(message.get("message", "Cập nhật thông tin thất bại"))

        elif msg_type in {"change_password_success", "change_password_response"}:
            if status in {"", "success"}:
                self.change_password_success.emit(
                    message.get("message", "Doi mat khau thanh cong")
                )
            else:
                self.change_password_failed.emit(
                    message.get("message", "Doi mat khau that bai")
                )
        elif msg_type == "change_password_failed":
            self.change_password_failed.emit(
                message.get("message", "Doi mat khau that bai")
            )

    def _apply_login_data(self, data: dict) -> None:
        self.customer_id = data.get("customer_id", self.customer_id)
        self.customer_name = data.get("customer_name") or data.get("hoten") or self.customer_name
        self.balance = data.get("balance", data.get("sodu", self.balance))
        self.session_id = data.get("session_id", self.session_id)
        self.computer_id = data.get("computer_id", self.computer_id)
        self.computer_name = data.get("computer_name", self.computer_name)
        self.state.customer_id = self.customer_id
        self.state.customer_name = self.customer_name
        self.state.session_id = self.session_id
        
        self.phone = data.get("phone", getattr(self, "phone", ""))
        self.username = data.get("username", getattr(self, "username", ""))
        self.customer_type = data.get("customer_type", getattr(self, "customer_type", ""))
        self.status = data.get("status", getattr(self, "status", ""))

    def _clear_session(self) -> None:
        self.customer_id = None
        self.customer_name = ""
        self.balance = 0
        self.session_id = None
        self.state.customer_id = None
        self.state.customer_name = ""
        self.state.session_id = None
        self.phone = ""
        self.username = ""
        self.customer_type = ""
        self.status = ""

    @staticmethod
    def _canonical_items(items: Iterable[dict]) -> list[dict]:
        canonical: list[dict] = []
        for item in items or []:
            service_id = item.get("madichvu", item.get("service_id"))
            quantity = item.get("soluong", item.get("quantity", 1))
            try:
                service_id = int(service_id)
                quantity = int(quantity)
            except (TypeError, ValueError):
                continue
            if service_id > 0 and quantity > 0:
                canonical.append({"madichvu": service_id, "soluong": quantity})
        return canonical
