"""
Log Model - Nhật ký hệ thống (NHATKYHETHONG)
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from .base_model import BaseModel


@dataclass
class SystemLog(BaseModel):
    """Model cho bảng NHATKYHETHONG"""
    
    manhatky: Optional[int] = None
    hanhdong: Optional[str] = None
    doituong: Optional[str] = None
    madoituong: Optional[int] = None
    thoigian: Optional[datetime] = None
    noidung: Optional[str] = None
    
    # Action constants
    class Actions:
        """Các loại hành động"""
        LOGIN = "ĐĂNG NHẬP"
        LOGOUT = "ĐĂNG XUẤT"
        START_SESSION = "BẮT ĐẦU PHIÊN"
        END_SESSION = "KẾT THÚC PHIÊN"
        ORDER_SERVICE = "GỌI DỊCH VỤ"
        PAYMENT = "THANH TOÁN"
        RECHARGE = "NẠP TIỀN"
        CREATE_CUSTOMER = "TẠO KHÁCH HÀNG"
        UPDATE_CUSTOMER = "CẬP NHẬT KHÁCH HÀNG"
        LOCK_COMPUTER = "KHÓA MÁY"
        UNLOCK_COMPUTER = "MỞ KHÓA MÁY"
        UPDATE_COMPUTER = "CẬP NHẬT MÁY"
        CREATE_INVOICE = "TẠO HÓA ĐƠN"
        APPLY_PROMOTION = "ÁP DỤNG KHUYẾN MÃI"
    
    @classmethod
    def create_log(
        cls,
        action: str,
        target_type: str,
        target_id: Optional[int] = None,
        content: Optional[str] = None
    ) -> 'SystemLog':
        """Tạo log mới"""
        return cls(
            hanhdong=action,
            doituong=target_type,
            madoituong=target_id,
            thoigian=datetime.now(),
            noidung=content
        )
