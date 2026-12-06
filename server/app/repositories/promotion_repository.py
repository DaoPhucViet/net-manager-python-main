"""
Promotion Repository - Repository cho bảng KHUYENMAI
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from .base_repository import BaseRepository


class PromotionRepository(BaseRepository):
    """Repository cho bảng KHUYENMAI (Khuyến mãi)"""
    
    table_name = "KHUYENMAI"
    primary_key = "MAKHUYENMAI"
    
    # Status constants
    STATUS_ACTIVE = "ÁP DỤNG"
    STATUS_EXPIRED = "HẾT HẠN"
    STATUS_INACTIVE = "NGỪNG ÁP DỤNG"
    
    # Type constants
    TYPE_PERCENT = "PHẦN TRĂM"
    TYPE_AMOUNT = "SỐ TIỀN"
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Lấy tất cả khuyến mãi"""
        query = """
            SELECT MAKHUYENMAI, TENKHUYENMAI, LOAIKHUYENMAI, GIATRIGIAM,
                   NGAYBATDAU, NGAYKETTHUC, DIEUKIENAPDUNG, TRANGTHAI
            FROM KHUYENMAI
            ORDER BY NGAYBATDAU DESC
        """
        return self._execute_query(query)
    
    def get_active(self) -> List[Dict[str, Any]]:
        """Lấy các khuyến mãi đang áp dụng"""
        query = """
            SELECT MAKHUYENMAI, TENKHUYENMAI, LOAIKHUYENMAI, GIATRIGIAM,
                   NGAYBATDAU, NGAYKETTHUC, DIEUKIENAPDUNG, TRANGTHAI
            FROM KHUYENMAI
            WHERE TRANGTHAI = 'ÁP DỤNG'
                  AND NGAYBATDAU <= GETDATE()
                  AND NGAYKETTHUC >= GETDATE()
            ORDER BY GIATRIGIAM DESC
        """
        return self._execute_query(query)
    
    def get_by_id(self, promotion_id: int) -> Optional[Dict[str, Any]]:
        """Lấy khuyến mãi theo ID"""
        query = """
            SELECT MAKHUYENMAI, TENKHUYENMAI, LOAIKHUYENMAI, GIATRIGIAM,
                   NGAYBATDAU, NGAYKETTHUC, DIEUKIENAPDUNG, TRANGTHAI
            FROM KHUYENMAI
            WHERE MAKHUYENMAI = ?
        """
        results = self._execute_query(query, (promotion_id,))
        return results[0] if results else None
    
    def get_valid(self) -> List[Dict[str, Any]]:
        """Lấy các khuyến mãi còn hiệu lực"""
        query = """
            SELECT MAKHUYENMAI, TENKHUYENMAI, LOAIKHUYENMAI, GIATRIGIAM,
                   NGAYBATDAU, NGAYKETTHUC, DIEUKIENAPDUNG, TRANGTHAI
            FROM KHUYENMAI
            WHERE TRANGTHAI = 'ÁP DỤNG'
                  AND NGAYBATDAU <= GETDATE()
                  AND NGAYKETTHUC >= GETDATE()
            ORDER BY GIATRIGIAM DESC
        """
        return self._execute_query(query)
    
    def get_expired(self) -> List[Dict[str, Any]]:
        """Lấy các khuyến mãi đã hết hạn"""
        query = """
            SELECT MAKHUYENMAI, TENKHUYENMAI, LOAIKHUYENMAI, GIATRIGIAM,
                   NGAYBATDAU, NGAYKETTHUC, DIEUKIENAPDUNG, TRANGTHAI
            FROM KHUYENMAI
            WHERE NGAYKETTHUC < GETDATE() AND TRANGTHAI = 'ÁP DỤNG'
            ORDER BY NGAYKETTHUC DESC
        """
        return self._execute_query(query)
    
    def get_upcoming(self) -> List[Dict[str, Any]]:
        """Lấy các khuyến mãi sắp diễn ra"""
        query = """
            SELECT MAKHUYENMAI, TENKHUYENMAI, LOAIKHUYENMAI, GIATRIGIAM,
                   NGAYBATDAU, NGAYKETTHUC, DIEUKIENAPDUNG, TRANGTHAI
            FROM KHUYENMAI
            WHERE NGAYBATDAU > GETDATE() AND TRANGTHAI = 'ÁP DỤNG'
            ORDER BY NGAYBATDAU ASC
        """
        return self._execute_query(query)
    
    def create(
        self,
        name: str,
        promotion_type: str,
        discount_value: float,
        start_date: datetime,
        end_date: datetime,
        condition: str = None
    ) -> Optional[int]:
        """Tạo khuyến mãi mới"""
        query = """
            INSERT INTO KHUYENMAI (
                TENKHUYENMAI, LOAIKHUYENMAI, GIATRIGIAM,
                NGAYBATDAU, NGAYKETTHUC, DIEUKIENAPDUNG
            )
            VALUES (?, ?, ?, ?, ?, ?);
            SELECT SCOPE_IDENTITY();
        """
        params = (name, promotion_type, discount_value, start_date, end_date, condition)
        return self._execute_insert_with_id(query, params)
    
    def update(
        self,
        promotion_id: int,
        name: str = None,
        discount_value: float = None,
        start_date: datetime = None,
        end_date: datetime = None,
        condition: str = None,
        status: str = None
    ) -> bool:
        """Cập nhật khuyến mãi"""
        updates = []
        params = []
        
        if name is not None:
            updates.append("TENKHUYENMAI = ?")
            params.append(name)
        
        if discount_value is not None:
            updates.append("GIATRIGIAM = ?")
            params.append(discount_value)
        
        if start_date is not None:
            updates.append("NGAYBATDAU = ?")
            params.append(start_date)
        
        if end_date is not None:
            updates.append("NGAYKETTHUC = ?")
            params.append(end_date)
        
        if condition is not None:
            updates.append("DIEUKIENAPDUNG = ?")
            params.append(condition)
        
        if status is not None:
            updates.append("TRANGTHAI = ?")
            params.append(status)
        
        if not updates:
            return False
        
        query = f"UPDATE KHUYENMAI SET {', '.join(updates)} WHERE MAKHUYENMAI = ?"
        params.append(promotion_id)
        
        return self._execute_non_query(query, tuple(params))
    
    def deactivate(self, promotion_id: int) -> bool:
        """Ngừng áp dụng khuyến mãi"""
        return self.update(promotion_id, status=self.STATUS_INACTIVE)
    
    def calculate_discount(
        self,
        promotion_id: int,
        amount: float
    ) -> float:
        """
        Tính số tiền được giảm
        """
        promo = self.get_by_id(promotion_id)
        if not promo:
            return 0.0
        
        # Check if valid
        if promo['TRANGTHAI'] != 'ÁP DỤNG':
            return 0.0
        
        now = datetime.now()
        if promo['NGAYBATDAU'] and promo['NGAYBATDAU'] > now:
            return 0.0
        if promo['NGAYKETTHUC'] and promo['NGAYKETTHUC'] < now:
            return 0.0
        
        discount_type = promo['LOAIKHUYENMAI']
        discount_value = promo['GIATRIGIAM']
        
        if discount_type == self.TYPE_PERCENT:
            # Giảm theo phần trăm
            return round(amount * (discount_value / 100), 2)
        else:
            # Giảm theo số tiền cố định
            return min(discount_value, amount)
    
    def get_best_promotion(self, amount: float) -> Optional[Dict[str, Any]]:
        """
        Lấy khuyến mãi tốt nhất cho một số tiền
        """
        valid_promotions = self.get_valid()
        if not valid_promotions:
            return None
        
        best_promotion = None
        best_discount = 0.0
        
        for promo in valid_promotions:
            discount = self.calculate_discount(promo['MAKHUYENMAI'], amount)
            if discount > best_discount:
                best_discount = discount
                best_promotion = promo
        
        return best_promotion
    
    def update_expired_status(self) -> int:
        """
        Cập nhật trạng thái các khuyến mãi đã hết hạn
        Trả về số lượng khuyến mãi đã được cập nhật
        """
        query = """
            UPDATE KHUYENMAI
            SET TRANGTHAI = 'HẾT HẠN'
            WHERE NGAYKETTHUC < GETDATE() AND TRANGTHAI = 'ÁP DỤNG'
        """
        
        # This won't work with our helper, let's do it directly
        conn = self._get_connection()
        if not conn:
            return 0
        
        try:
            cursor = conn.cursor()
            cursor.execute(query)
            count = cursor.rowcount
            conn.commit()
            cursor.close()
            return count
        except Exception as e:
            print(f"❌ Error updating expired promotions: {e}")
            return 0
