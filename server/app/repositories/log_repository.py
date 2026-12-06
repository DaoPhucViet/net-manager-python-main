"""
Log Repository - Repository cho bảng NHATKYHETHONG
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from .base_repository import BaseRepository


class LogRepository(BaseRepository):
    """Repository cho bảng NHATKYHETHONG (Nhật ký hệ thống)"""
    
    table_name = "NHATKYHETHONG"
    primary_key = "MANHATKY"
    
    # Action constants
    ACTION_LOGIN = "ĐĂNG NHẬP"
    ACTION_LOGOUT = "ĐĂNG XUẤT"
    ACTION_START_SESSION = "BẮT ĐẦU PHIÊN"
    ACTION_END_SESSION = "KẾT THÚC PHIÊN"
    ACTION_ORDER_SERVICE = "GỌI DỊCH VỤ"
    ACTION_PAYMENT = "THANH TOÁN"
    ACTION_RECHARGE = "NẠP TIỀN"
    ACTION_CREATE_CUSTOMER = "TẠO KHÁCH HÀNG"
    ACTION_UPDATE_CUSTOMER = "CẬP NHẬT KHÁCH HÀNG"
    ACTION_LOCK_COMPUTER = "KHÓA MÁY"
    ACTION_UNLOCK_COMPUTER = "MỞ KHÓA MÁY"
    ACTION_LOCK_CUSTOMER = "KHÓA"
    ACTION_UNLOCK_CUSTOMER = "MỞ KHÓA"
    ACTION_UPDATE_COMPUTER = "CẬP NHẬT MÁY"
    ACTION_CREATE_INVOICE = "TẠO HÓA ĐƠN"
    ACTION_APPLY_PROMOTION = "ÁP DỤNG KHUYẾN MÃI"
    
    def get_all(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Lấy tất cả log (giới hạn số lượng)"""
        query = """
            SELECT MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG
            FROM NHATKYHETHONG
            ORDER BY THOIGIAN DESC
        """
        # Add TOP clause for SQL Server
        if limit:
            query = f"""
                SELECT TOP ({limit}) 
                    MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG
                FROM NHATKYHETHONG
                ORDER BY THOIGIAN DESC
            """
        return self._execute_query(query)
    
    def get_by_id(self, log_id: int) -> Optional[Dict[str, Any]]:
        """Lấy log theo ID"""
        query = """
            SELECT MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG
            FROM NHATKYHETHONG
            WHERE MANHATKY = ?
        """
        results = self._execute_query(query, (log_id,))
        return results[0] if results else None
    
    def get_by_action(self, action: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Lấy log theo hành động"""
        query = f"""
            SELECT TOP ({limit})
                MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG
            FROM NHATKYHETHONG
            WHERE HANHDONG = ?
            ORDER BY THOIGIAN DESC
        """
        return self._execute_query(query, (action,))
    
    def get_by_target(self, target_type: str, target_id: int = None) -> List[Dict[str, Any]]:
        """Lấy log theo đối tượng"""
        if target_id:
            query = """
                SELECT MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG
                FROM NHATKYHETHONG
                WHERE DOITUONG = ? AND MADOITUONG = ?
                ORDER BY THOIGIAN DESC
            """
            return self._execute_query(query, (target_type, target_id))
        else:
            query = """
                SELECT MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG
                FROM NHATKYHETHONG
                WHERE DOITUONG = ?
                ORDER BY THOIGIAN DESC
            """
            return self._execute_query(query, (target_type,))
    
    def get_by_date_range(
        self,
        start_date: str,
        end_date: str,
        limit: int = 500
    ) -> List[Dict[str, Any]]:
        """Lấy log trong khoảng ngày"""
        query = f"""
            SELECT TOP ({limit})
                MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG
            FROM NHATKYHETHONG
            WHERE THOIGIAN BETWEEN ? AND ?
            ORDER BY THOIGIAN DESC
        """
        return self._execute_query(query, (start_date, end_date))
    
    def get_recent(self, hours: int = 24, limit: int = 100) -> List[Dict[str, Any]]:
        """Lấy log gần đây"""
        query = f"""
            SELECT TOP ({limit})
                MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG
            FROM NHATKYHETHONG
            WHERE THOIGIAN >= DATEADD(hour, -?, GETDATE())
            ORDER BY THOIGIAN DESC
        """
        return self._execute_query(query, (hours,))
    
    def create(
        self,
        action: str,
        target_type: str,
        target_id: int = None,
        content: str = None
    ) -> Optional[int]:
        """Tạo log mới"""
        query = """
            INSERT INTO NHATKYHETHONG (HANHDONG, DOITUONG, MADOITUONG, NOIDUNG)
            VALUES (?, ?, ?, ?);
            SELECT SCOPE_IDENTITY();
        """
        params = (action, target_type, target_id, content)
        return self._execute_insert_with_id(query, params)
    
    # ========== Convenience methods for common actions ==========
    
    def log_login(self, customer_id: int, customer_name: str = None) -> Optional[int]:
        """Ghi log đăng nhập"""
        content = f"Đăng nhập: {customer_name or customer_id}"
        return self.create(self.ACTION_LOGIN, "KHACHHANG", customer_id, content)
    
    def log_logout(self, customer_id: int, customer_name: str = None) -> Optional[int]:
        """Ghi log đăng xuất"""
        content = f"Đăng xuất: {customer_name or customer_id}"
        return self.create(self.ACTION_LOGOUT, "KHACHHANG", customer_id, content)
    
    def log_start_session(
        self,
        session_id: int,
        customer_id: int,
        computer_id: int
    ) -> Optional[int]:
        """Ghi log bắt đầu phiên"""
        content = f"Bắt đầu phiên chơi #M{computer_id}"
        return self.create(self.ACTION_START_SESSION, "PHIENCHOI", session_id, content)
    
    def log_end_session(
        self,
        session_id: int,
        customer_id: int,
        computer_id: int,
        total_cost: float
    ) -> Optional[int]:
        """Ghi log kết thúc phiên"""
        content = f"Kết thúc phiên #M{computer_id} - Thành tiền: {total_cost:,.0f}đ"
        return self.create(self.ACTION_END_SESSION, "PHIENCHOI", session_id, content)
    
    def log_order_service(
        self,
        order_id: int,
        customer_id: int,
        total: float
    ) -> Optional[int]:
        """Ghi log gọi dịch vụ"""
        content = f"Gọi dịch vụ - Tổng: {total:,.0f}đ"
        return self.create(self.ACTION_ORDER_SERVICE, "DONDICHVU", order_id, content)
    
    def log_payment(
        self,
        invoice_id: int,
        customer_id: int,
        amount: float
    ) -> Optional[int]:
        """Ghi log thanh toán"""
        content = f"Thanh toán hóa đơn #{invoice_id} - Số tiền: {amount:,.0f}đ"
        return self.create(self.ACTION_PAYMENT, "HOADON", invoice_id, content)
    
    def log_recharge(
        self,
        customer_id: int,
        amount: float,
        new_balance: float
    ) -> Optional[int]:
        """Ghi log nạp tiền"""
        content = f"Nạp tiền: {amount:,.0f}đ - Số dư mới: {new_balance:,.0f}đ"
        return self.create(self.ACTION_RECHARGE, "KHACHHANG", customer_id, content)
    
    def log_computer_lock(self, computer_id: int, computer_name: str) -> Optional[int]:
        """Ghi log khóa máy"""
        content = f"Khóa máy: {computer_name}"
        return self.create(self.ACTION_LOCK_COMPUTER, "MAYTRAM", computer_id, content)
    
    def log_computer_unlock(self, computer_id: int, computer_name: str) -> Optional[int]:
        """Ghi log mở khóa máy"""
        content = f"Mở khóa máy: {computer_name}"
        return self.create(self.ACTION_UNLOCK_COMPUTER, "MAYTRAM", computer_id, content)
    
    def log_customer_lock(self, customer_id: int, reason: str = None) -> Optional[int]:
        """Ghi log khóa khách hàng"""
        content = f"Khóa tài khoản. Lý do: {reason or 'Không rõ'}"
        return self.create(self.ACTION_LOCK_CUSTOMER, "KHACHHANG", customer_id, content)
    
    def log_customer_unlock(self, customer_id: int) -> Optional[int]:
        """Ghi log mở khóa khách hàng"""
        content = "Mở khóa tài khoản"
        return self.create(self.ACTION_UNLOCK_CUSTOMER, "KHACHHANG", customer_id, content)
    
    def log_action(self, action: str, target_type: str, target_id: int, content: str = None) -> Optional[int]:
        """Ghi log hành động tùy ý"""
        return self.create(action, target_type, target_id, content)
    
    def get_statistics(self, days: int = 30) -> Dict[str, Any]:
        """Lấy thống kê log"""
        query = f"""
            SELECT 
                HANHDONG,
                COUNT(*) AS SOLAN
            FROM NHATKYHETHONG
            WHERE THOIGIAN >= DATEADD(day, -?, GETDATE())
            GROUP BY HANHDONG
            ORDER BY SOLAN DESC
        """
        results = self._execute_query(query, (days,))
        
        stats = {}
        total = 0
        for row in results:
            action = row['HANHDONG']
            count = row['SOLAN']
            stats[action] = count
            total += count
        
        stats['TỔNG'] = total
        return stats
    
    def clear_old_logs(self, days: int = 90) -> int:
        """Xóa log cũ (giữ lại N ngày gần nhất)"""
        query = """
            DELETE FROM NHATKYHETHONG
            WHERE THOIGIAN < DATEADD(day, -?, GETDATE())
        """
        
        conn = self._get_connection()
        if not conn:
            return 0
        
        try:
            cursor = conn.cursor()
            cursor.execute(query, (days,))
            count = cursor.rowcount
            conn.commit()
            cursor.close()
            return count
        except Exception as e:
            print(f"❌ Error clearing old logs: {e}")
            return 0
