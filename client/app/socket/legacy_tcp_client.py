"""Legacy TCP JSON-lines client used by Giaodien/Client."""
from __future__ import annotations

import json
import random
import socket
import threading
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

try:  # pragma: no cover - exercised by the real PyQt6 client
    from PyQt6.QtCore import QObject, pyqtSignal
except Exception:  # pragma: no cover - headless test fallback
    class _BoundSignal:
        def __init__(self) -> None:
            self._handlers: list[Callable[..., Any]] = []

        def connect(self, slot: Callable[..., Any]) -> None:
            self._handlers.append(slot)

        def disconnect(self, slot: Optional[Callable[..., Any]] = None) -> None:
            if slot is None:
                self._handlers.clear()
                return
            try:
                self._handlers.remove(slot)
            except ValueError:
                pass

        def emit(self, *args: Any) -> None:
            for handler in list(self._handlers):
                handler(*args)

    class pyqtSignal:  # type: ignore[no-redef]
        def __init__(self, *types: Any) -> None:  # noqa: ARG002
            self._attr_name: Optional[str] = None

        def __set_name__(self, owner: type, name: str) -> None:
            self._attr_name = f"__signal_{name}"

        def __get__(self, instance: Any, owner: type) -> Any:
            if instance is None:
                return self
            attr = self._attr_name or f"__signal_{id(self)}"
            signal = instance.__dict__.get(attr)
            if signal is None:
                signal = _BoundSignal()
                instance.__dict__[attr] = signal
            return signal

    class QObject:  # type: ignore[no-redef]
        def __init__(self, *args: Any, **kwargs: Any) -> None:  # noqa: ARG002
            pass


