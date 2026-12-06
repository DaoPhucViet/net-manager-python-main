"""
Test Socket Client - Test kết nối Client tới Server
Chạy script này sau khi test_server.py đã chạy
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import socket
import threading
import json
import time
import os
from pathlib import Path

# Load client config
_config_dir = Path(__file__).parent.parent / "client" / "config"
_env_path = _config_dir / ".env"

if _env_path.exists():
    with open(_env_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ[key.strip()] = value.strip()


def auto_find_server(timeout: float = 5):
    """
    Tự động tìm Server trong mạng bằng UDP Broadcast
    
    Returns:
        tuple (ip, port) hoặc None nếu không tìm thấy
    """
    from shared.auto_discovery import DiscoveryClient, DiscoveryServer
    
    print("🔍 Auto-discovering server on network...")
    
    # Thử tự động tìm
    try:
        client = DiscoveryClient()
        servers = client.discover(timeout=timeout)
        
        if servers:
            server = servers[0]
            print(f"✅ Auto-detected server: {server['server_name']}")
            print(f"   IP: {server['ip']}")
            print(f"   Port: {server['tcp_port']}")
            return server['ip'], server['tcp_port']
    except Exception as e:
        print(f"⚠️ Auto-discovery error: {e}")
    
    return None


# Get server IP - THỬ TỰ ĐỘNG TRƯỚC
SERVER_HOST = None
SERVER_PORT = int(os.getenv("CLIENT_SERVER_PORT", "9999"))

# Thử auto-discovery trước
auto_result = auto_find_server(timeout=5)
if auto_result:
    SERVER_HOST, SERVER_PORT = auto_result
else:
    # Fallback: đọc từ config
    SERVER_HOST = os.getenv("CLIENT_SERVER_HOST", "localhost")
    print(f"⚠️ No server found via auto-discovery, using config: {SERVER_HOST}:{SERVER_PORT}")


class SimpleSocketClient:
    """Socket Client đơn giản để test"""
    
    def __init__(self, host: str = "127.0.0.1", port: int = 9999):
        self.host = host
        self.port = port
        self.socket = None
        self.connected = False
        self.running = False
        self.computer_id = 1
        self.computer_name = "TEST-PC-01"
        
    def connect(self) -> bool:
        """Kết nối tới Server"""
        try:
            print(f"🔄 Connecting to {self.host}:{self.port}...")
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(10)
            self.socket.connect((self.host, self.port))
            self.connected = True
            self.running = True
            
            print("✅ Connected successfully!")
            
            # Đăng ký với Server
            self._send({
                'type': 'register',
                'computer_id': self.computer_id,
                'computer_name': self.computer_name
            })
            
            # Nhận phản hồi đăng ký
            response = self._receive()
            print(f"📨 Server: {response}")
            
            return True
            
        except Exception as e:
            print(f"❌ Connection failed: {e}")
            return False
    
    def login(self, username: str, password: str) -> dict:
        """Gửi yêu cầu đăng nhập"""
        message = {
            'type': 'login',
            'username': username,
            'password': password
        }
        
        print(f"\n📤 Sending login request...")
        print(f"   Username: {username}")
        print(f"   Password: {password}")
        
        self._send(message)
        
        # Nhận phản hồi
        response = self._receive()
        print(f"\n📨 Server response:")
        print(json.dumps(response, indent=2, ensure_ascii=False))
        
        return response
    
    def logout(self):
        """Đăng xuất"""
        message = {'type': 'logout'}
        self._send(message)
        response = self._receive()
        print(f"\n📨 Logout response: {response}")
        return response
    
    def heartbeat(self):
        """Gửi heartbeat"""
        self._send({'type': 'heartbeat'})
        try:
            response = self._receive()
            print(f"📨 Heartbeat ACK: {response}")
        except:
            print("📨 Heartbeat timeout")
    
    def _send(self, message: dict):
        """Gửi message tới Server"""
        try:
            data = json.dumps(message).encode('utf-8')
            self.socket.sendall(data)
        except Exception as e:
            print(f"❌ Send error: {e}")
    
    def _receive(self) -> dict:
        """Nhận message từ Server"""
        data = self.socket.recv(4096)
        return json.loads(data.decode('utf-8'))
    
    def close(self):
        """Đóng kết nối"""
        self.running = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass


def print_menu():
    print("""
╔══════════════════════════════════════════════════════════╗
║     🎮 SOCKET CLIENT TEST - Game Cafe Manager          ║
╠══════════════════════════════════════════════════════════╣
║  1. Login (admin / admin123)                          ║
║  2. Login (user1 / 123456)                            ║
║  3. Login (user2 / 123456)                            ║
║  4. Login (wrong password)                             ║
║  5. Heartbeat                                          ║
║  6. Logout                                             ║
║  0. Exit                                               ║
╚══════════════════════════════════════════════════════════╝
""")


def main():
    print(f"\n🔌 Connecting to Server: {SERVER_HOST}:{SERVER_PORT}")
    client = SimpleSocketClient(host=SERVER_HOST, port=SERVER_PORT)
    
    # Kết nối
    if not client.connect():
        print("\n❌ Cannot connect to server!")
        print("   Make sure test_server.py is running first.")
        return
    
    print("\n" + "=" * 60)
    print("✅ Connected to Server - Ready to test!")
    print("=" * 60)
    
    while True:
        print_menu()
        choice = input("Select option: ").strip()
        
        if choice == '1':
            client.login('admin', 'admin123')
        elif choice == '2':
            client.login('user1', '123456')
        elif choice == '3':
            client.login('user2', '123456')
        elif choice == '4':
            client.login('admin', 'wrongpassword')
        elif choice == '5':
            client.heartbeat()
        elif choice == '6':
            client.logout()
        elif choice == '0':
            print("\n👋 Goodbye!")
            break
        else:
            print("❌ Invalid option!")
        
        print("\n" + "-" * 60)
    
    client.close()


if __name__ == "__main__":
    main()
