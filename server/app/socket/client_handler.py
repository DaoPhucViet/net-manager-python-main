"""
Client Handler - xử lý một kết nối Client.

Protocol TCP: JSON Lines (mỗi JSON kết thúc bằng \n) để chống dính gói/tách gói.
"""
from __future__ import annotations

import json
import logging
import socket
import threading
from datetime import datetime
from typing import Callable, Optional


class ClientHandler:
    """Handler cho một Client kết nối."""

    def __init__(self, socket: socket.socket, address: tuple, server):
        self.socket = socket
        self.address = address
        self.server = server

        self.computer_id: Optional[int] = None
        self.computer_name: Optional[str] = None
        self.registered = False
        self.connected = True
        self.last_seen = datetime.now()
        self.authenticated = False
        self.current_session_id: Optional[int] = None
        self.current_customer_id: Optional[int] = None
        self.current_customer_name: str = ""

        self.on_registered: Optional[Callable] = None
        self.on_disconnected: Optional[Callable] = None
        self.on_message: Optional[Callable] = None

        self._send_lock = threading.Lock()
        self._recv_buffer = b""
        self._cleanup_done = False

        self.logger = logging.getLogger(f"ClientHandler.{address}")

    def start(self):
        thread = threading.Thread(target=self._run, daemon=True)
        thread.start()

    def _run(self):
        """Thread: đọc JSON line từ Client."""
        try:
            self.socket.settimeout(1.0)
            while self.connected:
                try:
                    data = self.socket.recv(8192)
                    if not data:
                        self.logger.info("Client closed connection")
                        break

                    self._recv_buffer += data
                    while b"\n" in self._recv_buffer:
                        line, self._recv_buffer = self._recv_buffer.split(b"\n", 1)
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            message = json.loads(line.decode("utf-8"))
                        except json.JSONDecodeError:
                            self.logger.warning(f"Invalid JSON line: {line[:200]!r}")
                            self.send_message({
                                "type": "error",
                                "status": "error",
                                "message": "Invalid JSON",
                                "timestamp": datetime.now().isoformat(),
                            })
                            continue
                        self._handle_message(message)

                except socket.timeout:
                    continue
                except (ConnectionResetError, ConnectionAbortedError, OSError) as e:
                    self.logger.info(f"Client disconnected: {e}")
                    break
                except Exception as e:
                    self.logger.error(f"Lỗi nhận: {e}")
                    break
        finally:
            self._cleanup()

    def _handle_message(self, message: dict):
        self.last_seen = datetime.now()
        msg_type = str(message.get("type", "")).lower()

        if msg_type == "register":
            self._handle_register(message)
            return

        if not self.registered and msg_type == "get_computers":
            if self.on_message:
                self.on_message(self, self.computer_name or "", message)
            return

        if not self.registered:
            self.send_message({
                "type": "error",
                "status": "error",
                "message": "Vui lòng đăng ký trước",
                "timestamp": datetime.now().isoformat(),
            })
            return

        if self.on_message:
            self.on_message(self, self.computer_name, message)

    def _handle_register(self, message: dict):
        raw_id = message.get("computer_id")
        try:
            self.computer_id = int(raw_id) if raw_id is not None and str(raw_id) != "" else None
        except (TypeError, ValueError):
            self.computer_id = None

        fallback_name = f"PC-{self.computer_id:02d}" if self.computer_id else f"Client-{self.address[0]}"
        self.computer_name = str(message.get("computer_name") or fallback_name).strip() or fallback_name
        self.registered = True

        self.logger.info(f"Client register: {self.computer_name} (ID: {self.computer_id}) from {self.address}")

        # Cho SocketServer đồng bộ DB/tên máy trước, sau đó mới trả registered để Client nhận
        # đúng computer_id/computer_name cuối cùng.
        if self.on_registered:
            try:
                self.on_registered(self, self.computer_name)
            except Exception as exc:
                self.logger.error(f"Register callback error: {exc}")

        self.send_message({
            "type": "registered",
            "status": "success",
            "computer_id": self.computer_id,
            "computer_name": self.computer_name,
            "timestamp": datetime.now().isoformat(),
        })

    @staticmethod
    def _json_default(obj):
        if hasattr(obj, "value"):
            return obj.value
        if hasattr(obj, "isoformat"):
            return obj.isoformat()
        return str(obj)

    def send_message(self, message: dict) -> bool:
        """Gửi một JSON line tới Client."""
        if not self.connected:
            return False

        try:
            payload = json.dumps(message, ensure_ascii=False, default=self._json_default) + "\n"
            with self._send_lock:
                self.socket.sendall(payload.encode("utf-8"))
            return True
        except Exception as e:
            self.logger.error(f"Lỗi gửi: {e}")
            self.connected = False
            return False

    def send_heartbeat(self):
        return self.send_message({
            "type": "heartbeat_ack",
            "timestamp": datetime.now().isoformat(),
        })

    def disconnect(self):
        self.connected = False
        try:
            self.socket.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        try:
            self.socket.close()
        except Exception:
            pass

    def _cleanup(self):
        if self._cleanup_done:
            return
        self._cleanup_done = True
        self.connected = False
        computer_name = self.computer_name

        try:
            self.socket.close()
        except Exception:
            pass

        if self.on_disconnected:
            self.on_disconnected(self, computer_name)

    def __str__(self):
        return f"ClientHandler({self.computer_name or 'unregistered'}@{self.address})"

    def __repr__(self):
        return self.__str__()
