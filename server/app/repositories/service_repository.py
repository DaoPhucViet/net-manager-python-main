"""
Service Repository - Repository cho bảng DICHVU, DONDICHVU, CHITIETDONDICHVU
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from .base_repository import BaseRepository


class ServiceRepository(BaseRepository):
    """Repository cho bảng DICHVU (Dịch vụ)"""
    
    table_name = "DICHVU"
    primary_key = "MADICHVU"
    
    # Status constants
    STATUS_AVAILABLE = "ĐANG BÁN"
    STATUS_UNAVAILABLE = "NGỪNG BÁN"
    
    # Type constants
    TYPE_FOOD = "ĐỒ ĂN"
    TYPE_DRINK = "NƯỚC UỐNG"
    TYPE_GAME_CARD = "THẺ GAME"
    TYPE_OTHER = "KHÁC"
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Lấy tất cả dịch vụ"""
        query = """
            SELECT MADICHVU, TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON, TRANGTHAI
            FROM DICHVU
            ORDER BY LOAIDICHVU, TENDICHVU
        """
        return self._execute_query(query)
    
    def get_available(self) -> List[Dict[str, Any]]:
        """Lấy các dịch vụ đang bán"""
        query = """
            SELECT MADICHVU, TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON, TRANGTHAI
            FROM DICHVU
            WHERE TRANGTHAI = 'ĐANG BÁN' AND SOLUONGTON > 0
            ORDER BY LOAIDICHVU, TENDICHVU
        """
        return self._execute_query(query)
    
    def get_by_id(self, service_id: int) -> Optional[Dict[str, Any]]:
        """Lấy dịch vụ theo ID"""
        query = """
            SELECT MADICHVU, TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON, TRANGTHAI
            FROM DICHVU
            WHERE MADICHVU = ?
        """
        results = self._execute_query(query, (service_id,))
        return results[0] if results else None
    
    def get_by_type(self, service_type: str) -> List[Dict[str, Any]]:
        """Lấy dịch vụ theo loại"""
        query = """
            SELECT MADICHVU, TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON, TRANGTHAI
            FROM DICHVU
            WHERE LOAIDICHVU = ?
            ORDER BY TENDICHVU
        """
        return self._execute_query(query, (service_type,))
    
    def get_foods(self) -> List[Dict[str, Any]]:
        """Lấy các món ăn"""
        return self.get_by_type(self.TYPE_FOOD)
    
    def get_drinks(self) -> List[Dict[str, Any]]:
        """Lấy các nước uống"""
        return self.get_by_type(self.TYPE_DRINK)
    
    def get_game_cards(self) -> List[Dict[str, Any]]:
        """Lấy các thẻ game"""
        return self.get_by_type(self.TYPE_GAME_CARD)
    
    def create(
        self,
        name: str,
        service_type: str,
        price: float,
        quantity: int = 0
    ) -> Optional[int]:
        """Tạo dịch vụ mới"""
        query = """
            INSERT INTO DICHVU (TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON)
            VALUES (?, ?, ?, ?);
            SELECT SCOPE_IDENTITY();
        """
        params = (name, service_type, price, quantity)
        return self._execute_insert_with_id(query, params)
    
    def update(self, service_id: int, **kwargs) -> bool:
        """Cập nhật dịch vụ"""
        allowed_fields = ['TENDICHVU', 'LOAIDICHVU', 'DONGIA', 'SOLUONGTON', 'TRANGTHAI']
        
        updates = {k.upper(): v for k, v in kwargs.items() if k.upper() in allowed_fields}
        
        if not updates:
            return False
        
        set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
        query = f"UPDATE DICHVU SET {set_clause} WHERE MADICHVU = ?"
        
        params = tuple(updates.values()) + (service_id,)
        return self._execute_non_query(query, params)
    
    def update_stock(self, service_id: int, quantity_change: int) -> bool:
        """Cập nhật số lượng tồn"""
        query = "UPDATE DICHVU SET SOLUONGTON = SOLUONGTON + ? WHERE MADICHVU = ?"
        return self._execute_non_query(query, (quantity_change, service_id))
    
    def set_unavailable(self, service_id: int) -> bool:
        """Ngừng bán dịch vụ"""
        return self.update(service_id, trangthai="NGỪNG BÁN")
    
    def set_available(self, service_id: int) -> bool:
        """Tiếp tục bán dịch vụ"""
        return self.update(service_id, trangthai="ĐANG BÁN")
    
    def search(self, keyword: str) -> List[Dict[str, Any]]:
        """Tìm kiếm dịch vụ"""
        query = """
            SELECT MADICHVU, TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON, TRANGTHAI
            FROM DICHVU
            WHERE TENDICHVU LIKE ?
            ORDER BY TENDICHVU
        """
        return self._execute_query(query, (f"%{keyword}%",))


