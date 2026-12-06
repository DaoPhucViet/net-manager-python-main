"""
Session Model - Phiên chơi (PHIENCHOI)
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional
from .base_model import BaseModel


@dataclass
class Session(BaseModel):
    """Model cho bảng PHIENCHOI"""
    
    maphien: Optional[int] = None
    makhachhang: Optional[int] = None
    mamay: Optional[int] = None
    thoigianbatdau: Optional[datetime] = None
    thoigianketthuc: Optional[datetime] = None
    tongthoigianphut: int = 0
    dongiagio: float = 0.0
    thanhtien: float = 0.0
    trangthai: str = "ĐANG CHƠI"
    
    # Computed/virtual fields (not in DB)
    customer_name: Optional[str] = None
    computer_name: Optional[str] = None
    
    @property
    def is_active(self) -> bool:
        """Kiểm tra phiên có đang hoạt động không"""
        return self.trangthai == "ĐANG CHƠI"
    
    @property
    def is_ended(self) -> bool:
        """Kiểm tra phiên đã kết thúc chưa"""
        return self.trangthai in ("ĐÃ KẾT THÚC", "ĐÃ HỦY")
    
    def calculate_time(self, current_time: Optional[datetime] = None) -> int:
        """Tính thời gian đã chơi tính bằng phút"""
        if self.thoigianbatdau is None:
            return 0
        
        end_time = self.thoigianketthuc or current_time or datetime.now()
        delta = end_time - self.thoigianbatdau
        return int(delta.total_seconds() // 60)
    
    def calculate_cost(self, current_time: Optional[datetime] = None) -> float:
        """Tính tiền dựa trên thời gian thực"""
        minutes = self.calculate_time(current_time)
        hours = minutes / 60.0
        return round(hours * self.dongiagio, 2)
    
    def get_elapsed_time_display(self, current_time: Optional[datetime] = None) -> str:
        """Lấy thời gian đã chơi dạng string HH:MM:SS"""
        if self.thoigianbatdau is None:
            return "00:00:00"
        
        end_time = self.thoigianketthuc or current_time or datetime.now()
        delta = end_time - self.thoigianbatdau
        
        hours = int(delta.total_seconds() // 3600)
        minutes = int((delta.total_seconds() % 3600) // 60)
        seconds = int(delta.total_seconds() % 60)
        
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    
    def end(self, end_time: Optional[datetime] = None) -> None:
        """Kết thúc phiên chơi"""
        self.thoigianketthuc = end_time or datetime.now()
        self.tongthoigianphut = self.calculate_time(self.thoigianketthuc)
        self.thanhtien = round((self.tongthoigianphut / 60) * self.dongiagio, 2)
        self.trangthai = "ĐÃ KẾT THÚC"
