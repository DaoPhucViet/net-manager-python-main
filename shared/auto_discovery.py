"""
Auto Discovery Module - Tự động phát hiện Server trong mạng
Sử dụng UDP Broadcast để Server tự thông báo IP cho Clients
"""
import socket
import struct
import json
import threading
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Cấu hình
DISCOVERY_PORT = 9998  # Port UDP cho việc broadcast (khác với port TCP 9999)
DISCOVERY_MESSAGE = "GAME_SERVER_DISCOVER"
BROADCAST_INTERVAL = 3  # Giây giữa mỗi broadcast
BROADCAST_ADDRESS = "255.255.255.255"  # Broadcast address
DISCOVERY_TIMEOUT = 5  # Thời gian chờ phản hồi từ Server


class DiscoveryServer:
    """Server phát hiện - Broadcast thông tin Server lên mạng"""
    
    def __init__(self, tcp_port: int = 9999, server_name: str = "Game Cafe Server"):
        self.tcp_port = tcp_port
        self.server_name = server_name
        self.socket: socket.socket = None
        self.running = False
        self._thread: threading.Thread = None
        self._local_ip = self._get_local_ip()
    
    def _get_local_ip(self) -> str:
        """Lấy IP local của máy"""
        try:
            # Kết nối tới 8.8.8.8 để xác định IP local
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"
    
    def start(self):
        """Bắt đầu broadcast thông tin Server"""
        if self.running:
            return
        
        try:
            # Tạo UDP socket cho broadcast
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            
            # Set timeout để có thể thoát
            self.socket.settimeout(1)
            
            self.running = True
            self._thread = threading.Thread(target=self._broadcast_loop, daemon=True)
            self._thread.start()
            
            logger.info(f"🎯 Discovery Server started on UDP {DISCOVERY_PORT}")
            logger.info(f"   Broadcasting to: {BROADCAST_ADDRESS}:{DISCOVERY_PORT}")
            logger.info(f"   Server IP: {self._local_ip}:{self.tcp_port}")
            
        except Exception as e:
            logger.error(f"❌ Failed to start Discovery Server: {e}")
            self.running = False
    
    def _broadcast_loop(self):
        """Vòng lặp broadcast định kỳ"""
        while self.running:
            try:
                # Tạo message
                message = {
                    "type": DISCOVERY_MESSAGE,
                    "server_name": self.server_name,
                    "ip": self._local_ip,
                    "tcp_port": self.tcp_port,
                    "timestamp": time.time()
                }
                
                # Broadcast
                self.socket.sendto(
                    json.dumps(message).encode('utf-8'),
                    (BROADCAST_ADDRESS, DISCOVERY_PORT)
                )
                
                logger.debug(f"📡 Broadcast: {self._local_ip}:{self.tcp_port}")
                
            except Exception as e:
                logger.error(f"❌ Broadcast error: {e}")
            
            # Chờ interval
            for _ in range(int(BROADCAST_INTERVAL * 10)):
                if not self.running:
                    break
                time.sleep(0.1)
    
    def stop(self):
        """Dừng broadcast"""
        self.running = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        logger.info("🛑 Discovery Server stopped")


class DiscoveryClient:
    """Client phát hiện - Tìm Server trong mạng"""
    
    def __init__(self):
        self.socket: socket.socket = None
        self.found_servers: list = []
        self._thread: threading.Thread = None
        self.running = False
    
    def _get_local_ip(self) -> str:
        """Lấy IP local của máy"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"
    
    def _listen_for_servers(self):
        """Lắng nghe phản hồi từ Server"""
        while self.running:
            try:
                data, addr = self.socket.recvfrom(4096)
                message = json.loads(data.decode('utf-8'))
                
                if message.get("type") == DISCOVERY_MESSAGE:
                    server_info = {
                        "ip": message.get("ip"),
                        "tcp_port": message.get("tcp_port"),
                        "server_name": message.get("server_name"),
                        "addr": addr[0]  # IP thực nhận được
                    }
                    
                    # Kiểm tra xem đã có server này chưa
                    if server_info not in self.found_servers:
                        self.found_servers.append(server_info)
                        logger.info(f"✅ Found Server: {server_info['server_name']} at {server_info['ip']}:{server_info['tcp_port']}")
                        
            except socket.timeout:
                continue
            except Exception as e:
                if self.running:
                    logger.debug(f"Listen error: {e}")
    
    def discover(self, timeout: float = DISCOVERY_TIMEOUT) -> list:
        """
        Tìm Server trong mạng
        
        Args:
            timeout: Thời gian chờ (giây)
            
        Returns:
            List các Server được tìm thấy
        """
        self.found_servers = []
        self.running = True
        
        try:
            # Tạo UDP socket
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.settimeout(0.5)
            
            # Bind để nhận broadcast
            try:
                self.socket.bind(("", DISCOVERY_PORT))
            except OSError:
                # Port có thể đã được bind, thử port khác
                self.socket.bind(("", 0))
            
            logger.info(f"🔍 Searching for servers on UDP {DISCOVERY_PORT}...")
            
            # Bắt đầu listen trong thread riêng
            self._thread = threading.Thread(target=self._listen_for_servers, daemon=True)
            self._thread.start()
            
            # Gửi request broadcast
            request = {"type": "DISCOVER_REQUEST", "timestamp": time.time()}
            self.socket.sendto(
                json.dumps(request).encode('utf-8'),
                (BROADCAST_ADDRESS, DISCOVERY_PORT)
            )
            
            # Chờ kết quả
            start_time = time.time()
            while time.time() - start_time < timeout:
                time.sleep(0.5)
                
                # Kiểm tra server nào online
                for server in self.found_servers.copy():
                    # Ping server để verify
                    if self._verify_server(server):
                        logger.info(f"✅ Verified Server: {server['server_name']} at {server['ip']}:{server['tcp_port']}")
                    else:
                        self.found_servers.remove(server)
            
        except Exception as e:
            logger.error(f"❌ Discovery error: {e}")
        finally:
            self.stop()
        
        return self.found_servers
    
    def _verify_server(self, server: dict) -> bool:
        """Kiểm tra server có thực sự online không"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2)
            sock.connect((server['ip'], server['tcp_port']))
            sock.close()
            return True
        except:
            return False
    
    def stop(self):
        """Dừng discovery"""
        self.running = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass


def find_server(timeout: float = DISCOVERY_TIMEOUT) -> dict:
    """
    Hàm tiện ích: Tìm Server đầu tiên
    
    Args:
        timeout: Thời gian chờ (giây)
        
    Returns:
        Dict với ip và tcp_port của Server, hoặc None nếu không tìm thấy
    """
    client = DiscoveryClient()
    servers = client.discover(timeout)
    
    if servers:
        return servers[0]  # Trả về server đầu tiên tìm được
    
    return None


# Test nếu chạy trực tiếp
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--server":
        # Chạy ở chế độ Server
        print("🎮 Starting Discovery Server...")
        server = DiscoveryServer(tcp_port=9999, server_name="Test Game Cafe")
        server.start()
        
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n🛑 Stopping...")
            server.stop()
    else:
        # Chạy ở chế độ Client
        print("🔍 Searching for servers...")
        result = find_server(timeout=5)
        
        if result:
            print(f"\n✅ Found Server!")
            print(f"   Name: {result['server_name']}")
            print(f"   IP: {result['ip']}")
            print(f"   Port: {result['tcp_port']}")
        else:
            print("\n❌ No server found")
