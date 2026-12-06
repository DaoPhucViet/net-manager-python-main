"""
Test Socket Server - Test kết nối Server-Client
Chạy script này trước, sau đó chạy test_client.py ở máy khác
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import socket
import threading
import json
import time


class SimpleSocketServer:
    """Socket Server đơn giản để test"""
    
    def __init__(self, host: str = "0.0.0.0", port: int = 9999):
        self.host = host
        self.port = port
        self.socket = None
        self.running = False
        self.clients = []
        
    def start(self):
        """Khởi động Server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.bind((self.host, self.port))
            self.socket.listen(5)
            self.running = True
            
            print(f"""
╔══════════════════════════════════════════════════════════╗
║          🖥️  SIMPLE SOCKET SERVER TEST                 ║
╠══════════════════════════════════════════════════════════╣
║  Server listening on: {self.host}:{self.port}                      ║
║  Waiting for clients to connect...                       ║
╚══════════════════════════════════════════════════════════╝
""")
            
            while self.running:
                try:
                    self.socket.settimeout(1.0)
                    try:
                        client_socket, address = self.socket.accept()
                        print(f"✅ Client connected from: {address}")
                        self._handle_client(client_socket, address)
                    except socket.timeout:
                        continue
                        
                except Exception as e:
                    if self.running:
                        print(f"❌ Error: {e}")
                    
        except Exception as e:
            print(f"❌ Server error: {e}")
        finally:
            self.stop()
    
    def _handle_client(self, client_socket: socket.socket, address: tuple):
        """Xử lý client trong thread riêng"""
        thread = threading.Thread(
            target=self._client_handler,
            args=(client_socket, address),
            daemon=True
        )
        thread.start()
    
    def _client_handler(self, client_socket: socket.socket, address: tuple):
        """Handler cho mỗi client"""
        try:
            while self.running:
                try:
                    data = client_socket.recv(4096)
                    if not data:
                        break
                    
                    message = json.loads(data.decode('utf-8'))
                    print(f"📨 From {address}: {message.get('type', 'unknown')}")
                    
                    # Xử lý các message types
                    msg_type = message.get('type')
                    
                    if msg_type == 'register':
                        # Phản hồi đăng ký
                        response = {
                            'type': 'registered',
                            'computer_id': message.get('computer_id'),
                            'status': 'success'
                        }
                        client_socket.send(json.dumps(response).encode('utf-8'))
                        print(f"✅ Client registered: {message.get('computer_name')}")
                    
                    elif msg_type == 'login':
                        # Xử lý đăng nhập - Test accounts
                        username = message.get('data', {}).get('username') or message.get('username')
                        password = message.get('data', {}).get('password') or message.get('password')
                        
                        print(f"   Login attempt: {username}")
                        
                        if username == 'admin' and password == 'admin123':
                            response = {
                                'id': message.get('id'),
                                'type': 'RESPONSE',
                                'action': 'LOGIN',
                                'status': 'success',
                                'data': {
                                    'customer_id': 1,
                                    'customer_name': 'Quản trị viên',
                                    'balance': 100000,
                                    'customer_type': 'ADMIN'
                                }
                            }
                        elif username == 'user1' and password == '123456':
                            response = {
                                'id': message.get('id'),
                                'type': 'RESPONSE',
                                'action': 'LOGIN',
                                'status': 'success',
                                'data': {
                                    'customer_id': 2,
                                    'customer_name': 'Nguyễn Văn A',
                                    'balance': 100000,
                                    'customer_type': 'THÀNH VIÊN'
                                }
                            }
                        elif username == 'user2' and password == '123456':
                            response = {
                                'id': message.get('id'),
                                'type': 'RESPONSE',
                                'action': 'LOGIN',
                                'status': 'success',
                                'data': {
                                    'customer_id': 3,
                                    'customer_name': 'Trần Thị B',
                                    'balance': 100000,
                                    'customer_type': 'VIP'
                                }
                            }
                        else:
                            response = {
                                'id': message.get('id'),
                                'type': 'RESPONSE',
                                'action': 'LOGIN',
                                'status': 'error',
                                'message': 'Tên đăng nhập hoặc mật khẩu không đúng'
                            }
                        
                        client_socket.send((json.dumps(response, ensure_ascii=False) + '\n').encode('utf-8'))
                        print(f"📤 Login response: {response.get('status')}")
                    
                    elif msg_type == 'heartbeat':
                        response = {'type': 'heartbeat_ack'}
                        client_socket.send(json.dumps(response).encode('utf-8'))
                    
                    elif msg_type == 'logout':
                        response = {'type': 'logout_response', 'status': 'success'}
                        client_socket.send(json.dumps(response).encode('utf-8'))
                        print(f"📤 User logged out")
                
                except socket.timeout:
                    continue
                except json.JSONDecodeError:
                    print(f"❌ Invalid JSON from {address}")
                except Exception as e:
                    print(f"❌ Handler error: {e}")
                    break
                    
        except Exception as e:
            print(f"❌ Client {address} error: {e}")
        finally:
            try:
                client_socket.close()
            except:
                pass
            print(f"📡 Client disconnected: {address}")
    
    def stop(self):
        """Dừng Server"""
        self.running = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        print("\n🛑 Server stopped")


def main():
    print("""
╔══════════════════════════════════════════════════════════╗
║     🚀 SOCKET SERVER TEST - Game Cafe Manager           ║
╠══════════════════════════════════════════════════════════╣
║  Test accounts:                                         ║
║    - admin / admin123                                   ║
║    - user1 / 123456                                     ║
║    - user2 / 123456                                     ║
╠══════════════════════════════════════════════════════════╣
║  1. Chạy script này trước (sẽ hiển thị "listening")   ║
║  2. Chạy test_client.py ở máy khác hoặc cùng máy      ║
║  3. Server sẽ nhận kết nối và hiển thị log            ║
╚══════════════════════════════════════════════════════════╝
""")
    
    server = SimpleSocketServer(host="0.0.0.0", port=9999)
    
    try:
        server.start()
    except KeyboardInterrupt:
        print("\n\n🛑 Shutting down...")
        server.stop()


if __name__ == "__main__":
    main()
