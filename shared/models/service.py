"""
Service Model - Dịch vụ, Đơn dịch vụ và Chi tiết đơn dịch vụ
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List
from .base_model import BaseModel


@dataclass
class ServiceOrderDetail(BaseModel):
    """Model cho bảng CHITIETDONDICHVU"""
    
    machitietdondichvu: Optional[int] = None
    madondichvu: Optional[int] = None
    madichvu: Optional[int] = None
    soluong: int = 1
    dongia: float = 0.0
    thanhtien: float = 0.0
    
    # Computed/virtual fields (not in DB)
    service_name: Optional[str] = None
    
    def __post_init__(self):
        if self.dongia is None:
            self.dongia = 0.0
        if self.thanhtien is None:
            self.thanhtien = 0.0


@dataclass
class Service(BaseModel):
    """Model cho bảng DICHVU"""
    
    madichvu: Optional[int] = None
    tendichvu: Optional[str] = None
    loaidichvu: str = ""
    dongia: float = 0.0
    soluongton: int = 0
    trangthai: str = "ĐANG BÁN"
    
    def __post_init__(self):
        if self.dongia is None:
            self.dongia = 0.0
        if self.soluongton is None:
            self.soluongton = 0
    
    @property
    def is_available(self) -> bool:
        """Kiểm tra dịch vụ có sẵn sàng bán không"""
        return self.trangthai == "ĐANG BÁN" and self.soluongton > 0
    
    @property
    def is_food(self) -> bool:
        """Kiểm tra có phải đồ ăn không"""
        return self.loaidichvu == "ĐỒ ĂN"
    
    @property
    def is_drink(self) -> bool:
        """Kiểm tra có phải nước uống không"""
        return self.loaidichvu == "NƯỚC UỐNG"


@dataclass
class ServiceOrder(BaseModel):
    """Model cho bảng DONDICHVU"""
    
    madondichvu: Optional[int] = None
    makhachhang: Optional[int] = None
    maphien: Optional[int] = None
    mamay: Optional[int] = None
    thoigiangoi: Optional[datetime] = None
    tongtien: float = 0.0
    trangthai: str = "ĐÃ GỌI"
    
    # Computed/virtual fields (not in DB)
    customer_name: Optional[str] = None
    computer_name: Optional[str] = None
    details: Optional[List[ServiceOrderDetail]] = None
    
    def __post_init__(self):
        if self.tongtien is None:
            self.tongtien = 0.0
    
    @property
    def is_ordered(self) -> bool:
        """Kiểm tra đơn đã được gọi chưa"""
        return self.trangthai == "ĐÃ GỌI"
    
    @property
    def is_delivered(self) -> bool:
        """Kiểm tra đơn đã được giao chưa"""
        return self.trangthai == "ĐÃ GIAO"
    
    @property
    def is_paid(self) -> bool:
        """Kiểm tra đơn đã thanh toán chưa"""
        return self.trangthai == "ĐÃ THANH TOÁN"
    
    def calculate_total(self) -> float:
        """Tính tổng tiền đơn"""
        if self.details:
            return round(sum(d.thanhtien for d in self.details), 2)
        return self.tongtien
    
    def add_item(self, service_id: int, quantity: int, price: float) -> ServiceOrderDetail:
        """Thêm item vào đơn"""
        if self.details is None:
            self.details = []
        
        item = ServiceOrderDetail(
            madondichvu=self.madondichvu,
            madichvu=service_id,
            soluong=quantity,
            dongia=price,
            thanhtien=round(quantity * price, 2)
        )
        self.details.append(item)
        self.tongtien = self.calculate_total()
        return item
