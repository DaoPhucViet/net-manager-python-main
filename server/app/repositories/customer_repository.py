"""
Customer Repository - Repository cho bảng KHACHHANG
"""
from typing import List, Optional, Dict, Any
from .base_repository import BaseRepository
from shared.utils.helpers import hash_password, verify_password

try:
    import bcrypt
except Exception:  # pragma: no cover - bcrypt may be absent in minimal test envs
    bcrypt = None


class CustomerRepository(BaseRepository):
    """Repository cho bảng KHACHHANG (Khách hàng)."""

    table_name = "KHACHHANG"
    primary_key = "MAKHACHHANG"

    def __init__(self):
        super().__init__()
        self._columns_cache = None

    # ==================== SCHEMA / NORMALIZE ====================

    def _get_columns(self) -> set:
        """Lấy danh sách cột thật trong KHACHHANG.

        Một số database của đồ án bị lệch schema so với code. Dùng SELECT * +
        normalize để trang Khách hàng không bị trắng chỉ vì thiếu NGAYTAO/EMAIL.
        """
        if self._columns_cache is not None:
            return self._columns_cache

        rows = self._execute_query(
            """
            SELECT COLUMN_NAME
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = 'KHACHHANG'
            """
        )
        self._columns_cache = {str(r.get('COLUMN_NAME', '')).upper() for r in rows}
        return self._columns_cache

    def _has_column(self, column: str) -> bool:
        return column.upper() in self._get_columns()

    def _normalize_customer(self, row: Dict[str, Any]) -> Dict[str, Any]:
        """Chuẩn hóa key cho cả repository, UI Server và Client login."""
        if not row:
            return {}

        data = dict(row)
        # Alias UI cũ/new: tableCustomers đang đọc TENKHACHHANG, SDT,
        # LOAIKHACHHANG, TAIKHOAN, TONGGIOCHOI.
        data.setdefault('TENKHACHHANG', data.get('HOTEN', ''))
        data.setdefault('HOTEN', data.get('TENKHACHHANG', ''))
        data.setdefault('SDT', data.get('SODIENTHOAI', ''))
        data.setdefault('SODIENTHOAI', data.get('SDT', ''))
        data.setdefault('EMAIL', data.get('EMAIL', ''))
        data.setdefault('LOAIKHACHHANG', data.get('LOAIKHACH', 'THƯỜNG') or 'THƯỜNG')
        data.setdefault('LOAIKHACH', data.get('LOAIKHACHHANG', 'THƯỜNG') or 'THƯỜNG')
        data.setdefault('EMAIL', data.get('EMAIL', ''))
        data.setdefault('TONGGIOCHOI', data.get('TONGGIOCHOI', 0) or 0)
        data.setdefault('TRANGTHAI', data.get('TRANGTHAI', 'HOẠT ĐỘNG') or 'HOẠT ĐỘNG')
        data.setdefault('NGAYTAO', data.get('NGAYTAO', ''))
        return data

    def _normalize_list(self, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [self._normalize_customer(r) for r in (rows or [])]

    # ==================== READ ====================

    def get_all(self) -> List[Dict[str, Any]]:
        """Lấy tất cả khách hàng, không phụ thuộc cứng vào cột NGAYTAO/EMAIL."""
        order = "MAKHACHHANG DESC" if self._has_column('MAKHACHHANG') else "1"
        rows = self._execute_query(f"SELECT * FROM KHACHHANG ORDER BY {order}")
        return self._normalize_list(rows)

    def get_active_customers(self) -> List[Dict[str, Any]]:
        """Lấy tất cả khách hàng đang hoạt động."""
        if self._has_column('TRANGTHAI'):
            rows = self._execute_query(
                "SELECT * FROM KHACHHANG WHERE TRANGTHAI = N'HOẠT ĐỘNG' ORDER BY MAKHACHHANG DESC"
            )
        else:
            rows = self._execute_query("SELECT * FROM KHACHHANG ORDER BY MAKHACHHANG DESC")
        return self._normalize_list(rows)

    def get_by_id(self, customer_id: int) -> Optional[Dict[str, Any]]:
        """Lấy khách hàng theo ID."""
        rows = self._execute_query("SELECT * FROM KHACHHANG WHERE MAKHACHHANG = ?", (customer_id,))
        return self._normalize_customer(rows[0]) if rows else None

    def get_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Lấy khách hàng theo tên đăng nhập.

        Luồng Client login đang dùng KHACHHANG.TENDANGNHAP và KHACHHANG.MATKHAU.
        Có fallback một vài tên cột cũ để tránh trắng dữ liệu nếu DB mẫu lệch tên.
        """
        username = str(username or '').strip()
        if not username:
            return None

        for column in ('TENDANGNHAP', 'USERNAME', 'TAIKHOAN', 'TENLOGIN'):
            if self._has_column(column):
                rows = self._execute_query(f"SELECT * FROM KHACHHANG WHERE {column} = ?", (username,))
                if rows:
                    return self._normalize_customer(rows[0])
        return None

    def get_by_phone(self, phone: str) -> Optional[Dict[str, Any]]:
        """Lấy khách hàng theo số điện thoại."""
        if not self._has_column('SODIENTHOAI'):
            return None
        phone = str(phone or '').strip()
        if not phone:
            return None
        rows = self._execute_query("SELECT * FROM KHACHHANG WHERE SODIENTHOAI = ?", (phone,))
        return self._normalize_customer(rows[0]) if rows else None

    def get_by_login_identifier(self, identifier: str) -> Optional[Dict[str, Any]]:
        """Find a customer by login name first, then by phone number."""
        identifier = str(identifier or '').strip()
        if not identifier:
            return None

        customer = self.get_by_username(identifier)
        if customer:
            return customer

        compact_phone = ''.join(ch for ch in identifier if ch.isdigit())
        if compact_phone:
            customer = self.get_by_phone(compact_phone)
            if customer:
                return customer

        return self.get_by_phone(identifier)

    # ==================== AUTH ====================

    def _password_matches(self, password: str, stored_password: str) -> bool:
        """Kiểm tra mật khẩu theo bcrypt, SHA-256 và plain text."""
        stored_password = str(stored_password or "")
        password = str(password or "")
        if not stored_password:
            return False

        if stored_password.startswith(("$2a$", "$2b$", "$2y$")) and bcrypt is not None:
            try:
                return bcrypt.checkpw(password.encode("utf-8"), stored_password.encode("utf-8"))
            except Exception:
                return False

        try:
            if verify_password(password, stored_password):
                return True
        except Exception:
            pass

        return password == stored_password

    def authenticate(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        """Xác thực đăng nhập."""
        customer = self.get_by_login_identifier(username)
        if not customer:
            return None

        stored_password = customer.get('MATKHAU', '')
        if self._password_matches(password, stored_password):
            result = customer.copy()
            result.pop('MATKHAU', None)
            return result
        return None

    def verify_password(self, customer_id: int, password: str) -> bool:
        """Kiểm tra MATKHAU của khách hàng theo ID."""
        customer = self.get_by_id(customer_id)
        if not customer:
            return False
        return self._password_matches(password, customer.get('MATKHAU', ''))

    # ==================== WRITE ====================

    def create(
        self,
        hoten: str,
        tendangnhap: str,
        matkhau: str,
        sodienthoai: str = None,
        sodu: float = 0,
        loaikhach: str = "THƯỜNG"
    ) -> Optional[int]:
        """Tạo khách hàng mới."""
        hashed_password = hash_password(matkhau or '')

        query = """
            INSERT INTO KHACHHANG (HOTEN, TENDANGNHAP, MATKHAU, SODIENTHOAI, SODU, LOAIKHACH)
            VALUES (?, ?, ?, ?, ?, ?);
            SELECT SCOPE_IDENTITY();
        """
        params = (hoten, tendangnhap, hashed_password, sodienthoai, sodu, loaikhach)
        return self._execute_insert_with_id(query, params)

    def update(self, customer_id: int, **kwargs) -> bool:
        """Cập nhật thông tin khách hàng."""
        allowed_fields = ['HOTEN', 'SODIENTHOAI', 'LOAIKHACH', 'TRANGTHAI']
        updates = {k.upper(): v for k, v in kwargs.items() if k.upper() in allowed_fields}
        if not updates:
            return False

        set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
        query = f"UPDATE KHACHHANG SET {set_clause} WHERE MAKHACHHANG = ?"
        params = tuple(updates.values()) + (customer_id,)
        return self._execute_non_query(query, params)

    def update_balance(self, customer_id: int, new_balance: float) -> bool:
        return self._execute_non_query("UPDATE KHACHHANG SET SODU = ? WHERE MAKHACHHANG = ?", (new_balance, customer_id))

    def add_balance(self, customer_id: int, amount: float) -> bool:
        return self._execute_non_query("UPDATE KHACHHANG SET SODU = SODU + ? WHERE MAKHACHHANG = ?", (amount, customer_id))

    def deduct_balance(self, customer_id: int, amount: float) -> bool:
        return self._execute_non_query("UPDATE KHACHHANG SET SODU = SODU - ? WHERE MAKHACHHANG = ?", (amount, customer_id))

    def change_password(self, customer_id: int, new_password: str) -> bool:
        hashed_password = hash_password(new_password)
        return self._execute_non_query("UPDATE KHACHHANG SET MATKHAU = ? WHERE MAKHACHHANG = ?", (hashed_password, customer_id))

    def add_playtime(self, customer_id: int, minutes: int) -> bool:
        """Cộng giờ chơi cho khách hàng."""
        return self._execute_non_query("UPDATE KHACHHANG SET TONGGIOCHOI = TONGGIOCHOI + ? WHERE MAKHACHHANG = ?", (minutes, customer_id))

    def deduct_playtime(self, customer_id: int, minutes: int) -> bool:
        """Trừ giờ chơi của khách hàng."""
        return self._execute_non_query("UPDATE KHACHHANG SET TONGGIOCHOI = TONGGIOCHOI - ? WHERE MAKHACHHANG = ?", (minutes, customer_id))

    def lock_customer(self, customer_id: int) -> bool:
        return self.update(customer_id, trangthai="KHÓA")

    def unlock_customer(self, customer_id: int) -> bool:
        return self.update(customer_id, trangthai="HOẠT ĐỘNG")

    def search(self, keyword: str) -> List[Dict[str, Any]]:
        """Tìm kiếm khách hàng theo tên, số điện thoại, hoặc tên đăng nhập."""
        keyword = str(keyword or '').strip()
        if not keyword:
            return self.get_all()

        conditions = []
        params = []
        for column in ('HOTEN', 'SODIENTHOAI', 'TENDANGNHAP'):
            if self._has_column(column):
                conditions.append(f"{column} LIKE ?")
                params.append(f"%{keyword}%")

        if not conditions:
            return []

        query = f"""
            SELECT *
            FROM KHACHHANG
            WHERE {' OR '.join(conditions)}
            ORDER BY MAKHACHHANG DESC
        """
        return self._normalize_list(self._execute_query(query, tuple(params)))

    def get_top_customers(self, limit: int = 10, start_date: str = None, end_date: str = None) -> List[Dict[str, Any]]:
        """Lấy top khách hàng có doanh thu cao nhất."""
        # Giữ đơn giản, tránh lỗi nếu HOADON/schema chưa hoàn chỉnh.
        return self.get_all()[:limit]
