"""
Computer Model - Máy trạm (MAYTRAM)
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List
from .base_model import BaseModel


@dataclass
class Computer(BaseModel):
    """Model cho bảng MAYTRAM"""
    
    mamay: Optional[int] = None
    tenmay: Optional[str] = None
    loaimay: str = "THƯỜNG"
    trangthai: str = "TRỐNG"
    vitri: Optional[str] = None
    ghichu: Optional[str] = None
    ngaytao: Optional[datetime] = None
    
    # Computed/virtual fields (not in DB)
    games: Optional[List['Game']] = None
    current_session: Optional['Session'] = None
    current_customer: Optional['Customer'] = None
    
    @property
    def is_available(self) -> bool:
        """Kiểm tra máy có sẵn sàng sử dụng không"""
        return self.trangthai == "TRỐNG"
    
    @property
    def is_in_use(self) -> bool:
        """Kiểm tra máy đang được sử dụng không"""
        return self.trangthai == "ĐANG SỬ DỤNG"
    
    @property
    def is_vip(self) -> bool:
        """Kiểm tra máy có phải VIP không"""
        return self.loaimay == "VIP"
    
    @property
    def is_under_maintenance(self) -> bool:
        """Kiểm tra máy có đang bảo trì không"""
        return self.trangthai == "BẢO TRÌ"
    
    @property
    def is_locked(self) -> bool:
        """Kiểm tra máy có bị khóa không"""
        return self.trangthai == "KHÓA"
