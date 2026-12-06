"""
Price Repository - Repository cho bảng BANGGIA
"""
from typing import List, Optional, Dict, Any
from datetime import datetime, time
from .base_repository import BaseRepository


class PriceRepository(BaseRepository):
    """Repository cho bảng BANGGIA (Bảng giá)"""
    
    table_name = "BANGGIA"
    primary_key = "MABANGGIA"
    
    # Status constants
    STATUS_ACTIVE = "ÁP DỤNG"
    STATUS_INACTIVE = "NGỪNG ÁP DỤNG"
    
    # Computer type constants
    TYPE_NORMAL = "THƯỜNG"
    TYPE_VIP = "VIP"
    
    # Day type constants
    DAY_ALL = "TẤT CẢ"
    DAY_WEEKDAY = "NGÀY THƯỜNG"
    DAY_WEEKEND = "CUỐI TUẦN"
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Lấy tất cả bảng giá"""
        query = """
            SELECT MABANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC,
                   DONGIAGIO, TRANGTHAI
            FROM BANGGIA
            ORDER BY LOAIMAY, LOAINGAY, GIOBATDAU
        """
        return self._execute_query(query)
    
    def get_active(self) -> List[Dict[str, Any]]:
        """Lấy các bảng giá đang áp dụng"""
        query = """
            SELECT MABANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC,
                   DONGIAGIO, TRANGTHAI
            FROM BANGGIA
            WHERE TRANGTHAI = 'ÁP DỤNG'
            ORDER BY LOAIMAY, LOAINGAY, GIOBATDAU
        """
        return self._execute_query(query)
    
    def get_by_id(self, price_id: int) -> Optional[Dict[str, Any]]:
        """Lấy bảng giá theo ID"""
        query = """
            SELECT MABANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC,
                   DONGIAGIO, TRANGTHAI
            FROM BANGGIA
            WHERE MABANGGIA = ?
        """
        results = self._execute_query(query, (price_id,))
        return results[0] if results else None
    
    def get_by_computer_type(self, computer_type: str) -> List[Dict[str, Any]]:
        """Lấy bảng giá theo loại máy"""
        query = """
            SELECT MABANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC,
                   DONGIAGIO, TRANGTHAI
            FROM BANGGIA
            WHERE LOAIMAY = ? AND TRANGTHAI = 'ÁP DỤNG'
            ORDER BY LOAINGAY, GIOBATDAU
        """
        return self._execute_query(query, (computer_type,))
    
    def get_current_price(
        self,
        computer_type: str,
        check_time: datetime = None
    ) -> Optional[Dict[str, Any]]:
        """
        Lấy giá hiện tại dựa trên loại máy và thời gian
        """
        if check_time is None:
            check_time = datetime.now()
        
        current_time = check_time.time()
        day_type = self._get_day_type(check_time)
        
        # First try specific day type
        query = """
            SELECT MABANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC,
                   DONGIAGIO, TRANGTHAI
            FROM BANGGIA
            WHERE LOAIMAY = ?
                  AND LOAINGAY = ?
                  AND TRANGTHAI = 'ÁP DỤNG'
                  AND GIOBATDAU <= ?
                  AND GIOKETTHUC >= ?
            ORDER BY LOAINGAY DESC
        """
        results = self._execute_query(query, (computer_type, day_type, current_time, current_time))
        
        if results:
            return results[0]
        
        # Fallback to "TẤT CẢ" day type
        query = """
            SELECT MABANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC,
                   DONGIAGIO, TRANGTHAI
            FROM BANGGIA
            WHERE LOAIMAY = ?
                  AND LOAINGAY = 'TẤT CẢ'
                  AND TRANGTHAI = 'ÁP DỤNG'
                  AND GIOBATDAU <= ?
                  AND GIOKETTHUC >= ?
            ORDER BY GIOBATDAU DESC
        """
        results = self._execute_query(query, (computer_type, current_time, current_time))
        
        if results:
            return results[0]
        
        # If no time range match, get any active price for this computer type
        query = """
            SELECT TOP 1 MABANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC,
                   DONGIAGIO, TRANGTHAI
            FROM BANGGIA
            WHERE LOAIMAY = ? AND TRANGTHAI = 'ÁP DỤNG'
            ORDER BY DONGIAGIO DESC
        """
        results = self._execute_query(query, (computer_type,))
        return results[0] if results else None
    
    def _get_day_type(self, dt: datetime) -> str:
        """Xác định loại ngày (NGÀY THƯỜNG hoặc CUỐI TUẦN)"""
        # weekday(): Monday=0, Sunday=6
        if dt.weekday() >= 5:  # Saturday or Sunday
            return self.DAY_WEEKEND
        return self.DAY_WEEKDAY
    
    def create(
        self,
        computer_type: str,
        price_per_hour: float,
        day_type: str = "TẤT CẢ",
        start_time: time = None,
        end_time: time = None
    ) -> Optional[int]:
        """Tạo bảng giá mới"""
        if start_time is None:
            start_time = time(0, 0)
        if end_time is None:
            end_time = time(23, 59)
        
        query = """
            INSERT INTO BANGGIA (LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC, DONGIAGIO)
            VALUES (?, ?, ?, ?, ?);
            SELECT SCOPE_IDENTITY();
        """
        params = (computer_type, day_type, start_time, end_time, price_per_hour)
        return self._execute_insert_with_id(query, params)
    
    def update(
        self,
        price_id: int,
        price_per_hour: float = None,
        day_type: str = None,
        start_time: time = None,
        end_time: time = None,
        status: str = None
    ) -> bool:
        """Cập nhật bảng giá"""
        updates = []
        params = []
        
        if price_per_hour is not None:
            updates.append("DONGIAGIO = ?")
            params.append(price_per_hour)
        
        if day_type is not None:
            updates.append("LOAINGAY = ?")
            params.append(day_type)
        
        if start_time is not None:
            updates.append("GIOBATDAU = ?")
            params.append(start_time)
        
        if end_time is not None:
            updates.append("GIOKETTHUC = ?")
            params.append(end_time)
        
        if status is not None:
            updates.append("TRANGTHAI = ?")
            params.append(status)
        
        if not updates:
            return False
        
        query = f"UPDATE BANGGIA SET {', '.join(updates)} WHERE MABANGGIA = ?"
        params.append(price_id)
        
        return self._execute_non_query(query, tuple(params))
    
    def deactivate(self, price_id: int) -> bool:
        """Ngừng áp dụng bảng giá"""
        return self.update(price_id, status=self.STATUS_INACTIVE)
    
    def activate(self, price_id: int) -> bool:
        """Kích hoạt bảng giá"""
        return self.update(price_id, status=self.STATUS_ACTIVE)
    
    def get_default_price(self, computer_type: str) -> Optional[float]:
        """Lấy giá mặc định (24/7) cho loại máy"""
        query = """
            SELECT TOP 1 DONGIAGIO
            FROM BANGGIA
            WHERE LOAIMAY = ?
                  AND LOAINGAY = 'TẤT CẢ'
                  AND GIOBATDAU = '00:00:00'
                  AND GIOKETTHUC = '23:59:59'
                  AND TRANGTHAI = 'ÁP DỤNG'
            ORDER BY DONGIAGIO
        """
        result = self._execute_scalar(query, (computer_type,))
        return result
    
    def get_price_list(self) -> Dict[str, Dict[str, float]]:
        """Lấy danh sách giá theo loại máy (lấy giá mặc định)"""
        result = {
            self.TYPE_NORMAL: self.get_default_price(self.TYPE_NORMAL) or 0,
            self.TYPE_VIP: self.get_default_price(self.TYPE_VIP) or 0
        }
        return result