class LegacyTcpClient(QObject):
    """Small TCP client for the legacy server protocol.

    The server uses JSON Lines, so every outbound message must end with
    ``\n`` and the reader must tolerate split/coalesced TCP packets.
    """

    message_received = pyqtSignal(dict)
    registered = pyqtSignal(dict)
    connection_changed = pyqtSignal(str)
    disconnected = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(
        self,
        server_host: str = "127.0.0.1",
        server_port: int = 9999,
        computer_id: int = 0,
        computer_name: str = "",
        *,
        timeout: float = 8.0,
        register_timeout: float = 5.0,
        auto_select_computer: bool = False,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent) if parent is not None else super().__init__()
        self.server_host = server_host or "127.0.0.1"
        self.server_port = int(server_port or 9999)
        self.computer_id = computer_id
        self.auto_select_computer = bool(auto_select_computer)
        self.computer_name = computer_name or ("" if self.auto_select_computer else self._fallback_computer_name(computer_id))
        self.timeout = timeout
        self.register_timeout = register_timeout

        self.connected_flag = False
        self._socket: Optional[socket.socket] = None
        self._send_lock = threading.Lock()
        self._reader_thread: Optional[threading.Thread] = None
        self._recv_buffer = b""
        self._registered_event = threading.Event()
        self._computer_list_event = threading.Event()
        self._last_computers: list[dict[str, Any]] = []
        self._disconnect_emitted = False

    def set_computer_info(self, computer_id: int, computer_name: str) -> None:
        self.computer_id = computer_id
        self.auto_select_computer = False
        self.computer_name = computer_name or self._fallback_computer_name(computer_id)
        self._save_last_machine_identity()

    @staticmethod
    def _fallback_computer_name(computer_id: int = 0) -> str:
        if computer_id:
            return f"PC-{int(computer_id):02d}"
        return socket.gethostname() or "CLIENT-LOCAL"

    def connect_to_server(self) -> bool:
        """Connect and register the current workstation."""
        if self.connected_flag:
            return True

        self._registered_event.clear()
        self._disconnect_emitted = False
        try:
            sock = socket.create_connection(
                (self.server_host, self.server_port),
                timeout=self.timeout,
            )
            sock.settimeout(1.0)
            self._socket = sock
            self.connected_flag = True
            self.connection_changed.emit("connected")

            self._reader_thread = threading.Thread(
                target=self._reader_loop,
                name=f"LegacyTcpClient-{self.computer_name}",
                daemon=True,
            )
            self._reader_thread.start()

            if self.auto_select_computer and not self._select_available_computer():
                self.disconnect()
                return False

            if not self.send_message({
                "type": "register",
                "computer_id": self.computer_id,
                "computer_name": self.computer_name,
            }):
                self.disconnect()
                return False

            if not self._registered_event.wait(self.register_timeout):
                self.error.emit("Server không phản hồi đăng ký máy trạm")
                self.disconnect()
                return False

            return True
        except Exception as exc:
            self.connected_flag = False
            self._socket = None
            self.connection_changed.emit("error")
            self.error.emit(str(exc))
            return False

    def _select_available_computer(self) -> bool:
        """Ask the server for machines, then pick a workstation."""
        self._computer_list_event.clear()
        self._last_computers = []
        if not self.send_message({"type": "get_computers"}):
            return False
        if not self._computer_list_event.wait(self.register_timeout):
            self.error.emit("Server không trả danh sách máy trạm để chọn tự động")
            return False

        saved_identity = self._load_last_machine_identity()
        if saved_identity:
            for computer in self._last_computers:
                if self._is_saved_machine(computer, saved_identity) and self._is_resume_candidate(computer):
                    self._apply_selected_computer(computer)
                    return True

        candidates = [c for c in self._last_computers if self._is_strictly_empty_computer(c)]
        if not candidates:
            candidates = [c for c in self._last_computers if self._is_fallback_available_computer(c)]
        if not candidates:
            self.error.emit("Không có máy trống để client tự chọn")
            return False

        self._apply_selected_computer(random.choice(candidates))
        return True

    def _apply_selected_computer(self, chosen: dict) -> None:
        self.computer_id = chosen.get("MAMAY") or chosen.get("computer_id") or self.computer_id
        self.computer_name = chosen.get("TENMAY") or chosen.get("computer_name") or self._fallback_computer_name(self.computer_id)
        self.auto_select_computer = False

    @staticmethod
    def _normalized_text(value: Any) -> str:
        text = unicodedata.normalize("NFD", str(value or ""))
        text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
        return text.upper().replace("Đ", "D").strip()

    def _is_strictly_empty_computer(self, computer: dict) -> bool:
        if bool(computer.get("SOCKET_ONLINE")):
            return False
        if computer.get("MAPHIEN") or computer.get("MAKHACHHANG"):
            return False
        if not (computer.get("MAMAY") and computer.get("TENMAY")):
            return False
        return self._normalized_text(computer.get("TRANGTHAI")) in {"", "TRONG", "OFFLINE"}

    def _is_fallback_available_computer(self, computer: dict) -> bool:
        if bool(computer.get("SOCKET_ONLINE")):
            return False
        if computer.get("MAPHIEN") or computer.get("MAKHACHHANG"):
            return False
        if not (computer.get("MAMAY") and computer.get("TENMAY")):
            return False
        status = self._normalized_text(computer.get("TRANGTHAI"))
        blocked = ("DANG SU DUNG", "DANG CHOI", "KHOA", "BAO TRI")
        return not any(token in status for token in blocked)

    def _is_resume_candidate(self, computer: dict) -> bool:
        if bool(computer.get("SOCKET_ONLINE")):
            return False
        if not (computer.get("MAMAY") and computer.get("TENMAY")):
            return False
        status = self._normalized_text(computer.get("TRANGTHAI"))
        blocked = ("KHOA", "BAO TRI")
        if any(token in status for token in blocked):
            return False
        has_active_session = bool(computer.get("MAPHIEN") or computer.get("MAKHACHHANG"))
        disconnected_status = any(token in status for token in ("MAT KET NOI", "DANG SU DUNG", "DANG CHOI"))
        return has_active_session or disconnected_status

    @staticmethod
    def _identity_path() -> Path:
        return Path(__file__).resolve().parents[2] / "config" / "last_machine.json"

    def _load_last_machine_identity(self) -> dict[str, Any]:
        try:
            path = self._identity_path()
            if not path.exists():
                return {}
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_last_machine_identity(self) -> None:
        if not (self.computer_id or self.computer_name):
            return
        try:
            path = self._identity_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "computer_id": self.computer_id,
                "computer_name": self.computer_name,
            }
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _is_saved_machine(self, computer: dict, saved_identity: dict[str, Any]) -> bool:
        saved_id = self._to_int(saved_identity.get("computer_id"))
        current_id = self._to_int(computer.get("MAMAY") or computer.get("computer_id"))
        if saved_id and current_id and saved_id == current_id:
            return True

        saved_name = str(saved_identity.get("computer_name") or "").strip()
        current_name = str(computer.get("TENMAY") or computer.get("computer_name") or "").strip()
        return bool(saved_name and current_name and saved_name == current_name)

    @staticmethod
    def _to_int(value: Any) -> Optional[int]:
        try:
            if value is None or str(value).strip() == "":
                return None
            return int(value)
        except (TypeError, ValueError):
            return None

    def send_message(self, message: dict) -> bool:
        if not self.connected_flag or self._socket is None:
            return False

        payload = dict(message or {})
        payload.setdefault("timestamp", datetime.now().isoformat())
        try:
            raw = json.dumps(payload, ensure_ascii=False, default=self._json_default) + "\n"
            with self._send_lock:
                self._socket.sendall(raw.encode("utf-8"))
            return True
        except Exception as exc:
            self.error.emit(str(exc))
            self.disconnect()
            return False

    def send_chat_message(self, text: str) -> bool:
        text = str(text or "").strip()
        if not text:
            return False
        return self.send_message({
            "type": "chat",
            "computer_id": self.computer_id,
            "computer_name": self.computer_name,
            "message": text,
        })

    def disconnect(self) -> None:
        self.connected_flag = False
        sock, self._socket = self._socket, None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            try:
                sock.close()
            except Exception:
                pass
        self._emit_disconnected_once()

    def _reader_loop(self) -> None:
        try:
            while self.connected_flag and self._socket is not None:
                try:
                    chunk = self._socket.recv(8192)
                    if not chunk:
                        break
                    self._recv_buffer += chunk
                    while b"\n" in self._recv_buffer:
                        line, self._recv_buffer = self._recv_buffer.split(b"\n", 1)
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            message = json.loads(line.decode("utf-8"))
                        except json.JSONDecodeError:
                            continue
                        self._handle_inbound(message)
                except socket.timeout:
                    continue
                except OSError:
                    break
        finally:
            self.connected_flag = False
            sock, self._socket = self._socket, None
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
            self._emit_disconnected_once()

    def _handle_inbound(self, message: dict) -> None:
        msg_type = str(message.get("type", "")).lower()
        if msg_type == "computer_list" and message.get("status") == "success":
            computers = message.get("computers", [])
            self._last_computers = list(computers) if isinstance(computers, list) else []
            self._computer_list_event.set()
        if msg_type == "registered" and message.get("status") == "success":
            self.computer_id = message.get("computer_id") or self.computer_id
            self.computer_name = message.get("computer_name") or self.computer_name
            self._save_last_machine_identity()
            self._registered_event.set()
            self.registered.emit(message)
        self.message_received.emit(message)

    def _emit_disconnected_once(self) -> None:
        if self._disconnect_emitted:
            return
        self._disconnect_emitted = True
        self.connection_changed.emit("disconnected")
        self.disconnected.emit()

    @staticmethod
    def _json_default(value: Any) -> str:
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)
