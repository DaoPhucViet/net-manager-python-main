"""
Socket Server - Xử lý kết nối từ Client
"""
import socket
import threading
import json
import time
from typing import Dict, Optional, Callable
from datetime import datetime


class ClientHandler(threading.Thread):
    """Xử lý kết nối từ một Client"""
    
    def __init__(self, client_socket: socket.socket, client_address: tuple, server: 'SocketServer'):
        super().__init__(daemon=True)
        self.socket = client_socket
        self.address = client_address
        self.server = server
        self.computer_id: Optional[int] = None
        self.computer_name: Optional[str] = None
        self.running = True
        
    def run(self):
        """Lắng nghe messages từ Client"""
        print(f"📡 Client connected: {self.address}")
        
        # Thông báo cho UI
        if self.server.on_client_connected:
            self.server.on_client_connected(self)
        
        while self.running:
            try:
                data = self.socket.recv(4096)
                if not data:
                    break
                    
                message = json.loads(data.decode('utf-8'))
                self._handle_message(message)
                
            except json.JSONDecodeError:
                print(f"❌ Invalid JSON from {self.address}")
            except ConnectionResetError:
                break
            except Exception as e:
                print(f"❌ Error: {e}")
                break
        
        self._cleanup()
    
    def _handle_message(self, message: dict):
        """Xử lý message từ Client"""
        msg_type = message.get('type')
        
        if msg_type == 'register':
            self.computer_id = message.get('computer_id')
            self.computer_name = message.get('computer_name')
            self.server.register_client(self)
            
            # Thông báo cho UI khi client đăng ký
            if self.server.on_client_registered:
                self.server.on_client_registered(self)
            
            self._send({'type': 'registered', 'computer_id': self.computer_id})
            print(f"✅ Client registered: {self.computer_name} (ID: {self.computer_id})")
            
        elif msg_type == 'heartbeat':
            self._send({'type': 'heartbeat_ack'})
            
        elif msg_type == 'login':
            self._handle_login(message)
            
        elif msg_type == 'logout':
            self._handle_logout(message)
    
    def _handle_login(self, message: dict):
        """Xử lý đăng nhập và tự động tạo phiên chơi"""
        username = message.get('username')
        password = message.get('password')
        computer_id = message.get('computer_id')  # Lấy từ client
        
        try:
            from server.app.services.auth_service import AuthService
            auth_service = AuthService()
            result = auth_service.login(username, password)
            
            # Nếu đăng nhập thành công → tự động tạo phiên chơi
            if result.get('status') == 'success':
                customer_data = result.get('data', {})
                customer_id = customer_data.get('MAKHACHHANG')
                
                if customer_id and computer_id:
                    # Tạo phiên chơi tự động
                    from server.app.services.session_service import SessionService
                    session_service = SessionService()
                    
                    # Kiểm tra máy có trống không
                    from server.app.repositories import ComputerRepository
                    comp_repo = ComputerRepository()
                    computer = comp_repo.get_by_id(computer_id)
                    
                    if computer and computer.get('TRANGTHAI') == 'TRỐNG':
                        session_result = session_service.start_session(
                            computer_id=computer_id,
                            customer_id=customer_id
                        )
                        
                        if session_result.get('status') == 'success':
                            session_data = session_result.get('data', {})
                            result['data']['session'] = {
                                'session_id': session_data.get('session_id'),
                                'computer_name': session_data.get('computer_name'),
                                'computer_type': session_data.get('computer_type'),
                                'price_per_hour': session_data.get('price_per_hour'),
                                'balance': session_data.get('balance'),
                                'start_time': session_data.get('start_time')
                            }
                            result['message'] = result.get('message', '') + ' | Đã bắt đầu phiên chơi!'
                            
                            # Emit signal để cập nhật Dashboard
                            if self.server and hasattr(self.server, 'server_controller'):
                                self.server.server_controller.refresh_sessions()
                        else:
                            result['session_error'] = session_result.get('message')
            
            self._send({
                'type': 'login_response',
                'status': result.get('status'),
                'message': result.get('message'),
                'data': result.get('data')
            })
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._send({
                'type': 'login_response',
                'status': 'error',
                'message': str(e)
            })
    
    def _handle_logout(self, message: dict):
        """Xử lý đăng xuất và tự động kết thúc phiên chơi"""
        username = message.get('username', '')
        computer_id = message.get('computer_id')
        
        try:
            # Tự động kết thúc phiên chơi nếu có
            if computer_id:
                from server.app.repositories import SessionRepository
                session_repo = SessionRepository()
                
                active_session = session_repo.get_active_session_by_computer(computer_id)
                if active_session:
                    from server.app.services.session_service import SessionService
                    session_service = SessionService()
                    end_result = session_service.end_session(active_session.get('MAPHIEN'))
                    
                    if end_result.get('status') == 'success':
                        print(f"✅ Auto ended session {active_session.get('MAPHIEN')} for {username}")
                        # Emit signal để cập nhật Dashboard
                        if self.server and hasattr(self.server, 'server_controller'):
                            self.server.server_controller.refresh_sessions()
            
            self._send({
                'type': 'logout_response',
                'status': 'success',
                'message': 'Đã đăng xuất và kết thúc phiên chơi!'
            })
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._send({
                'type': 'logout_response',
                'status': 'success'  # Vẫn trả success vì logout vẫn thành công
            })
    
    def _send(self, message: dict):
        """Gửi message tới Client"""
        try:
            self.socket.sendall(json.dumps(message).encode('utf-8'))
        except:
            pass
    
    def send_command(self, command: dict):
        """Gửi lệnh từ Server tới Client"""
        self._send(command)
    
    def _cleanup(self):
        """Dọn dẹp khi Client ngắt kết nối"""
        self.running = False
        self.server.unregister_client(self)
        
        # Thông báo cho UI khi client ngắt
        if self.server.on_client_disconnected:
            self.server.on_client_disconnected(self)
        
        try:
            self.socket.close()
        except:
            pass
        print(f"📡 Client disconnected: {self.address}")
    
    def stop(self):
        """Dừng handler"""
        self.running = False
        try:
            self.socket.close()
        except:
            pass


