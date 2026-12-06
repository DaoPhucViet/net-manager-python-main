"""
Server Socket - TCP Socket Server cho Game Cafe Manager
Chạy trên máy quản lý, chấp nhận kết nối từ các máy trạm
"""
import socket
import json
import threading
import logging
import os
from datetime import datetime
from typing import Dict, Optional, Callable, List
from collections import defaultdict

from .client_handler import ClientHandler
from .message_handler import MessageHandler
from .protocol import MessageProtocol, ServerActions


class SocketServer:
    """
    TCP Socket Server - Lắng nghe và xử lý kết nối từ Client
    
    Luồng hoạt động:
    1. Server khởi động → Lắng nghe port 9999
    2. Client kết nối → Tạo ClientHandler riêng
    3. Client gửi message → MessageHandler xử lý
    4. Server gửi lệnh → Gửi trực tiếp tới Client
    """
    
    def __init__(self, host: str = "0.0.0.0", port: int = 9999):
        """
        Khởi tạo Server
        
        Args:
            host: Địa chỉ bind (0.0.0.0 = tất cả interface)
            port: Port lắng nghe
        """
        self.host = host
        self.port = port
        self.socket: socket.socket = None
        self.running = False
        
        # Quản lý clients: {computer_name: ClientHandler}
        self.clients: Dict[str, ClientHandler] = {}
        self.clients_lock = threading.Lock()
        try:
            self.disconnect_session_grace_seconds = int(
                os.getenv("CLIENT_DISCONNECT_SESSION_GRACE_SECONDS", "120") or 120
            )
        except (TypeError, ValueError):
            self.disconnect_session_grace_seconds = 120
        self._pending_session_cleanup: Dict[int, threading.Timer] = {}
        self._pending_machine_cleanup: Dict[str, threading.Timer] = {}
        self._pending_cleanup_lock = threading.Lock()
        
        # Message handler
        self.message_handler = MessageHandler(self)
        
        # Callbacks cho UI (Dashboard)
        self.on_client_connected: Optional[Callable] = None
        self.on_client_disconnected: Optional[Callable] = None
        self.on_message_received: Optional[Callable] = None
        
        # Logging
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.INFO)
        
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter(
                '[%(asctime)s] %(levelname)s: %(message)s',
                datefmt='%H:%M:%S'
            ))
            self.logger.addHandler(handler)
    
    def start(self) -> bool:
        """
        Khởi động Server
        
        Returns:
            True nếu khởi động thành công
        """
        try:
            # Tạo socket
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            
            # Bind và lắng nghe
            self.socket.bind((self.host, self.port))
            self.socket.listen(5)
            
            self.running = True
            self.logger.info(f"=" * 50)
            self.logger.info("=" * 50)
            self.logger.info("🎮 GAME CAFE SERVER - ĐANG CHẠY")
            self.logger.info("=" * 50)
            self.logger.info(f"📡 Lắng nghe: {self.host}:{self.port}")
            self.logger.info(f"🕐 Khởi động: {datetime.now().strftime('%H:%M:%S')}")
            self.logger.info("=" * 50)
            
            # Bắt đầu thread chấp nhận clients
            accept_thread = threading.Thread(target=self._accept_clients, daemon=True)
            accept_thread.start()
            
            # Bắt đầu thread broadcast heartbeat
            heartbeat_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
            heartbeat_thread.start()

            # Phục hồi phiên bị orphan từ lần chạy trước (server restart)
            recovery_thread = threading.Thread(target=self._recover_stale_sessions_on_startup, daemon=True)
            recovery_thread.start()
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Lỗi khởi động: {e}")
            return False
    
    def stop(self):
        """Dừng Server"""
        self.running = False
        
        # Ngắt tất cả clients
        with self.clients_lock:
            for computer_name, client in list(self.clients.items()):
                try:
                    client.disconnect()
                except:
                    pass
            self.clients.clear()
        
        # Đóng socket
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
            self.socket = None

        with self._pending_cleanup_lock:
            timers = list(self._pending_session_cleanup.values())
            timers.extend(self._pending_machine_cleanup.values())
            self._pending_session_cleanup.clear()
            self._pending_machine_cleanup.clear()
        for timer in timers:
            try:
                timer.cancel()
            except Exception:
                pass
        
        self.logger.info("🛑 Server đã dừng")
    
    def _accept_clients(self):
        """Thread: Chấp nhận kết nối từ Client"""
        while self.running:
            try:
                self.socket.settimeout(1.0)  # Timeout để kiểm tra running
                try:
                    client_socket, address = self.socket.accept()
                except socket.timeout:
                    continue
                
                self.logger.info(f"🔌 Client kết nối: {address}")
                
                # Tạo handler cho client này
                client_handler = ClientHandler(
                    socket=client_socket,
                    address=address,
                    server=self
                )
                
                # Chờ đăng ký (có computer_name)
                client_handler.on_registered = self._on_client_registered
                client_handler.on_disconnected = self._on_client_disconnected
                client_handler.on_message = self._on_client_message
                
                # Bắt đầu xử lý
                client_handler.start()
                
            except Exception as e:
                if self.running:
                    self.logger.error(f"Lỗi chấp nhận: {e}")
    
    def _heartbeat_loop(self):
        """Thread: Gửi heartbeat định kỳ tới tất cả clients"""
        while self.running:
            try:
                threading.Event().wait(30)  # 30 giây
                
                with self.clients_lock:
                    clients = list(self.clients.items())

                for computer_name, client in clients:
                    if not client.send_heartbeat():
                        self.logger.warning(f"Heartbeat send failed: {computer_name}")
                            
            except:
                pass
    
    def _on_client_registered(self, client: ClientHandler, computer_name: str):
        """Callback khi client đăng ký thành công."""
        # Đồng bộ DB trước để trang Quản lý máy thấy máy vừa online.
        self._sync_computer_online(client)
        computer_name = client.computer_name or computer_name

        old_client = None
        with self.clients_lock:
            old_client = self.clients.get(computer_name)
            self.clients[computer_name] = client

        if old_client and old_client is not client:
            self.logger.warning(f"⚠️ Thay thế kết nối cũ của {computer_name}")
            self._schedule_client_session_cleanup(old_client)
            try:
                old_client.disconnect()
            except Exception:
                pass

        self.logger.info(
            f"✅ Client registered: {computer_name} "
            f"(id={client.computer_id}, address={client.address[0]}:{client.address[1]})"
        )
        self.logger.info(f"📊 Tổng clients online: {self.get_connected_count()}")

        if self.on_client_connected:
            try:
                self.on_client_connected(computer_name, client)
            except Exception as exc:
                self.logger.error(f"UI on_client_connected error: {exc}")

    def _on_client_disconnected(self, client: ClientHandler, computer_name: str):
        """Callback khi client bị ngắt."""
        removed = False
        with self.clients_lock:
            if computer_name and self.clients.get(computer_name) is client:
                del self.clients[computer_name]
                removed = True

        if removed:
            self._schedule_client_session_cleanup(client)
            self._sync_computer_offline(client)

        self.logger.info(f"🔌 Client disconnected: {computer_name or 'Unknown'}")
        self.logger.info(f"📊 Tổng clients online: {self.get_connected_count()}")

        if removed and self.on_client_disconnected:
            try:
                self.on_client_disconnected(computer_name)
            except Exception as exc:
                self.logger.error(f"UI on_client_disconnected error: {exc}")

    def _recover_stale_sessions_on_startup(self):
        """Khi server khởi động lại, quét DB tìm phiên ĐANG CHƠI trên máy MẤT KẾT NỐI
        và schedule grace-period cleanup cho chúng (vì client object cũ đã mất)."""
        try:
            from server.app.repositories.session_repository import SessionRepository
            from server.app.repositories.computer_repository import ComputerRepository

            session_repo = SessionRepository()
            computer_repo = ComputerRepository()
            active_sessions = session_repo.get_active_sessions()
            recovered = 0
            for s in active_sessions:
                computer_id = s.get('MAMAY')
                session_id = s.get('MAPHIEN')
                computer = computer_repo.get_by_id(computer_id) if computer_id else None
                if not computer:
                    continue
                status = computer.get('TRANGTHAI', '')
                # Chỉ schedule cleanup cho máy MẤT KẾT NỐI (không phải ĐANG SỬ DỤNG)
                if status == 'MẤT KẾT NỐI':
                    computer_name = computer.get('TENMAY', '')
                    machine_key = computer_name or str(computer_id)
                    with self._pending_cleanup_lock:
                        already_scheduled = (
                            (session_id and session_id in self._pending_session_cleanup) or
                            (machine_key and machine_key in self._pending_machine_cleanup)
                        )
                    if not already_scheduled:
                        delay = max(1, int(self.disconnect_session_grace_seconds or 120))
                        timer = threading.Timer(
                            delay,
                            self._end_client_session_after_grace,
                            args=(session_id, computer_name, computer_id),
                        )
                        timer.daemon = True
                        with self._pending_cleanup_lock:
                            if machine_key:
                                self._pending_machine_cleanup[machine_key] = timer
                            if session_id:
                                self._pending_session_cleanup[int(session_id)] = timer
                        timer.start()
                        recovered += 1
                        self.logger.info(
                            f"♻️ [startup-recovery] Phiên #{session_id} trên {computer_name} "
                            f"(MẤT KẾT NỐI) -> schedule cleanup sau {delay}s"
                        )
            if recovered:
                self.logger.info(f"♻️ Startup recovery: scheduled cleanup cho {recovered} phiên bị orphan.")
            else:
                self.logger.info("♻️ Startup recovery: khong co phien orphan.")
        except Exception as exc:
            self.logger.error(f"❌ Lỗi startup recovery sessions: {exc}")

    def _schedule_client_session_cleanup(self, client: ClientHandler):
        """End session and release the machine only after a grace period."""
        session_id = getattr(client, 'current_session_id', None)
        computer_name = client.computer_name or ""
        computer_id = getattr(client, 'computer_id', None)
        if not session_id and not computer_name and not computer_id:
            return

        machine_key = computer_name or str(computer_id)
        try:
            session_id = int(session_id) if session_id else None
        except (TypeError, ValueError):
            session_id = None

        delay = max(1, int(self.disconnect_session_grace_seconds or 120))
        self._cancel_pending_session_cleanup(client)

        timer = threading.Timer(
            delay,
            self._end_client_session_after_grace,
            args=(session_id, computer_name, computer_id),
        )
        timer.daemon = True
        with self._pending_cleanup_lock:
            self._pending_machine_cleanup[machine_key] = timer
            if session_id:
                self._pending_session_cleanup[session_id] = timer
        timer.start()
        self.logger.info(
            f"⏳ {computer_name or computer_id} disconnected; machine/session cleanup will run after {delay}s if it does not reconnect"
        )

    def _cancel_pending_session_cleanup(self, client: ClientHandler):
        session_id = getattr(client, 'current_session_id', None)
        machine_key = client.computer_name or str(getattr(client, 'computer_id', '') or '')
        timers = []
        try:
            session_id = int(session_id) if session_id else None
        except (TypeError, ValueError):
            session_id = None
        with self._pending_cleanup_lock:
            if session_id:
                timers.append(self._pending_session_cleanup.pop(session_id, None))
            if machine_key:
                timers.append(self._pending_machine_cleanup.pop(machine_key, None))
        for timer in timers:
            if timer:
                timer.cancel()

    def _cancel_pending_session_cleanup_for_machine(self, computer_name: str):
        if not computer_name:
            return
        try:
            from server.app.repositories.session_repository import SessionRepository
            from server.app.repositories.computer_repository import ComputerRepository

            comp = ComputerRepository().get_by_name(computer_name)
            computer_id = comp.get('MAMAY') if comp else None
            active = SessionRepository().get_active_session_by_computer(computer_id) if computer_id else None
            session_id = active.get('MAPHIEN') if active else None
            if not session_id:
                return
            with self._pending_cleanup_lock:
                timer = self._pending_session_cleanup.pop(int(session_id), None)
                machine_timer = self._pending_machine_cleanup.pop(computer_name, None)
            if timer:
                timer.cancel()
            if machine_timer and machine_timer is not timer:
                machine_timer.cancel()
            if timer or machine_timer:
                self.logger.info(f"↩️ Cancelled delayed session cleanup for {computer_name}, session #{session_id}")
        except Exception as exc:
            self.logger.warning(f"Cannot cancel delayed session cleanup for {computer_name}: {exc}")

    def _end_client_session_after_grace(self, session_id: int, computer_name: str, computer_id=None):
        """Timer callback: close session and mark machine available if still disconnected."""
        machine_key = computer_name or str(computer_id or '')
        with self._pending_cleanup_lock:
            if session_id:
                self._pending_session_cleanup.pop(session_id, None)
            if machine_key:
                self._pending_machine_cleanup.pop(machine_key, None)

        with self.clients_lock:
            current_client = self.clients.get(computer_name)
        if (
            current_client
            and getattr(current_client, 'connected', False)
            and getattr(current_client, 'authenticated', False)
            and str(getattr(current_client, 'current_session_id', '') or '') == str(session_id or '')
        ):
            self.logger.info(f"↩️ {computer_name} reconnected and authenticated before grace timeout; keep machine/session")
            return

        if session_id:
            try:
                from server.app.services.session_service import SessionService

                result = SessionService().end_session(session_id=session_id)
                if result.get('status') == 'success':
                    self.logger.info(
                        f"✅ Ended session #{session_id} because {computer_name} stayed disconnected"
                    )
                elif result.get('error_code') in {'SESSION_ALREADY_ENDED', 'SESSION_NOT_FOUND'}:
                    self.logger.info(
                        f"ℹ️ Session #{session_id} already ended before disconnect cleanup"
                    )
                else:
                    self.logger.warning(
                        f"⚠️ Could not end session #{session_id} on disconnect: {result.get('message')}"
                    )
            except Exception as exc:
                self.logger.error(
                    f"❌ Error ending session #{session_id} for disconnected client {computer_name}: {exc}"
                )

        try:
            from server.app.repositories.computer_repository import ComputerRepository

            repo = ComputerRepository()
            resolved_id = computer_id
            if not resolved_id and computer_name:
                comp = repo.get_by_name(computer_name)
                resolved_id = comp.get('MAMAY') if comp else None
            if resolved_id:
                repo.update_status(resolved_id, 'TRỐNG')
                self.logger.info(f"🟢 {computer_name or resolved_id} grace timeout -> TRỐNG")
        except Exception as exc:
            self.logger.warning(f"Cannot mark {computer_name or computer_id} as available after grace timeout: {exc}")

    def _on_client_message(self, client: ClientHandler, computer_name: str, message: dict):
        """Callback khi nhận message từ client."""
        response = self.message_handler.handle_message(client, computer_name, message)

        if response:
            sent = client.send_message(response)
            if not sent:
                self.logger.warning(f"⚠️ Không gửi được response {response.get('type')} tới {computer_name}")

        if self.on_message_received:
            try:
                self.on_message_received(computer_name, message, response)
            except Exception as exc:
                self.logger.error(f"UI on_message_received error: {exc}")

    @staticmethod
    def _norm_machine_name(name) -> str:
        """Chuẩn hóa tên máy để so khớp PC-02/MAY-02/may 02."""
        text = str(name or '').strip().upper().replace(' ', '').replace('_', '-')
        if not text:
            return ''
        digits = ''.join(ch for ch in text if ch.isdigit())
        if digits:
            return f"MAY-{int(digits):02d}"
        return text

    def _sync_computer_online(self, client: ClientHandler):
        """Cập nhật MAYTRAM khi client register để UI Quản lý máy hiển thị online.

        Quan trọng: ưu tiên tên máy người dùng chọn trên Client trước ID mặc định.
        Trước đây nếu Client vẫn giữ computer_id=1 nhưng chọn computer_name=MAY-02,
        Server tra theo ID trước nên tự đổi ngược thành MAY-01. Đây là nguyên nhân
        UI Server chỉ thấy MAY-01 dù Client chọn MAY-02.
        """
        try:
            from server.app.repositories.computer_repository import ComputerRepository

            repo = ComputerRepository()
            computer = None
            requested_name = str(client.computer_name or '').strip()
            requested_id = client.computer_id

            # 1) Ưu tiên match chính xác theo TENMAY do Client gửi.
            if requested_name:
                computer = repo.get_by_name(requested_name)

            # 2) Nếu DB dùng MAY-02 nhưng Client gửi PC-02, hoặc ngược lại,
            #    so khớp theo số thứ tự máy.
            if not computer and requested_name:
                requested_norm = self._norm_machine_name(requested_name)
                try:
                    for row in repo.get_all():
                        if self._norm_machine_name(row.get('TENMAY')) == requested_norm:
                            computer = row
                            break
                except Exception:
                    computer = None

            # 3) Chỉ dùng ID khi không tìm được bằng tên. Điều này tránh lỗi
            #    ID mặc định 1 ghi đè tên MAY-02 thành MAY-01.
            if not computer and requested_id:
                computer = repo.get_by_id(requested_id)

            if not computer:
                new_id = repo.create(
                    tenmay=requested_name or f"MAY-{requested_id or 0:02d}",
                    loaimay="THƯỜNG",
                    vitri="Radmin VPN",
                    ghichu=f"Auto registered from {client.address[0]}",
                )
                if new_id:
                    client.computer_id = new_id
                    self.logger.info(f"🆕 Đã tạo máy trạm mới trong DB: {client.computer_name} (ID: {new_id})")
                    if client.address:
                        repo.update_ip(new_id, client.address[0])
                        self.logger.info(f"💾 Persisted IP {client.address[0]} for new machine ID: {new_id}")
                return

            resolved_id = computer.get('MAMAY') or requested_id
            resolved_name = computer.get('TENMAY') or requested_name
            if requested_id and resolved_id and int(requested_id) != int(resolved_id):
                self.logger.warning(
                    f"⚠️ Client gửi ID/name không khớp: id={requested_id}, name={requested_name}; "
                    f"đã ưu tiên tên và resolve thành id={resolved_id}, name={resolved_name}"
                )

            client.computer_id = resolved_id
            client.computer_name = resolved_name

            if client.address:
                repo.update_ip(resolved_id, client.address[0])
                self.logger.info(f"💾 Persisted/Updated IP {client.address[0]} for machine ID: {resolved_id}")

            current_status = computer.get('TRANGTHAI')
            if current_status in (None, '', 'MẤT KẾT NỐI'):
                repo.update_status(client.computer_id, 'TRỐNG')
                self.logger.info(f"🟢 {client.computer_name} online -> TRỐNG")
            else:
                self.logger.info(f"🟢 {client.computer_name} online, giữ trạng thái DB: {current_status}")

        except Exception as e:
            self.logger.warning(f"Không đồng bộ được trạng thái online cho {client}: {e}")

    def _sync_computer_offline(self, client: ClientHandler):
        """Cập nhật MAYTRAM khi client disconnect để UI thấy mất kết nối."""
        try:
            from server.app.repositories.computer_repository import ComputerRepository

            repo = ComputerRepository()
            computer_id = client.computer_id
            if not computer_id and client.computer_name:
                comp = repo.get_by_name(client.computer_name)
                computer_id = comp.get('MAMAY') if comp else None

            if computer_id:
                repo.update_status(computer_id, 'MẤT KẾT NỐI')
                self.logger.info(f"🔴 {client.computer_name} offline -> MẤT KẾT NỐI")

        except Exception as e:
            self.logger.warning(f"Không đồng bộ được trạng thái offline cho {client}: {e}")

    # ==================== GỬI LỆNH TỚI CLIENT ====================
    
    def get_client(self, computer_name: str) -> Optional[ClientHandler]:
        """
        Lấy client handler theo tên máy
        
        Args:
            computer_name: Tên máy (VD: "PC-01")
            
        Returns:
            ClientHandler hoặc None
        """
        with self.clients_lock:
            return self.clients.get(computer_name)
    
    def get_all_computers(self) -> list:
        """
        Lấy danh sách tất cả máy đang kết nối
        
        Returns:
            List of computer names
        """
        with self.clients_lock:
            return list(self.clients.keys())
    
    def get_connected_count(self) -> int:
        """Số lượng client đang kết nối"""
        with self.clients_lock:
            return len(self.clients)
    
    def send_to_client(self, computer_name: str, message: dict) -> bool:
        """
        Gửi message tới một client cụ thể
        
        Args:
            computer_name: Tên máy
            message: Dict message
            
        Returns:
            True nếu gửi thành công
        """
        client = self.get_client(computer_name)
        if client:
            return client.send_message(message)
        return False
    
    def broadcast(self, message: dict):
        """Gửi message tới tất cả clients"""
        with self.clients_lock:
            for computer_name, client in self.clients.items():
                try:
                    client.send_message(message)
                except:
                    pass
    
    # ==================== LỆNH ĐIỀU KHIỂN CLIENT ====================
    
    def lock_computer(self, computer_name: str, reason: str = "", message: str = "") -> bool:
        """
        Khóa máy trạm
        
        Args:
            computer_name: Tên máy cần khóa
            reason: Lý do khóa
            message: Thông báo hiển thị
            
        Returns:
            True nếu gửi thành công
        """
        self.logger.info(f"🔒 Yêu cầu khóa máy: {computer_name}")
        
        return self.send_to_client(computer_name, {
            'type': ServerActions.LOCK,
            'reason': reason,
            'message': message,
            'timestamp': datetime.now().isoformat()
        })
    
    def unlock_computer(self, computer_name: str) -> bool:
        """
        Mở khóa máy trạm
        
        Args:
            computer_name: Tên máy cần mở khóa
            
        Returns:
            True nếu gửi thành công
        """
        self.logger.info(f"🔓 Yêu cầu mở khóa: {computer_name}")
        
        return self.send_to_client(computer_name, {
            'type': ServerActions.UNLOCK,
            'timestamp': datetime.now().isoformat()
        })
    
    def shutdown_client(self, computer_name: str, timeout: int = 5, reason: str = "") -> bool:
        """
        Yêu cầu client tắt máy
        
        Args:
            computer_name: Tên máy cần tắt
            timeout: Thời gian chờ (giây)
            reason: Lý do tắt
            
        Returns:
            True nếu gửi thành công
        """
        self.logger.info(f"⏻ Yêu cầu tắt máy: {computer_name} (timeout: {timeout}s)")
        
        try:
            timeout = max(0, int(timeout))
        except (TypeError, ValueError):
            timeout = 5

        return self.send_to_client(computer_name, {
            'type': ServerActions.SHUTDOWN,
            'timeout': timeout,
            'reason': reason,
            'timestamp': datetime.now().isoformat()
        })
    
    def restart_client(self, computer_name: str, timeout: int = 30, reason: str = "") -> bool:
        """
        Yêu cầu client khởi động lại
        
        Args:
            computer_name: Tên máy cần restart
            timeout: Thời gian chờ (giây)
            reason: Lý do restart
            
        Returns:
            True nếu gửi thành công
        """
        self.logger.info(f"🔄 Yêu cầu khởi động lại: {computer_name}")
        
        return self.send_to_client(computer_name, {
            'type': ServerActions.RESTART,
            'timeout': timeout,
            'reason': reason,
            'timestamp': datetime.now().isoformat()
        })
    
    def force_logout(self, computer_name: str, reason: str = "") -> bool:
        """
        Ép đăng xuất client
        
        Args:
            computer_name: Tên máy cần đăng xuất
            reason: Lý do
            
        Returns:
            True nếu gửi thành công
        """
        self.logger.info(f"🚪 Ép đăng xuất: {computer_name}")
        
        return self.send_to_client(computer_name, {
            'type': ServerActions.FORCE_LOGOUT,
            'reason': reason,
            'timestamp': datetime.now().isoformat()
        })
    
    def send_notification(self, computer_name: str, title: str, content: str) -> bool:
        """
        Gửi thông báo tới client
        
        Args:
            computer_name: Tên máy
            title: Tiêu đề thông báo
            content: Nội dung thông báo
            
        Returns:
            True nếu gửi thành công
        """
        return self.send_to_client(computer_name, {
            'type': ServerActions.NOTIFICATION,
            'title': title,
            'message': content,
            'timestamp': datetime.now().isoformat()
        })
    
    def send_promotion(self, computer_name: str, title: str, content: str, 
                       discount_percent: int = 0) -> bool:
        """
        Gửi khuyến mãi tới client
        
        Args:
            computer_name: Tên máy
            title: Tiêu đề khuyến mãi
            content: Nội dung
            discount_percent: Phần trăm giảm giá
            
        Returns:
            True nếu gửi thành công
        """
        return self.send_to_client(computer_name, {
            'type': ServerActions.PROMOTION,
            'title': title,
            'message': content,
            'discount': discount_percent,
            'timestamp': datetime.now().isoformat()
        })
    
    def send_balance_update(self, computer_name: str, new_balance: float) -> bool:
        """
        Gửi cập nhật số dư tới client
        
        Args:
            computer_name: Tên máy
            new_balance: Số dư mới
            
        Returns:
            True nếu gửi thành công
        """
        return self.send_to_client(computer_name, {
            'type': ServerActions.BALANCE_UPDATE,
            'balance': new_balance,
            'timestamp': datetime.now().isoformat()
        })
    
    def broadcast_notification(self, title: str, content: str):
        """Gửi thông báo tới TẤT CẢ clients"""
        self.logger.info(f"📢 Broadcast: {title}")
        
        with self.clients_lock:
            for computer_name, client in self.clients.items():
                try:
                    client.send_message({
                        'type': ServerActions.NOTIFICATION,
                        'title': title,
                        'message': content,
                        'timestamp': datetime.now().isoformat()
                    })
                except:
                    pass
    
    def broadcast_promotion(self, title: str, content: str, discount_percent: int = 0):
        """Gửi khuyến mãi tới TẤT CẢ clients"""
        self.logger.info(f"🎁 Broadcast khuyến mãi: {title}")

        with self.clients_lock:
            for computer_name, client in self.clients.items():
                try:
                    client.send_message({
                        'type': ServerActions.PROMOTION,
                        'title': title,
                        'message': content,
                        'discount': discount_percent,
                        'timestamp': datetime.now().isoformat()
                    })
                except:
                    pass

    # ==================== CHAT ====================

    def send_message_to_client(self, computer_name: str, message: dict) -> bool:
        """
        Gửi tin nhắn chat tới một client cụ thể

        Args:
            computer_name: Tên máy
            message: Dict chứa tin nhắn

        Returns:
            True nếu gửi thành công
        """
        return self.send_to_client(computer_name, {
            'type': 'chat_message',
            **message,
            'timestamp': datetime.now().isoformat()
        })

    def get_online_computers(self) -> List[str]:
        """
        Lấy danh sách máy đang online

        Returns:
            Danh sách tên máy
        """
        with self.clients_lock:
            return list(self.clients.keys())

    def is_computer_online(self, computer_name: str) -> bool:
        """
        Kiểm tra máy có online không

        Args:
            computer_name: Tên máy

        Returns:
            True nếu online
        """
        with self.clients_lock:
            return computer_name in self.clients
    
    # ==================== THÔNG TIN HỆ THỐNG ====================
    
    def get_status(self) -> dict:
        """
        Lấy trạng thái server
        
        Returns:
            Dict chứa thông tin trạng thái
        """
        return {
            'running': self.running,
            'host': self.host,
            'port': self.port,
            'connected_clients': len(self.clients),
            'clients': list(self.clients.keys()),
            'uptime_start': datetime.now().isoformat()
        }
    
    def print_status(self):
        """In trạng thái server ra console"""
        print("\n" + "=" * 60)
        print("📊 TRẠNG THÁI SERVER")
        print("=" * 60)
        print(f"🟢 Trạng thái: {'ĐANG CHẠY' if self.running else 'ĐÃ DỪNG'}")
        print(f"📡 Listen: {self.host}:{self.port}")
        print(f"👥 Clients kết nối: {len(self.clients)}")
        
        if self.clients:
            print("\n📋 Danh sách máy trạm:")
            print("-" * 40)
            for i, computer_name in enumerate(self.clients.keys(), 1):
                print(f"  {i}. {computer_name}")
        else:
            print("\n  (Không có máy trạm kết nối)")
        
        print("=" * 60 + "\n")


