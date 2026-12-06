"""
Price Model - Bảng giá (BANGGIA)
"""
from dataclasses import dataclass
from datetime import time, datetime
from typing import Optional
from .base_model import BaseModel


@dataclass
class Price(BaseModel):
    """Model cho bảng BANGGIA"""
    
    mabanggia: Optional[int] = None
    loaimay: str = ""
    loaingay: str = "TẤT CẢ"
    giobatdau: Optional[time] = None
    gioketthuc: Optional[time] = None
    dongiagio: float = 0.0
    trangthai: str = "ÁP DỤNG"
    
    def __post_init__(self):
        if self.dongiagio is None:
            self.dongiagio = 0.0
    
    @property
    def is_active(self) -> bool:
        """Kiểm tra bảng giá có đang áp dụng không"""
        return self.trangthai == "ÁP DỤNG"
    
    @property
    def is_applicable(self) -> bool:
        """Kiểm tra bảng giá có đang trong thời gian áp dụng không"""
        if not self.is_active:
            return False
        
        if self.giobatdau is None or self.gioketthuc is None:
            return True
        
        now = datetime.now().time()
        
        # Handle overnight time ranges (e.g., 22:00 - 06:00)
        if self.giobatdau > self.gioketthuc:
            return now >= self.giobatdau or now <= self.gioketthuc
        else:
            return self.giobatdau <= now <= self.gioketthuc
    
    def get_time_range_display(self) -> str:
        """Lấy thời gian áp dụng dạng string"""
        if self.giobatdau and self.gioketthuc:
            return f"{self.giobatdau.strftime('%H:%M')} - {self.gioketthuc.strftime('%H:%M')}"
        return "00:00 - 23:59"
    
    def calculate_cost(self, minutes: int) -> float:
        """Tính tiền dựa trên số phút"""
        hours = minutes / 60.0
        return round(hours * self.dongiagio, 2)
