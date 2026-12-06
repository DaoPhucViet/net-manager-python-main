"""
Invoice Model - Hóa đơn (HOADON) và Chi tiết hóa đơn (CHITIETHOADON)
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List
from .base_model import BaseModel


@dataclass
class InvoiceDetail(BaseModel):
    """Model cho bảng CHITIETHOADON"""
    
    machitiethoadon: Optional[int] = None
    mahoadon: Optional[int] = None
    loaimuc: str = ""
    Mota: Optional[str] = None
    soluong: int = 1
    dongia: float = 0.0
    thanhtien: float = 0.0
    
    def __post_init__(self):
        if self.dongia is None:
            self.dongia = 0.0
        if self.thanhtien is None:
            self.thanhtien = 0.0
    
    @property
    def subtotal(self) -> float:
        """Tính thành tiền = số lượng × đơn giá"""
        return round(self.soluong * self.dongia, 2)


@dataclass
class Invoice(BaseModel):
    """Model cho bảng HOADON"""
    
    mahoadon: Optional[int] = None
    makhachhang: Optional[int] = None
    maphien: Optional[int] = None
    ngaylap: Optional[datetime] = None
    
    tongtiengio: float = 0.0
    tongtiendichvu: float = 0.0
    giamgia: float = 0.0
    tongthanhtoan: float = 0.0
    
    phuongthucthanhtoan: str = "TIỀN MẶT"
    loaihoadon: str = ""
    trangthai: str = "ĐÃ THANH TOÁN"
    
    # Computed/virtual fields (not in DB)
    customer_name: Optional[str] = None
    details: Optional[List[InvoiceDetail]] = None
    
    def __post_init__(self):
        if self.tongtiengio is None:
            self.tongtiengio = 0.0
        if self.tongtiendichvu is None:
            self.tongtiendichvu = 0.0
        if self.giamgia is None:
            self.giamgia = 0.0
        if self.tongthanhtoan is None:
            self.tongthanhtoan = 0.0
    
    @property
    def is_paid(self) -> bool:
        """Kiểm tra hóa đơn đã thanh toán chưa"""
        return self.trangthai == "ĐÃ THANH TOÁN"
    
    @property
    def is_unpaid(self) -> bool:
        """Kiểm tra hóa đơn chưa thanh toán"""
        return self.trangthai == "CHƯA THANH TOÁN"
    
    def calculate_total(self) -> float:
        """Tính tổng thanh toán"""
        return round(
            self.tongtiengio + 
            self.tongtiendichvu - 
            self.giamgia, 
            2
        )
    
    def add_time_charge(self, amount: float) -> None:
        """Thêm tiền giờ"""
        self.tongtiengio += amount
        self.tongthanhtoan = self.calculate_total()
    
    def add_service_charge(self, amount: float) -> None:
        """Thêm tiền dịch vụ"""
        self.tongtiendichvu += amount
        self.tongthanhtoan = self.calculate_total()
    
    def apply_discount(self, amount: float) -> None:
        """Áp dụng giảm giá"""
        self.giamgia += amount
        self.tongthanhtoan = self.calculate_total()