# ---------------------------------------------------------------------------
# RealtimeServer — task 5.1 of the game-cafe-system-revamp spec.
# ---------------------------------------------------------------------------
# This is the new Socket.IO + aiohttp implementation that replaces the
# legacy ``SocketServer`` above as the system is migrated. The legacy class
# is kept untouched so that existing imports (``server_controller``,
# ``main_window``, ``giaodien_bridge``) keep working until tasks 5.7 / 9.x
# rewrite their call sites.
#
# Public surface (per task 5.1):
#   * Constructor accepts ``host`` and ``port`` (from ``ServerConfig``).
#   * Builds a ``socketio.AsyncServer(async_mode='aiohttp',
#     cors_allowed_origins='*')`` attached to an ``aiohttp.web.Application``.
#   * ``register_namespaces(client_ns, operator_ns)`` — receives namespace
#     classes from the outside (wired by tasks 5.7 / 9.x).
#   * ``emit_to_machine(mamay, event, data)`` / ``emit_to_customer`` /
#     ``emit_to_operators`` — targeted emit on the appropriate namespace.
#   * ``online_machines() -> set[int]`` / ``is_online(mamay) -> bool``.
#   * ``bind_machine(mamay, sid)`` / ``unbind_machine(mamay, sid)`` —
#     helpers used by namespace classes to maintain presence.
#   * ``start()`` / ``stop()`` async lifecycle methods compatible with the
#     ``qasync`` event loop used by the dashboard process.
# ---------------------------------------------------------------------------
import asyncio
from typing import Any, Dict, Optional, Set

