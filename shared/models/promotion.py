"""
Promotion Model - Khuyến mãi (KHUYENMAI)
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from .base_model import BaseModel


@dataclass
class Promotion(BaseModel):
    """Model cho bảng KHUYENMAI"""
    
    makhuyenmai: Optional[int] = None
    tenkhuyenmai: Optional[str] = None
    loaikhuyenmai: str = ""
    giatrigiam: float = 0.0
    ngaybatdau: Optional[datetime] = None
    ngayketthuc: Optional[datetime] = None
    dieukienapdung: Optional[str] = None
    trangthai: str = "ÁP DỤNG"
    
    def __post_init__(self):
        if self.giatrigiam is None:
            self.giatrigiam = 0.0
    
    @property
    def is_active(self) -> bool:
        """Kiểm tra khuyến mãi có đang áp dụng không"""
        return self.trangthai == "ÁP DỤNG"
    
    @property
    def is_expired(self) -> bool:
        """Kiểm tra khuyến mãi đã hết hạn chưa"""
        if self.ngayketthuc is None:
            return False
        return datetime.now() > self.ngayketthuc
    
    @property
    def is_valid(self) -> bool:
        """Kiểm tra khuyến mãi có hợp lệ không"""
        if not self.is_active or self.is_expired:
            return False
        
        if self.ngaybatdau and datetime.now() < self.ngaybatdau:
            return False
        
        return True
    
    @property
    def is_percent(self) -> bool:
        """Kiểm tra có phải giảm theo phần trăm không"""
        return self.loaikhuyenmai == "PHẦN TRĂM"
    
    @property
    def is_amount(self) -> bool:
        """Kiểm tra có phải giảm theo số tiền không"""
        return self.loaikhuyenmai == "SỐ TIỀN"
    
    def calculate_discount(self, amount: float) -> float:
        """Tính số tiền được giảm"""
        if not self.is_valid:
            return 0.0
        
        if self.is_percent:
            return round(amount * (self.giatrigiam / 100), 2)
        else:
            return min(self.giatrigiam, amount)
    
    def get_validity_display(self) -> str:
        """Lấy thông tin thời gian hiệu lực"""
        if self.ngaybatdau and self.ngayketthuc:
            return f"{self.ngaybatdau.strftime('%d/%m/%Y')} - {self.ngayketthuc.strftime('%d/%m/%Y')}"
        return "Không giới hạn"
