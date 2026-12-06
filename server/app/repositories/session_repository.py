"""
Session Repository - Repository cho bảng PHIENCHOI
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from .base_repository import BaseRepository


class SessionRepository(BaseRepository):
    """Repository cho bảng PHIENCHOI (Phiên chơi)"""
    
    table_name = "PHIENCHOI"
    primary_key = "MAPHIEN"
    
    # Status constants
    STATUS_PLAYING = "ĐANG CHƠI"
    STATUS_ENDED = "ĐÃ KẾT THÚC"
    STATUS_CANCELLED = "ĐÃ HỦY"

    _columns_cache = None

    def _get_columns(self) -> set:
        """Return PHIENCHOI columns for schema-compatible writes."""
        if SessionRepository._columns_cache is not None:
            return SessionRepository._columns_cache

        rows = self._execute_query(
            """
            SELECT COLUMN_NAME
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = 'PHIENCHOI'
            """
        )
        SessionRepository._columns_cache = {str(r.get('COLUMN_NAME', '')).upper() for r in rows}
        return SessionRepository._columns_cache

    def _has_column(self, column: str) -> bool:
        return column.upper() in self._get_columns()
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Lấy tất cả phiên chơi"""
        query = """
            SELECT p.MAPHIEN, p.MAKHACHHANG, p.MAMAY, p.THOIGIANBATDAU,
                   p.THOIGIANKETTHUC, p.TONGTHOIGIANPHUT, p.DONGIAGIO, 
                   p.THANHTIEN, p.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG, m.TENMAY AS TENMAY
            FROM PHIENCHOI p
            LEFT JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
            LEFT JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
            ORDER BY p.MAPHIEN DESC
        """
        return self._execute_query(query)
    
    def get_by_id(self, session_id: int) -> Optional[Dict[str, Any]]:
        """Lấy phiên chơi theo ID"""
        query = """
            SELECT p.MAPHIEN, p.MAKHACHHANG, p.MAMAY, p.THOIGIANBATDAU,
                   p.THOIGIANKETTHUC, p.TONGTHOIGIANPHUT, p.DONGIAGIO, 
                   p.THANHTIEN, p.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG, m.TENMAY AS TENMAY
            FROM PHIENCHOI p
            LEFT JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
            LEFT JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
            WHERE p.MAPHIEN = ?
        """
        results = self._execute_query(query, (session_id,))
        return results[0] if results else None
    
    def get_active_sessions(self) -> List[Dict[str, Any]]:
        """Lấy các phiên đang chơi với thông tin realtime"""
        query = """
            SELECT p.MAPHIEN, p.MAKHACHHANG, p.MAMAY, p.THOIGIANBATDAU,
                   p.TONGTHOIGIANPHUT, p.DONGIAGIO, p.THANHTIEN, p.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG, k.SODU AS SODUKHACHHANG,
                   m.TENMAY AS TENMAY, m.LOAIMAY
            FROM PHIENCHOI p
            INNER JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
            INNER JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
            WHERE p.TRANGTHAI = N'ĐANG CHƠI'
            ORDER BY p.THOIGIANBATDAU DESC
        """
        results = self._execute_query(query)

        # Tính thời gian realtime và tiền tạm tính
        for r in results:
            start_time = r.get('THOIGIANBATDAU')
            if start_time:
                # Tính thời gian đã chơi (phút)
                now = datetime.now()
                if not isinstance(start_time, datetime):
                    text = str(start_time).replace("T", " ").strip()
                    if "." in text:
                        text = text.split(".", 1)[0]
                    try:
                        start_time = datetime.fromisoformat(text)
                    except ValueError:
                        try:
                            start_time = datetime.strptime(text, '%Y-%m-%d %H:%M:%S')
                        except ValueError:
                            start_time = now
                elapsed = (now - start_time).total_seconds() / 60
                r['THOIGIANPHUT'] = int(elapsed)
                # Tính tiền tạm tính
                price_per_hour = float(r.get('DONGIAGIO', 0))
                r['TIENTAMTINH'] = round((elapsed / 60) * price_per_hour)
            else:
                r['THOIGIANPHUT'] = 0
                r['TIENTAMTINH'] = 0

        return results
    
    def get_active_session_by_computer(self, computer_id: int) -> Optional[Dict[str, Any]]:
        """Lấy phiên đang chơi của một máy"""
        query = """
            SELECT p.MAPHIEN, p.MAKHACHHANG, p.MAMAY, p.THOIGIANBATDAU,
                   p.DONGIAGIO, p.THANHTIEN, p.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG, k.SODU AS SODUKHACHHANG,
                   m.TENMAY AS TENMAY, m.LOAIMAY
            FROM PHIENCHOI p
            LEFT JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
            LEFT JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
            WHERE p.MAMAY = ? AND p.TRANGTHAI = N'ĐANG CHƠI'
        """
        results = self._execute_query(query, (computer_id,))
        return results[0] if results else None
    
    def get_active_session_by_customer(self, customer_id: int) -> Optional[Dict[str, Any]]:
        """Lấy phiên đang chơi của một khách hàng"""
        query = """
            SELECT p.MAPHIEN, p.MAKHACHHANG, p.MAMAY, p.THOIGIANBATDAU,
                   p.DONGIAGIO, p.THANHTIEN, p.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG, k.SODU AS SODUKHACHHANG,
                   m.TENMAY AS TENMAY, m.LOAIMAY,
                   m.TRANGTHAI AS TRANGTHAI_MAY
            FROM PHIENCHOI p
            INNER JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
            LEFT JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
            WHERE p.MAKHACHHANG = ? AND p.TRANGTHAI = N'ĐANG CHƠI'
        """
        results = self._execute_query(query, (customer_id,))
        return results[0] if results else None

    def get_active_session_by_customer_ignore_machine(self, customer_id: int) -> Optional[Dict[str, Any]]:
        """Lấy phiên đang chơi mà không cần máy tồn tại (dùng cho phát hiện phiên treo)."""
        query = """
            SELECT p.MAPHIEN, p.MAKHACHHANG, p.MAMAY, p.THOIGIANBATDAU,
                   p.DONGIAGIO, p.THANHTIEN, p.TRANGTHAI
            FROM PHIENCHOI p
            WHERE p.MAKHACHHANG = ? AND p.TRANGTHAI = N'ĐANG CHƠI'
        """
        results = self._execute_query(query, (customer_id,))
        return results[0] if results else None
    
    def get_by_customer(self, customer_id: int) -> List[Dict[str, Any]]:
        """Lấy tất cả phiên của một khách hàng"""
        query = """
            SELECT p.MAPHIEN, p.MAKHACHHANG, p.MAMAY, p.THOIGIANBATDAU,
                   p.THOIGIANKETTHUC, p.TONGTHOIGIANPHUT, p.DONGIAGIO, 
                   p.THANHTIEN, p.TRANGTHAI,
                   m.TENMAY AS TENMAY
            FROM PHIENCHOI p
            LEFT JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
            WHERE p.MAKHACHHANG = ?
            ORDER BY p.THOIGIANBATDAU DESC
        """
        return self._execute_query(query, (customer_id,))
    
    def get_by_computer(self, computer_id: int) -> List[Dict[str, Any]]:
        """Lấy tất cả phiên của một máy"""
        query = """
            SELECT p.MAPHIEN, p.MAKHACHHANG, p.MAMAY, p.THOIGIANBATDAU,
                   p.THOIGIANKETTHUC, p.TONGTHOIGIANPHUT, p.DONGIAGIO, 
                   p.THANHTIEN, p.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG
            FROM PHIENCHOI p
            LEFT JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
            WHERE p.MAMAY = ?
            ORDER BY p.THOIGIANBATDAU DESC
        """
        return self._execute_query(query, (computer_id,))
    
    def get_by_date_range(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """Lấy phiên chơi trong khoảng ngày"""
        query = """
            SELECT p.MAPHIEN, p.MAKHACHHANG, p.MAMAY, p.THOIGIANBATDAU,
                   p.THOIGIANKETTHUC, p.TONGTHOIGIANPHUT, p.DONGIAGIO, 
                   p.THANHTIEN, p.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG, m.TENMAY AS TENMAY
            FROM PHIENCHOI p
            LEFT JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
            LEFT JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
            WHERE p.THOIGIANBATDAU BETWEEN ? AND ?
            ORDER BY p.THOIGIANBATDAU DESC
        """
        return self._execute_query(query, (start_date, end_date))
    
    def start_session(
        self,
        customer_id: int,
        computer_id: int,
        price_per_hour: float,
        computer_type: str = "THƯỜNG"
    ) -> Optional[int]:
        """
        Bắt đầu phiên chơi mới.
        Trả về ID của phiên vừa tạo, hoặc None nếu máy đã có phiên ĐANG CHƠI.
        """
        now = datetime.now()

        # GUARD: Reject if this machine already has an active session.
        # This is the last line of defence against duplicate PHIENCHOI rows
        # for the same MAMAY when the SessionService check is bypassed or
        # races.
        existing = self.get_active_session_by_computer(computer_id)
        if existing:
            self.logger.warning(
                "Machine %d already has an active session #%s; refusing duplicate start",
                computer_id, existing.get('MAPHIEN')
            )
            return None

        if self._has_column("LOAIMAY"):
            query = """
                INSERT INTO PHIENCHOI (MAKHACHHANG, MAMAY, LOAIMAY, DONGIAGIO, THOIGIANBATDAU, TRANGTHAI)
                VALUES (?, ?, ?, ?, ?, N'ĐANG CHƠI');
                SELECT SCOPE_IDENTITY();
            """
            params = (customer_id, computer_id, computer_type, price_per_hour, now)
        else:
            query = """
                INSERT INTO PHIENCHOI (MAKHACHHANG, MAMAY, DONGIAGIO, THOIGIANBATDAU, TRANGTHAI)
                VALUES (?, ?, ?, ?, N'ĐANG CHƠI');
                SELECT SCOPE_IDENTITY();
            """
            params = (customer_id, computer_id, price_per_hour, now)
        session_id = self._execute_insert_with_id(query, params)
        return int(session_id) if session_id is not None else None
    
    def end_session(
        self,
        session_id: int,
        end_time: datetime = None,
        total_minutes: int = 0,
        total_cost: float = 0.0
    ) -> bool:
        """Kết thúc phiên chơi"""
        if end_time is None:
            end_time = datetime.now()

        set_clauses = []
        params = []
        if self._has_column("THOIGIANKETTHUC"):
            set_clauses.append("THOIGIANKETTHUC = ?")
            params.append(end_time)
        if self._has_column("TONGTHOIGIANPHUT"):
            set_clauses.append("TONGTHOIGIANPHUT = ?")
            params.append(total_minutes)
        if self._has_column("THANHTIEN"):
            set_clauses.append("THANHTIEN = ?")
            params.append(total_cost)
        set_clauses.append("TRANGTHAI = ?")
        params.extend([self.STATUS_ENDED, session_id])
        query = f"UPDATE PHIENCHOI SET {', '.join(set_clauses)} WHERE MAPHIEN = ?"
        return self._execute_non_query(query, tuple(params))
    
    def update_running_charge(self, session_id: int, total_minutes: int, total_cost: float) -> bool:
        """Update the active session charge accumulator without ending it."""
        set_clauses = []
        params = []
        if self._has_column("TONGTHOIGIANPHUT"):
            set_clauses.append("TONGTHOIGIANPHUT = ?")
            params.append(total_minutes)
        if self._has_column("THANHTIEN"):
            set_clauses.append("THANHTIEN = ?")
            params.append(total_cost)
        if not set_clauses:
            return True

        params.extend([session_id, self.STATUS_PLAYING])
        query = f"UPDATE PHIENCHOI SET {', '.join(set_clauses)} WHERE MAPHIEN = ? AND TRANGTHAI = ?"
        return self._execute_non_query(query, tuple(params))

    def cancel_session(self, session_id: int) -> bool:
        set_clauses = []
        params = []
        if self._has_column("THOIGIANKETTHUC"):
            set_clauses.append("THOIGIANKETTHUC = ?")
            params.append(datetime.now())
        if self._has_column("TONGTHOIGIANPHUT"):
            set_clauses.append("TONGTHOIGIANPHUT = ?")
            params.append(self.calculate_duration(session_id))
        if self._has_column("THANHTIEN"):
            set_clauses.append("THANHTIEN = ?")
            params.append(0)
        set_clauses.append("TRANGTHAI = ?")
        params.append(self.STATUS_CANCELLED)
        query = f"UPDATE PHIENCHOI SET {', '.join(set_clauses)} WHERE MAPHIEN = ? AND TRANGTHAI = ?"
        params.append(session_id)
        return self._execute_non_query(query, tuple(params))
    
    def update_price(self, session_id: int, new_price: float) -> bool:
        """Cập nhật đơn giá của phiên"""
        query = "UPDATE PHIENCHOI SET DONGIAGIO = ? WHERE MAPHIEN = ?"
        return self._execute_non_query(query, (new_price, session_id))
    
    def update_computer_type(self, session_id: int, computer_type: str) -> bool:
        """Cập nhật loại máy của phiên"""
        if not self._has_column("LOAIMAY"):
            return True
        query = "UPDATE PHIENCHOI SET LOAIMAY = ? WHERE MAPHIEN = ?"
        return self._execute_non_query(query, (computer_type, session_id))
    
    def calculate_duration(self, session_id: int) -> int:
        """Return elapsed whole minutes for an active or ended session."""
        session = self.get_by_id(session_id)
        if not session:
            return 0

        if session.get('TRANGTHAI') != self.STATUS_PLAYING and session.get('TONGTHOIGIANPHUT') not in (None, ""):
            try:
                return max(0, int(session.get('TONGTHOIGIANPHUT') or 0))
            except (TypeError, ValueError):
                pass

        start_time = session.get('THOIGIANBATDAU')
        end_time = session.get('THOIGIANKETTHUC') or datetime.now()
        if not start_time:
            return 0

        def _parse(value):
            if isinstance(value, datetime):
                return value
            text = str(value or "").replace("T", " ").strip()
            if "." in text:
                text = text.split(".", 1)[0]
            try:
                return datetime.fromisoformat(text)
            except ValueError:
                return datetime.strptime(text, "%Y-%m-%d %H:%M:%S")

        try:
            start = _parse(start_time)
            end = _parse(end_time)
            return max(0, int((end - start).total_seconds() // 60))
        except Exception:
            return 0

    def get_current_cost(self, session_id: int) -> Dict[str, Any]:
        """Tính tiền hiện tại của phiên đang chơi"""
        session = self.get_by_id(session_id)
        if not session or session['TRANGTHAI'] != 'ĐANG CHƠI':
            return {'minutes': 0, 'cost': 0.0}
        
        start_time = session['THOIGIANBATDAU']
        if not isinstance(start_time, datetime):
            text = str(start_time or "").replace("T", " ").strip()
            if "." in text:
                text = text.split(".", 1)[0]
            try:
                start_time = datetime.fromisoformat(text)
            except ValueError:
                try:
                    start_time = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    start_time = datetime.now()
        
        current_time = datetime.now()
        delta = current_time - start_time
        minutes = int(delta.total_seconds() // 60)
        hours = minutes / 60.0
        cost = round(hours * session['DONGIAGIO'], 2)
        
        return {'minutes': minutes, 'cost': cost}
    
    def count_active(self) -> int:
        """Đếm số phiên đang chơi"""
        query = "SELECT COUNT(*) FROM PHIENCHOI WHERE TRANGTHAI = N'ĐANG CHƠI'"
        result = self._execute_scalar(query)
        return result or 0
    
    def get_ended_sessions(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Lấy các phiên đã kết thúc"""
        query = """
            SELECT p.MAPHIEN, p.MAKHACHHANG, p.MAMAY, p.THOIGIANBATDAU,
                   p.THOIGIANKETTHUC, p.TONGTHOIGIANPHUT, p.DONGIAGIO,
                   p.THANHTIEN, p.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG,
                   m.TENMAY AS TENMAY
            FROM PHIENCHOI p
            LEFT JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
            LEFT JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
            WHERE p.TRANGTHAI IN (N'ĐÃ KẾT THÚC', N'ĐÃ HỦY')
            ORDER BY p.THOIGIANKETTHUC DESC
            OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY
        """
        return self._execute_query(query, (limit,))
    
    def get_statistics(self, start_date: str = None, end_date: str = None) -> Dict[str, Any]:
        """Lấy thống kê phiên chơi"""
        if start_date and end_date:
            query = """
                SELECT 
                    COUNT(*) AS TONGPHIEN,
                    SUM(TONGTHOIGIANPHUT) AS TONGTHOIGIAN,
                    SUM(THANHTIEN) AS TONGDOANHTHU,
                    AVG(TONGTHOIGIANPHUT) AS TBTHOIGIAN,
                    AVG(THANHTIEN) AS TBDOANHTHU
                FROM PHIENCHOI
                WHERE THOIGIANBATDAU BETWEEN ? AND ?
                      AND TRANGTHAI = N'ĐÃ KẾT THÚC'
            """
            results = self._execute_query(query, (start_date, end_date))
        else:
            query = """
                SELECT 
                    COUNT(*) AS TONGPHIEN,
                    SUM(TONGTHOIGIANPHUT) AS TONGTHOIGIAN,
                    SUM(THANHTIEN) AS TONGDOANHTHU,
                    AVG(TONGTHOIGIANPHUT) AS TBTHOIGIAN,
                    AVG(THANHTIEN) AS TBDOANHTHU
                FROM PHIENCHOI
                WHERE TRANGTHAI = N'ĐÃ KẾT THÚC'
            """
            results = self._execute_query(query)
        
        if results:
            return results[0]
        return {
            'TONGPHIEN': 0,
            'TONGTHOIGIAN': 0,
            'TONGDOANHTHU': 0.0,
            'TBTHOIGIAN': 0.0,
            'TBDOANHTHU': 0.0
        }