from .leak_filter import assert_no_leak

try:  # pragma: no cover - import-time dependency check
    import socketio as _socketio
except Exception as exc:  # pragma: no cover
    _socketio = None
    _IMPORT_ERROR = exc
else:
    _IMPORT_ERROR = None

try:  # pragma: no cover - import-time dependency check
    from aiohttp import web as _aiohttp_web
except Exception as exc:  # pragma: no cover
    _aiohttp_web = None
    _AIOHTTP_IMPORT_ERROR = exc
else:
    _AIOHTTP_IMPORT_ERROR = None


def _machine_room(mamay: int) -> str:
    """Return the canonical Socket.IO room name for a machine."""
    return f"machine:{int(mamay)}"


def _customer_room(makhachhang: int) -> str:
    """Return the canonical Socket.IO room name for a customer fan-out."""
    return f"customer:{int(makhachhang)}"


class RealtimeServer:
    """Async Socket.IO server bound to ``/client`` and ``/operator`` namespaces.

    Skeleton implementation: connection / message handlers are not wired
    here — they are attached by namespace classes registered via
    :meth:`register_namespaces` in later tasks (5.7, 9.1, 9.2). Presence
    bookkeeping is exposed through :meth:`bind_machine` / :meth:`unbind_machine`
    so that whoever owns the connection lifecycle keeps the in-memory set
    in sync with reality.

    Notes
    -----
    * The design document (``design.md``) lists ``online_machines() -> list[int]``
      while task 5.1 explicitly asks for ``set[int]``. We honour the task
      contract (``set[int]``) and document the intent here so future readers
      do not get confused. A set also makes ``is_online`` an O(1) lookup.
    * Internal state is mutated only from the asyncio event loop, so a lock
      is not required around the dictionaries.
    """

    CLIENT_NAMESPACE: str = "/client"
    OPERATOR_NAMESPACE: str = "/operator"

    def __init__(
        self,
        host: str,
        port: int,
        *,
        sio: Optional[Any] = None,
        app: Optional[Any] = None,
    ) -> None:
        self.host = str(host)
        self.port = int(port)

        # ``sio`` / ``app`` are injectable so unit tests can substitute a
        # fake ``socketio.AsyncServer`` without spinning up the real stack.
        if sio is None:
            if _socketio is None:  # pragma: no cover - exercised only when
                # python-socketio is missing from the environment.
                raise RuntimeError(
                    "python-socketio is required to construct a RealtimeServer "
                    "without an injected ``sio`` instance"
                ) from _IMPORT_ERROR
            sio = _socketio.AsyncServer(
                async_mode="aiohttp",
                cors_allowed_origins="*",
            )

        if app is None:
            if _aiohttp_web is None:  # pragma: no cover
                raise RuntimeError(
                    "aiohttp is required to construct a RealtimeServer without "
                    "an injected ``app`` instance"
                ) from _AIOHTTP_IMPORT_ERROR
            app = _aiohttp_web.Application()

        self.sio = sio
        self.app = app

        # ``attach`` mounts the Socket.IO engine on the aiohttp app.
        # Both injected fakes and real instances expose ``attach``.
        attach = getattr(self.sio, "attach", None)
        if callable(attach):
            attach(self.app)

        # Presence bookkeeping. ``mamay -> set[sid]`` lets us tolerate
        # transient duplicate connections (e.g. during reconnect) without
        # marking a machine offline prematurely.
        self._machine_sids: Dict[int, Set[str]] = {}
        self._customer_sids: Dict[int, Set[str]] = {}
        self._online_machines: Set[int] = set()

        # aiohttp lifecycle handles populated by :meth:`start`.
        self._runner = None
        self._site = None
        self._started = False

    # ------------------------------------------------------------------
    # Namespace registration
    # ------------------------------------------------------------------
    def register_namespaces(self, client_ns: Any, operator_ns: Any) -> None:
        """Register the ``/client`` and ``/operator`` namespace handlers.

        Namespace classes (subclasses of ``socketio.AsyncNamespace``) are
        provided by tasks 5.7 (``client_namespace.py``) and 9.2
        (``operator_namespace.py``). We accept them as constructor-injected
        objects to keep this skeleton free of business logic.
        """
        self.sio.register_namespace(client_ns)
        self.sio.register_namespace(operator_ns)

    # ------------------------------------------------------------------
    # Presence helpers
    # ------------------------------------------------------------------
    async def bind_machine(self, mamay: int, sid: str) -> None:
        """Mark ``mamay`` as online and join the Socket.IO machine room."""
        if mamay is None or sid is None:
            return
        mamay_int = int(mamay)
        sids = self._machine_sids.setdefault(mamay_int, set())
        sids.add(sid)
        self._online_machines.add(mamay_int)
        try:
            await self.sio.enter_room(
                sid,
                _machine_room(mamay_int),
                namespace=self.CLIENT_NAMESPACE,
            )
        except Exception:
            # Joining a room must never abort the connection lifecycle.
            # Errors are surfaced through normal Socket.IO logging.
            pass

    async def unbind_machine(self, mamay: int, sid: str) -> None:
        """Remove ``sid`` from ``mamay``'s presence set; mark offline if last."""
        if mamay is None or sid is None:
            return
        mamay_int = int(mamay)
        sids = self._machine_sids.get(mamay_int)
        if sids is not None:
            sids.discard(sid)
            if not sids:
                self._machine_sids.pop(mamay_int, None)
                self._online_machines.discard(mamay_int)
        try:
            await self.sio.leave_room(
                sid,
                _machine_room(mamay_int),
                namespace=self.CLIENT_NAMESPACE,
            )
        except Exception:
            pass

    async def bind_customer(self, makhachhang: int, sid: str) -> None:
        """Join ``sid`` to the customer fan-out room (used by balance updates)."""
        if makhachhang is None or sid is None:
            return
        cust_int = int(makhachhang)
        sids = self._customer_sids.setdefault(cust_int, set())
        sids.add(sid)
        try:
            await self.sio.enter_room(
                sid,
                _customer_room(cust_int),
                namespace=self.CLIENT_NAMESPACE,
            )
        except Exception:
            pass

    async def unbind_customer(self, makhachhang: int, sid: str) -> None:
        """Leave the customer fan-out room for ``sid``."""
        if makhachhang is None or sid is None:
            return
        cust_int = int(makhachhang)
        sids = self._customer_sids.get(cust_int)
        if sids is not None:
            sids.discard(sid)
            if not sids:
                self._customer_sids.pop(cust_int, None)
        try:
            await self.sio.leave_room(
                sid,
                _customer_room(cust_int),
                namespace=self.CLIENT_NAMESPACE,
            )
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Targeted emit helpers
    # ------------------------------------------------------------------
    async def emit_to_machine(self, mamay: int, event: str, data: dict) -> None:
        """Emit ``event`` to the ``machine:<mamay>`` room on ``/client``.

        Wrapped by the :func:`assert_no_leak` guard (task 8.9, Req 13.3) so
        no ``BANGGIA`` column ever ships to a Client_App outside the
        explicitly allow-listed events.
        """
        assert_no_leak(event, data)
        await self.sio.emit(
            event,
            data,
            room=_machine_room(int(mamay)),
            namespace=self.CLIENT_NAMESPACE,
        )

    async def emit_to_customer(
        self, makhachhang: int, event: str, data: dict
    ) -> None:
        """Emit ``event`` to every client where ``makhachhang`` is logged in.

        Wrapped by the :func:`assert_no_leak` guard (task 8.9, Req 13.3).
        """
        assert_no_leak(event, data)
        await self.sio.emit(
            event,
            data,
            room=_customer_room(int(makhachhang)),
            namespace=self.CLIENT_NAMESPACE,
        )

    async def emit_to_operators(self, event: str, data: dict) -> None:
        """Broadcast ``event`` to every connected ``/operator`` socket."""
        await self.sio.emit(event, data, namespace=self.OPERATOR_NAMESPACE)

    # ------------------------------------------------------------------
    # Connection inspection
    # ------------------------------------------------------------------
    def online_machines(self) -> Set[int]:
        """Return a defensive copy of the currently online ``MAMAY`` set."""
        return set(self._online_machines)

    def is_online(self, mamay: int) -> bool:
        """Return ``True`` iff ``mamay`` has at least one bound ``sid``."""
        if mamay is None:
            return False
        return int(mamay) in self._online_machines

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def start(self) -> None:
        """Bring the aiohttp application up on ``host:port`` via ``TCPSite``.

        Idempotent: calling :meth:`start` on a started server is a no-op so
        the dashboard process can safely re-enter the lifecycle on hot reload.
        """
        if self._started:
            return
        if _aiohttp_web is None:  # pragma: no cover - dependency-time check
            raise RuntimeError(
                "aiohttp is required to start a RealtimeServer"
            ) from _AIOHTTP_IMPORT_ERROR

        self._runner = _aiohttp_web.AppRunner(self.app)
        await self._runner.setup()
        self._site = _aiohttp_web.TCPSite(self._runner, self.host, self.port)
        await self._site.start()
        self._started = True

    async def stop(self) -> None:
        """Gracefully shut the aiohttp server down. Safe to call multiple times."""
        # Stop the listening site first to refuse new connections.
        if self._site is not None:
            try:
                await self._site.stop()
            except Exception:
                pass
            self._site = None
        # Then tear the runner down so background tasks can finalise.
        if self._runner is not None:
            try:
                await self._runner.cleanup()
            except Exception:
                pass
            self._runner = None
        self._started = False
        # Drop presence bookkeeping so a restart begins from a clean slate.
        self._machine_sids.clear()
        self._customer_sids.clear()
        self._online_machines.clear()


# Backwards-compatible alias kept intentionally narrow: callers that need the
# legacy TCP behaviour continue to import ``SocketServer``; everything new
# imports ``RealtimeServer``.
__all__ = [
    "SocketServer",
    "RealtimeServer",
]
