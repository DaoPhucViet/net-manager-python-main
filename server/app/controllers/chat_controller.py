"""
Chat Controller - Quản lý chat giữa Server Admin và Client
"""
from PyQt6.QtCore import QObject, pyqtSignal
from typing import Dict, List, Optional
from datetime import datetime
import json
import os


class ChatController(QObject):
    """
    Controller cho trang Chat - Giao tiếp với khách hàng
    
    Signals:
        message_received: Khi nhận tin nhắn mới (computer_name, message)
        messages_updated: Khi danh sách tin nhắn thay đổi
        computer_selected: Khi chọn máy để chat
    """
    
    message_received = pyqtSignal(str, dict)      # computer_name, message
    messages_updated = pyqtSignal(list)            # all messages
    computer_selected = pyqtSignal(str)            # computer_name
    
    def __init__(self, socket_server=None):
        super().__init__()
        self._socket_server = socket_server
        self._current_computer: Optional[str] = None
        
        # Lưu trữ tin nhắn theo máy
        # { "PC-01": [{"from": "admin", "msg": "...", "time": "..."}] }
        self._chat_history: Dict[str, List[Dict]] = {}
        
        # Lưu file
        self._chat_file = "chat_history.json"
        
        # Load chat history từ file
        self._load_history()
    
    def set_socket_server(self, socket_server):
        """Thiết lập socket server để gửi nhận tin nhắn"""
        self._socket_server = socket_server
    
    # ==================== QUẢN LÝ TIN NHẮN ====================
    
    def send_message(self, computer_name: str, message: str) -> bool:
        """
        Gửi tin nhắn tới một máy client
        
        Args:
            computer_name: Tên máy cần gửi
            message: Nội dung tin nhắn
            
        Returns:
            True nếu gửi thành công
        """
        if not computer_name or not message:
            return False
        
        # Tạo message object
        msg_obj = {
            "from": "admin",
            "msg": message,
            "time": datetime.now().strftime("%H:%M:%S"),
            "timestamp": datetime.now().isoformat()
        }
        
        # Lưu vào history
        self._add_message(computer_name, msg_obj)
        
        # Gửi qua socket
        if self._socket_server:
            return self._socket_server.send_message_to_client(
                computer_name,
                {"type": "chat_message", "data": msg_obj}
            )
        
        return True
    
    def receive_message(self, computer_name: str, message: str) -> bool:
        """
        Nhận tin nhắn từ client
        
        Args:
            computer_name: Tên máy gửi
            message: Nội dung tin nhắn
            
        Returns:
            True nếu nhận thành công
        """
        msg_obj = {
            "from": "client",
            "msg": message,
            "time": datetime.now().strftime("%H:%M:%S"),
            "timestamp": datetime.now().isoformat()
        }
        
        # Lưu vào history
        self._add_message(computer_name, msg_obj)
        
        # Emit signal
        self.message_received.emit(computer_name, msg_obj)
        
        return True
    
    def _add_message(self, computer_name: str, message: Dict):
        """Thêm tin nhắn vào history"""
        if computer_name not in self._chat_history:
            self._chat_history[computer_name] = []
        
        self._chat_history[computer_name].append(message)
        
        # Giới hạn 100 tin nhắn mỗi máy
        if len(self._chat_history[computer_name]) > 100:
            self._chat_history[computer_name] = self._chat_history[computer_name][-100:]
        
        # Lưu file
        self._save_history()
        
        # Emit signal
        self.messages_updated.emit(self.get_all_messages())
    
    # ==================== QUẢN LÝ MÁY ====================
    
    def select_computer(self, computer_name: str):
        """
        Chọn máy để chat
        
        Args:
            computer_name: Tên máy cần chọn
        """
        self._current_computer = computer_name
        self.computer_selected.emit(computer_name)
    
    def get_current_computer(self) -> Optional[str]:
        """Lấy máy đang được chọn"""
        return self._current_computer
    
    def get_online_computers(self) -> List[str]:
        """Lấy danh sách máy đang online"""
        if self._socket_server:
            return self._socket_server.get_online_computers()
        return list(self._chat_history.keys())
    
    def get_computer_unread_count(self, computer_name: str) -> int:
        """
        Đếm số tin nhắn chưa đọc của một máy
        
        Args:
            computer_name: Tên máy
            
        Returns:
            Số tin nhắn chưa đọc
        """
        if computer_name not in self._chat_history:
            return 0
        
        messages = self._chat_history[computer_name]
        unread = sum(1 for m in messages if m.get("from") == "client" and not m.get("read", False))
        return unread
    
    def mark_as_read(self, computer_name: str):
        """Đánh dấu tất cả tin nhắn đã đọc"""
        if computer_name in self._chat_history:
            for msg in self._chat_history[computer_name]:
                msg["read"] = True
            self._save_history()
    
    # ==================== LẤY DỮ LIỆU ====================
    
    def get_messages(self, computer_name: str) -> List[Dict]:
        """
        Lấy lịch sử chat với một máy
        
        Args:
            computer_name: Tên máy
            
        Returns:
            Danh sách tin nhắn
        """
        return self._chat_history.get(computer_name, [])
    
    def get_all_messages(self) -> List[Dict]:
        """
        Lấy tất cả tin nhắn (dạng gộp)
        
        Returns:
            Danh sách tất cả tin nhắn với thông tin máy
        """
        all_messages = []
        for computer_name, messages in self._chat_history.items():
            for msg in messages:
                all_messages.append({
                    "computer": computer_name,
                    **msg
                })
        
        # Sắp xếp theo thời gian
        all_messages.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return all_messages
    
    def get_recent_conversations(self, limit: int = 10) -> List[Dict]:
        """
        Lấy các cuộc trò chuyện gần đây
        
        Args:
            limit: Số lượng cuộc trò chuyện
            
        Returns:
            Danh sách cuộc trò chuyện với thông tin tổng hợp
        """
        conversations = []
        
        for computer_name, messages in self._chat_history.items():
            if messages:
                last_msg = messages[-1]
                unread = sum(1 for m in messages if m.get("from") == "client" and not m.get("read", False))
                
                conversations.append({
                    "computer": computer_name,
                    "last_message": last_msg.get("msg", ""),
                    "last_time": last_msg.get("time", ""),
                    "unread_count": unread,
                    "total_messages": len(messages)
                })
        
        # Sắp xếp theo thời gian tin nhắn gần nhất
        conversations.sort(
            key=lambda x: x.get("last_time", ""),
            reverse=True
        )
        
        return conversations[:limit]
    
    # ==================== LƯU/TRỮ ====================
    
    def _save_history(self):
        """Lưu lịch sử chat vào file"""
        try:
            with open(self._chat_file, 'w', encoding='utf-8') as f:
                json.dump(self._chat_history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[ChatController] Lỗi lưu history: {e}")
    
    def _load_history(self):
        """Load lịch sử chat từ file"""
        try:
            if os.path.exists(self._chat_file):
                with open(self._chat_file, 'r', encoding='utf-8') as f:
                    self._chat_history = json.load(f)
        except Exception as e:
            print(f"[ChatController] Lỗi load history: {e}")
            self._chat_history = {}
    
    def clear_history(self, computer_name: str = None):
        """
        Xóa lịch sử chat
        
        Args:
            computer_name: Nếu None, xóa tất cả. Nếu có, xóa theo máy
        """
        if computer_name:
            if computer_name in self._chat_history:
                self._chat_history[computer_name] = []
        else:
            self._chat_history = {}
        
        self._save_history()
        self.messages_updated.emit(self.get_all_messages())
    
    def export_history(self, computer_name: str, file_path: str) -> bool:
        """
        Xuất lịch sử chat ra file
        
        Args:
            computer_name: Tên máy
            file_path: Đường dẫn file xuất
            
        Returns:
            True nếu xuất thành công
        """
        try:
            messages = self.get_messages(computer_name)
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(f"# Lịch sử chat với {computer_name}\n")
                f.write(f"# Xuất lúc: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("=" * 50 + "\n\n")
                
                for msg in messages:
                    sender = "Admin" if msg.get("from") == "admin" else computer_name
                    f.write(f"[{msg.get('time', '')}] {sender}: {msg.get('msg', '')}\n")
            
            return True
        except Exception as e:
            print(f"[ChatController] Lỗi export: {e}")
            return False
