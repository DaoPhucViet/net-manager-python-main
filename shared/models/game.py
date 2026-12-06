"""
Game Model - Game và Game cài trên máy
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List
from .base_model import BaseModel


@dataclass
class ComputerGame(BaseModel):
    """Model cho bảng MAY_GAME"""
    
    mamay: Optional[int] = None
    magame: Optional[int] = None
    trangthaicaidat: str = "ĐÃ CÀI"
    ngaycaidat: Optional[datetime] = None
    ghichu: Optional[str] = None
    
    # Computed/virtual fields (not in DB)
    game_name: Optional[str] = None
    computer_name: Optional[str] = None
    
    @property
    def is_installed(self) -> bool:
        """Kiểm tra game đã được cài đặt chưa"""
        return self.trangthaicaidat == "ĐÃ CÀI"
    
    @property
    def has_error(self) -> bool:
        """Kiểm tra game có lỗi không"""
        return self.trangthaicaidat == "LỖI"


@dataclass
class Game(BaseModel):
    """Model cho bảng GAME"""
    
    magame: Optional[int] = None
    tengame: Optional[str] = None
    theloai: Optional[str] = None
    nhaphathanh: Optional[str] = None
    trangthai: str = "HOẠT ĐỘNG"
    
    # Computed/virtual fields (not in DB)
    computers: Optional[List[int]] = None  # List of computer IDs
    
    @property
    def is_active(self) -> bool:
        """Kiểm tra game có đang hoạt động không"""
        return self.trangthai == "HOẠT ĐỘNG"