class SocketServer:
    """Socket Server chính"""
    
    def __init__(self, host: str = '0.0.0.0', port: int = 9999):
        self.host = host
        self.port = port
        self.socket: Optional[socket.socket] = None
        self.clients: Dict[int, ClientHandler] = {}  # computer_id -> ClientHandler
        self.running = False
        self._lock = threading.Lock()
        
        # Callbacks cho UI
        self.on_client_connected: Optional[Callable] = None
        self.on_client_disconnected: Optional[Callable] = None
        self.on_client_registered: Optional[Callable] = None
        
    def start(self):
        """Khởi động Server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.bind((self.host, self.port))
            self.socket.listen(5)
            self.running = True
            
            print(f"🔌 Socket Server listening on {self.host}:{self.port}")
            
            while self.running:
                try:
                    client_socket, address = self.socket.accept()
                    handler = ClientHandler(client_socket, address, self)
                    handler.start()
                except:
                    break
                    
        except Exception as e:
            print(f"❌ Socket Server error: {e}")
        finally:
            self.stop()
    
    def stop(self):
        """Dừng Server"""
        self.running = False
        with self._lock:
            for handler in self.clients.values():
                handler.stop()
            self.clients.clear()
        
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        print("🔌 Socket Server stopped")
    
    def register_client(self, handler: ClientHandler):
        """Đăng ký Client"""
        with self._lock:
            if handler.computer_id:
                self.clients[handler.computer_id] = handler
    
    def unregister_client(self, handler: ClientHandler):
        """Hủy đăng ký Client"""
        with self._lock:
            if handler.computer_id and handler.computer_id in self.clients:
                del self.clients[handler.computer_id]
    
    def send_to_client(self, computer_id: int, command: dict):
        """Gửi lệnh tới một Client cụ thể"""
        with self._lock:
            if computer_id in self.clients:
                self.clients[computer_id].send_command(command)
                return True
        return False
    
    def broadcast(self, command: dict):
        """Gửi lệnh tới tất cả Clients"""
        with self._lock:
            for handler in self.clients.values():
                handler.send_command(command)
    
    def get_client_count(self) -> int:
        """Lấy số lượng client đang kết nối"""
        return len(self.clients)
    
    def get_all_clients(self) -> list:
        """Lấy danh sách tất cả clients"""
        with self._lock:
            return [
                {
                    'computer_id': h.computer_id,
                    'computer_name': h.computer_name,
                    'address': h.address
                }
                for h in self.clients.values()
                if h.computer_id is not None
            ]


# Singleton instance
_server_instance: Optional[SocketServer] = None


def get_socket_server() -> SocketServer:
    """Lấy instance của Socket Server"""
    global _server_instance
    if _server_instance is None:
        _server_instance = SocketServer()
    return _server_instance


def start_socket_server(host: str = '0.0.0.0', port: int = 9999):
    """Khởi động Socket Server trong thread riêng"""
    server = get_socket_server()
    server.host = host
    server.port = port
    thread = threading.Thread(target=server.start, daemon=True)
    thread.start()
    return server