class ServiceOrderRepository(BaseRepository):
    """Repository cho bảng DONDICHVU (Đơn dịch vụ)"""
    
    table_name = "DONDICHVU"
    primary_key = "MADONDICHVU"
    
    # Status constants
    STATUS_ORDERED = "ĐÃ GỌI"
    STATUS_DELIVERED = "ĐÃ GIAO"
    STATUS_PAID = "ĐÃ THANH TOÁN"
    STATUS_CANCELLED = "ĐÃ HỦY"
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Lấy tất cả đơn dịch vụ"""
        query = """
            SELECT d.MADONDICHVU, d.MAKHACHHANG, d.MAPHIEN, d.MAMAY,
                   d.THOIGIANGOI, d.TONGTIEN, d.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG, m.TENMAY AS TENMAY
            FROM DONDICHVU d
            LEFT JOIN KHACHHANG k ON d.MAKHACHHANG = k.MAKHACHHANG
            LEFT JOIN MAYTRAM m ON d.MAMAY = m.MAMAY
            ORDER BY d.THOIGIANGOI DESC
        """
        return self._execute_query(query)
    
    def get_by_id(self, order_id: int) -> Optional[Dict[str, Any]]:
        """Lấy đơn dịch vụ theo ID"""
        query = """
            SELECT d.MADONDICHVU, d.MAKHACHHANG, d.MAPHIEN, d.MAMAY,
                   d.THOIGIANGOI, d.TONGTIEN, d.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG, m.TENMAY AS TENMAY
            FROM DONDICHVU d
            LEFT JOIN KHACHHANG k ON d.MAKHACHHANG = k.MAKHACHHANG
            LEFT JOIN MAYTRAM m ON d.MAMAY = m.MAMAY
            WHERE d.MADONDICHVU = ?
        """
        results = self._execute_query(query, (order_id,))
        return results[0] if results else None
    
    def get_by_session(self, session_id: int) -> List[Dict[str, Any]]:
        """Lấy đơn dịch vụ theo phiên chơi"""
        query = """
            SELECT d.MADONDICHVU, d.MAKHACHHANG, d.MAPHIEN, d.MAMAY,
                   d.THOIGIANGOI, d.TONGTIEN, d.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG, m.TENMAY AS TENMAY
            FROM DONDICHVU d
            LEFT JOIN KHACHHANG k ON d.MAKHACHHANG = k.MAKHACHHANG
            LEFT JOIN MAYTRAM m ON d.MAMAY = m.MAMAY
            WHERE d.MAPHIEN = ?
            ORDER BY d.THOIGIANGOI DESC
        """
        return self._execute_query(query, (session_id,))
    
    def get_by_customer(self, customer_id: int) -> List[Dict[str, Any]]:
        """Lấy đơn dịch vụ theo khách hàng"""
        query = """
            SELECT d.MADONDICHVU, d.MAKHACHHANG, d.MAPHIEN, d.MAMAY,
                   d.THOIGIANGOI, d.TONGTIEN, d.TRANGTHAI,
                   m.TENMAY AS TENMAY
            FROM DONDICHVU d
            LEFT JOIN MAYTRAM m ON d.MAMAY = m.MAMAY
            WHERE d.MAKHACHHANG = ?
            ORDER BY d.THOIGIANGOI DESC
        """
        return self._execute_query(query, (customer_id,))
    
    def get_pending(self) -> List[Dict[str, Any]]:
        """Lấy các đơn đang chờ (đã gọi, chưa giao)"""
        query = """
            SELECT d.MADONDICHVU, d.MAKHACHHANG, d.MAPHIEN, d.MAMAY,
                   d.THOIGIANGOI, d.TONGTIEN, d.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG, m.TENMAY AS TENMAY
            FROM DONDICHVU d
            INNER JOIN KHACHHANG k ON d.MAKHACHHANG = k.MAKHACHHANG
            INNER JOIN MAYTRAM m ON d.MAMAY = m.MAMAY
            WHERE d.TRANGTHAI = 'ĐÃ GỌI'
            ORDER BY d.THOIGIANGOI
        """
        return self._execute_query(query)
    
    def get_by_date_range(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """Lấy đơn dịch vụ trong khoảng ngày"""
        query = """
            SELECT d.MADONDICHVU, d.MAKHACHHANG, d.MAPHIEN, d.MAMAY,
                   d.THOIGIANGOI, d.TONGTIEN, d.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG, m.TENMAY AS TENMAY
            FROM DONDICHVU d
            LEFT JOIN KHACHHANG k ON d.MAKHACHHANG = k.MAKHACHHANG
            LEFT JOIN MAYTRAM m ON d.MAMAY = m.MAMAY
            WHERE d.THOIGIANGOI BETWEEN ? AND ?
            ORDER BY d.THOIGIANGOI DESC
        """
        return self._execute_query(query, (start_date, end_date))
    
    def create(
        self,
        customer_id: int,
        computer_id: int,
        session_id: int = None
    ) -> Optional[int]:
        """Tạo đơn dịch vụ mới"""
        query = """
            INSERT INTO DONDICHVU (MAKHACHHANG, MAPHIEN, MAMAY)
            VALUES (?, ?, ?);
            SELECT SCOPE_IDENTITY();
        """
        params = (customer_id, session_id, computer_id)
        return self._execute_insert_with_id(query, params)
    
    def update_status(self, order_id: int, status: str) -> bool:
        """Cập nhật trạng thái đơn"""
        valid_statuses = [
            self.STATUS_ORDERED, self.STATUS_DELIVERED,
            self.STATUS_PAID, self.STATUS_CANCELLED
        ]
        
        if status not in valid_statuses:
            return False
        
        query = "UPDATE DONDICHVU SET TRANGTHAI = ? WHERE MADONDICHVU = ?"
        return self._execute_non_query(query, (status, order_id))
    
    def mark_delivered(self, order_id: int) -> bool:
        """Đánh dấu đã giao"""
        return self.update_status(order_id, self.STATUS_DELIVERED)
    
    def mark_paid(self, order_id: int) -> bool:
        """Đánh dấu đã thanh toán"""
        return self.update_status(order_id, self.STATUS_PAID)
    
    def cancel(self, order_id: int) -> bool:
        """Hủy đơn"""
        return self.update_status(order_id, self.STATUS_CANCELLED)
    
    def get_details(self, order_id: int) -> List[Dict[str, Any]]:
        """Lấy chi tiết đơn dịch vụ"""
        query = """
            SELECT ctd.MACHITIETDONDICHVU, ctd.MADONDICHVU, ctd.MADICHVU,
                   ctd.SOLUONG, ctd.DONGIA, ctd.THANHTIEN,
                   dv.TENDICHVU, dv.LOAIDICHVU
            FROM CHITIETDONDICHVU ctd
            INNER JOIN DICHVU dv ON ctd.MADICHVU = dv.MADICHVU
            WHERE ctd.MADONDICHVU = ?
            ORDER BY ctd.MACHITIETDONDICHVU
        """
        return self._execute_query(query, (order_id,))
    
    def add_item(
        self,
        order_id: int,
        service_id: int,
        quantity: int,
        unit_price: float
    ) -> bool:
        """Thêm item vào đơn"""
        total = quantity * unit_price
        
        # Insert detail
        query = """
            INSERT INTO CHITIETDONDICHVU (MADONDICHVU, MADICHVU, SOLUONG, DONGIA, THANHTIEN)
            VALUES (?, ?, ?, ?, ?)
        """
        params = (order_id, service_id, quantity, unit_price, total)
        
        if not self._execute_non_query(query, params):
            return False
        
        # Update order total
        update_query = """
            UPDATE DONDICHVU
            SET TONGTIEN = (
                SELECT SUM(THANHTIEN) FROM CHITIETDONDICHVU WHERE MADONDICHVU = ?
            )
            WHERE MADONDICHVU = ?
        """
        return self._execute_non_query(update_query, (order_id, order_id))
    
    def create_order_with_items(
        self,
        customer_id: int,
        computer_id: int,
        session_id: int,
        items: List[Dict[str, Any]]  # [{"service_id": 1, "quantity": 2, "price": 15000}, ...]
    ) -> Optional[int]:
        """Tạo đơn với nhiều items"""
        order_id = self.create(customer_id, computer_id, session_id)
        if not order_id:
            return None
        
        for item in items:
            service_id = item.get('service_id')
            quantity = item.get('quantity', 1)
            price = item.get('price', 0)
            
            if not self.add_item(order_id, service_id, quantity, price):
                return None
        
        return order_id
