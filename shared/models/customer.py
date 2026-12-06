"""
Customer Model - Khách hàng (KHACHHANG)
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from .base_model import BaseModel


@dataclass
class Customer(BaseModel):
    """Model cho bảng KHACHHANG"""
    
    makhachhang: Optional[int] = None
    hoten: Optional[str] = None
    sodienthoai: Optional[str] = None
    tendangnhap: Optional[str] = None
    matkhau: Optional[str] = None
    sodu: float = 0.0
    loaikhach: str = "THƯỜNG"
    trangthai: str = "HOẠT ĐỘNG"
    ngaytao: Optional[datetime] = None
    
    def __post_init__(self):
        if self.sodu is None:
            self.sodu = 0.0
    
    @property
    def is_active(self) -> bool:
        """Kiểm tra khách hàng có đang hoạt động không"""
        return self.trangthai == "HOẠT ĐỘNG"
    
    @property
    def is_vip(self) -> bool:
        """Kiểm tra khách hàng có phải VIP không"""
        return self.loaikhach == "VIP"
    
    def can_afford(self, amount: float) -> bool:
        """Kiểm tra số dư có đủ thanh toán không"""
        return self.sodu >= amount
    
    def deduct_balance(self, amount: float) -> bool:
        """Trừ số dư, trả về True nếu thành công"""
        if self.can_afford(amount):
            self.sodu -= amount
            return True
        return False
    
    def add_balance(self, amount: float) -> None:
        """Thêm số dư"""
        if amount > 0:
            self.sodu += amount
