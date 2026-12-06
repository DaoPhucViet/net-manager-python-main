"""
Computer Repository - Repository cho bảng MAYTRAM
"""
from typing import List, Optional, Dict, Any
from .base_repository import BaseRepository


class ComputerRepository(BaseRepository):
    """Repository cho bảng MAYTRAM (Máy trạm)"""
    
    table_name = "MAYTRAM"
    primary_key = "MAMAY"
    
    # Status constants
    STATUS_EMPTY = "TRỐNG"
    STATUS_IN_USE = "ĐANG SỬ DỤNG"
    STATUS_MAINTENANCE = "BẢO TRÌ"
    STATUS_LOCKED = "KHÓA"
    STATUS_OFFLINE = "MẤT KẾT NỐI"
    
    # Type constants
    TYPE_NORMAL = "THƯỜNG"
    TYPE_VIP = "VIP"

    _offline_constraint_checked = False
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Lấy tất cả máy trạm"""
        query = """
            SELECT MAMAY, TENMAY, LOAIMAY, TRANGTHAI, VITRI, GHICHU, IPMAY, NGAYTAO
            FROM MAYTRAM 
            ORDER BY TENMAY
        """
        return self._execute_query(query)
    
    def get_all_with_session(self) -> List[Dict[str, Any]]:
        """Lấy tất cả máy kèm thông tin phiên đang chơi"""
        query = """
            SELECT 
                m.MAMAY, m.TENMAY, m.LOAIMAY, m.TRANGTHAI, m.VITRI, m.GHICHU, m.IPMAY, m.NGAYTAO,
                p.MAPHIEN, p.MAKHACHHANG, p.THOIGIANBATDAU,
                k.HOTEN AS TENKHACHHANG,
                CASE 
                    WHEN p.THOIGIANBATDAU IS NOT NULL 
                    THEN DATEDIFF(MINUTE, p.THOIGIANBATDAU, GETDATE()) 
                    ELSE 0 
                END AS THOILUONG_PHUT
            FROM MAYTRAM m
            LEFT JOIN PHIENCHOI p ON m.MAMAY = p.MAMAY AND p.TRANGTHAI = N'ĐANG CHƠI'
            LEFT JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
            ORDER BY m.TENMAY
        """
        return self._execute_query(query)
    
    def get_available(self) -> List[Dict[str, Any]]:
        """Lấy các máy đang trống (không có phiên ĐANG CHƠI)"""
        query = """
            SELECT m.MAMAY, m.TENMAY, m.LOAIMAY, m.TRANGTHAI, m.VITRI, m.GHICHU, m.IPMAY, m.NGAYTAO
            FROM MAYTRAM m
            WHERE NOT EXISTS (
                SELECT 1 FROM PHIENCHOI p
                WHERE p.MAMAY = m.MAMAY AND p.TRANGTHAI = N'ĐANG CHƠI'
            )
            ORDER BY m.TENMAY
        """
        return self._execute_query(query)
    
    def get_by_id(self, computer_id: int) -> Optional[Dict[str, Any]]:
        """Lấy máy trạm theo ID"""
        query = """
            SELECT MAMAY, TENMAY, LOAIMAY, TRANGTHAI, VITRI, GHICHU, IPMAY, NGAYTAO
            FROM MAYTRAM 
            WHERE MAMAY = ?
        """
        results = self._execute_query(query, (computer_id,))
        return results[0] if results else None
    
    def get_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """Lấy máy trạm theo tên"""
        query = """
            SELECT MAMAY, TENMAY, LOAIMAY, TRANGTHAI, VITRI, GHICHU, IPMAY, NGAYTAO
            FROM MAYTRAM 
            WHERE TENMAY = ?
        """
        results = self._execute_query(query, (name,))
        return results[0] if results else None
    
    def get_by_status(self, status: str) -> List[Dict[str, Any]]:
        """Lấy máy trạm theo trạng thái — TRỐNG/ĐANG SỬ DỤNG dựa trên PHIENCHOI, không chỉ MAYTRAM.TRANGTHAI"""
        if status == 'TRỐNG':
            query = """
                SELECT m.MAMAY, m.TENMAY, m.LOAIMAY, m.TRANGTHAI, m.VITRI, m.GHICHU, m.IPMAY, m.NGAYTAO
                FROM MAYTRAM m
                WHERE NOT EXISTS (
                    SELECT 1 FROM PHIENCHOI p
                    WHERE p.MAMAY = m.MAMAY AND p.TRANGTHAI = N'ĐANG CHƠI'
                )
                ORDER BY m.TENMAY
            """
            return self._execute_query(query)
        if status == 'ĐANG SỬ DỤNG':
            query = """
                SELECT m.MAMAY, m.TENMAY, m.LOAIMAY, m.TRANGTHAI, m.VITRI, m.GHICHU, m.IPMAY, m.NGAYTAO
                FROM MAYTRAM m
                WHERE EXISTS (
                    SELECT 1 FROM PHIENCHOI p
                    WHERE p.MAMAY = m.MAMAY AND p.TRANGTHAI = N'ĐANG CHƠI'
                )
                ORDER BY m.TENMAY
            """
            return self._execute_query(query)
        query = """
            SELECT MAMAY, TENMAY, LOAIMAY, TRANGTHAI, VITRI, GHICHU, IPMAY, NGAYTAO
            FROM MAYTRAM
            WHERE TRANGTHAI = ?
            ORDER BY TENMAY
        """
        return self._execute_query(query, (status,))
    
    def get_by_type(self, computer_type: str) -> List[Dict[str, Any]]:
        """Lấy máy trạm theo loại"""
        query = """
            SELECT MAMAY, TENMAY, LOAIMAY, TRANGTHAI, VITRI, GHICHU, IPMAY, NGAYTAO
            FROM MAYTRAM 
            WHERE LOAIMAY = ?
            ORDER BY TENMAY
        """
        return self._execute_query(query, (computer_type,))
    
    def get_available_by_type(self, computer_type: str) -> List[Dict[str, Any]]:
        """Lấy máy trạm trống theo loại"""
        query = """
            SELECT MAMAY, TENMAY, LOAIMAY, TRANGTHAI, VITRI, GHICHU, IPMAY, NGAYTAO
            FROM MAYTRAM 
            WHERE LOAIMAY = ? AND TRANGTHAI = N'TRỐNG'
            ORDER BY TENMAY
        """
        return self._execute_query(query, (computer_type,))
    
    def get_with_current_session(self) -> List[Dict[str, Any]]:
        """Lấy các máy kèm thông tin phiên đang chơi"""
        query = """
            SELECT 
                m.MAMAY, m.TENMAY, m.LOAIMAY, m.TRANGTHAI, m.VITRI, m.GHICHU, m.IPMAY, m.NGAYTAO,
                p.MAPHIEN, p.MAKHACHHANG, p.THOIGIANBATDAU,
                k.HOTEN AS TENKHACHHANG
            FROM MAYTRAM m
            LEFT JOIN PHIENCHOI p ON m.MAMAY = p.MAMAY AND p.TRANGTHAI = N'ĐANG CHƠI'
            LEFT JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
            ORDER BY m.TENMAY
        """
        return self._execute_query(query)
    
    def create(
        self,
        mamay: str = None,
        tenmay: str = None,
        loaimay: str = "THƯỜNG",
        vitri: str = None,
        ghichu: str = None
    ) -> Optional[str]:
        """Tạo máy trạm mới. Dùng mamay do nguoi dung nhap, neu khong thi tu dong tao."""
        conn = self._get_connection()
        if not conn:
            return None
        
        try:
            # Kiem tra trung TENMAY
            check = self._execute_query(
                "SELECT MAMAY FROM MAYTRAM WHERE TENMAY = ?",
                (tenmay,)
            )
            if check:
                print(f"[WARN] TENMAY '{tenmay}' da ton tai")
                return None
            
            # Kiem tra trung MAMAY neu nguoi dung nhap
            if mamay:
                check_id = self._execute_query(
                    "SELECT MAMAY FROM MAYTRAM WHERE MAMAY = ?",
                    (mamay,)
                )
                if check_id:
                    print(f"[WARN] MAMAY '{mamay}' da ton tai")
                    return None
            
            if mamay:
                # Nguoi dung nhap MAMAY - can bat IDENTITY_INSERT
                # Lay TRANGTHAI tu mot may co san
                status_row = self._execute_query(
                    "SELECT TOP 1 TRANGTHAI FROM MAYTRAM WHERE TRANGTHAI = ?",
                    ("TRỐNG",)
                )
                trangthai = status_row[0]['TRANGTHAI'] if status_row else "TRỐNG"
                
                self._execute_non_query("SET IDENTITY_INSERT MAYTRAM ON")
                
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO MAYTRAM (MAMAY, TENMAY, LOAIMAY, VITRI, GHICHU, TRANGTHAI) VALUES (?, ?, ?, ?, ?, ?)",
                    (mamay, tenmay, loaimay, vitri, ghichu, trangthai)
                )
                conn.commit()
                cursor.close()
                
                self._execute_non_query("SET IDENTITY_INSERT MAYTRAM OFF")
                return mamay
            else:
                # Tu dong tao - dung trigger/default
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO MAYTRAM (TENMAY, LOAIMAY, VITRI, GHICHU) VALUES (?, ?, ?, ?)",
                    (tenmay, loaimay, vitri, ghichu)
                )
                conn.commit()
                
                cursor.execute("SELECT SCOPE_IDENTITY()")
                row = cursor.fetchone()
                cursor.close()
                
                if row and row[0] is not None:
                    return str(row[0])
                return None
        
        except Exception as e:
            print(f"❌ Insert error: {e}")
            if conn:
                conn.rollback()
            return None
    
    def update(self, computer_id: int, **kwargs) -> bool:
        """
        Cập nhật thông tin máy trạm
        Các field có thể cập nhật: TENMAY, LOAIMAY, VITRI, GHICHU, IPMAY
        """
        allowed_fields = ['TENMAY', 'LOAIMAY', 'VITRI', 'GHICHU', 'IPMAY']
        
        updates = {k.upper(): v for k, v in kwargs.items() if k.upper() in allowed_fields}
        
        if not updates:
            return False
        
        set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
        query = f"UPDATE MAYTRAM SET {set_clause} WHERE MAMAY = ?"
        
        params = tuple(updates.values()) + (computer_id,)
        return self._execute_non_query(query, params)

    def update_ip(self, computer_id: int, ip: str) -> bool:
        """Cập nhật IP máy trạm"""
        query = "UPDATE MAYTRAM SET IPMAY = ? WHERE MAMAY = ?"
        return self._execute_non_query(query, (ip, computer_id))
    
    def update_status(self, computer_id: int, status: str) -> bool:
        """Cập nhật trạng thái máy trạm"""
        valid_statuses = [
            self.STATUS_EMPTY, self.STATUS_IN_USE, self.STATUS_MAINTENANCE,
            self.STATUS_LOCKED, self.STATUS_OFFLINE
        ]
        
        if status not in valid_statuses:
            print(f"❌ Invalid status: {status}")
            return False
        
        if status == self.STATUS_OFFLINE:
            self._ensure_offline_status_allowed()

        query = "UPDATE MAYTRAM SET TRANGTHAI = ? WHERE MAMAY = ?"
        return self._execute_non_query(query, (status, computer_id))

    def _ensure_offline_status_allowed(self) -> bool:
        """Đảm bảo CHECK constraint của MAYTRAM cho phép trạng thái mất kết nối.

        Database cũ trong docs/QLQG.sql chỉ cho TRỐNG/ĐANG SỬ DỤNG/BẢO TRÌ/KHÓA.
        Nếu không cập nhật constraint, câu UPDATE sang MẤT KẾT NỐI sẽ bị SQL Server từ chối.
        """
        if ComputerRepository._offline_constraint_checked:
            return True

        conn = self._get_connection()
        if not conn:
            return False

        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT definition
                FROM sys.check_constraints
                WHERE name = 'CK_MAYTRAM_TRANGTHAI'
                  AND parent_object_id = OBJECT_ID('dbo.MAYTRAM')
            """)
            row = cursor.fetchone()
            definition = str(row[0]) if row and row[0] is not None else ""

            if "MẤT KẾT NỐI" not in definition:
                if row:
                    cursor.execute("ALTER TABLE dbo.MAYTRAM DROP CONSTRAINT CK_MAYTRAM_TRANGTHAI")
                cursor.execute("""
                    ALTER TABLE dbo.MAYTRAM ADD CONSTRAINT CK_MAYTRAM_TRANGTHAI
                    CHECK (TRANGTHAI IN (N'TRỐNG', N'ĐANG SỬ DỤNG', N'BẢO TRÌ', N'KHÓA', N'MẤT KẾT NỐI'))
                """)
                conn.commit()
            cursor.close()
            ComputerRepository._offline_constraint_checked = True
            return True

        except Exception as e:
            print(f"❌ Không cập nhật được CHECK constraint MAYTRAM: {e}")
            try:
                conn.rollback()
            except Exception:
                pass
            return False
    
    def mark_in_use(self, computer_id: int) -> bool:
        """Đánh dấu máy đang được sử dụng"""
        return self.update_status(computer_id, self.STATUS_IN_USE)
    
    def mark_available(self, computer_id: int) -> bool:
        """Đánh dấu máy trống"""
        return self.update_status(computer_id, self.STATUS_EMPTY)
    
    def lock(self, computer_id: int) -> bool:
        """Khóa máy"""
        return self.update_status(computer_id, self.STATUS_LOCKED)
    
    def unlock(self, computer_id: int) -> bool:
        """Mở khóa máy"""
        return self.update_status(computer_id, self.STATUS_EMPTY)
    
    def set_maintenance(self, computer_id: int) -> bool:
        """Đặt máy vào trạng thái bảo trì"""
        return self.update_status(computer_id, self.STATUS_MAINTENANCE)
    
    def get_status_summary(self) -> Dict[str, int]:
        """Lấy tổng hợp số lượng máy theo trạng thái"""
        query = """
            SELECT TRANGTHAI, COUNT(*) AS SOLUONG
            FROM MAYTRAM
            GROUP BY TRANGTHAI
        """
        results = self._execute_query(query)
        
        summary = {
            'TỔNG': 0,
            self.STATUS_EMPTY: 0,
            self.STATUS_IN_USE: 0,
            self.STATUS_MAINTENANCE: 0,
            self.STATUS_LOCKED: 0,
            self.STATUS_OFFLINE: 0
        }
        
        for row in results:
            status = row['TRANGTHAI']
            count = row['SOLUONG']
            summary[status] = count
            summary['TỔNG'] += count
        
        return summary
    
    def get_type_summary(self) -> Dict[str, int]:
        """Lấy tổng hợp số lượng máy theo loại"""
        query = """
            SELECT LOAIMAY, COUNT(*) AS SOLUONG
            FROM MAYTRAM
            GROUP BY LOAIMAY
        """
        results = self._execute_query(query)
        
        summary = {'TỔNG': 0}
        for row in results:
            summary[row['LOAIMAY']] = row['SOLUONG']
            summary['TỔNG'] += row['SOLUONG']
        
        return summary
    
    def get_top_computers(self, limit: int = 10, start_date: str = None, end_date: str = None) -> List[Dict[str, Any]]:
        """Lấy top máy được sử dụng nhiều nhất"""
        if start_date and end_date:
            query = """
                SELECT TOP (?) 
                    m.MAMAY, m.TENMAY, m.LOAIMAY, m.VITRI,
                    COUNT(p.MAPHIEN) AS SOLANSUYDUNG,
                    SUM(p.TONGTHOIGIANPHUT) AS TONGTHOIGIANPHUT,
                    SUM(p.THANHTIEN) AS TONGDOANHTHU
                FROM MAYTRAM m
                INNER JOIN PHIENCHOI p ON m.MAMAY = p.MAMAY
                WHERE p.THOIGIANBATDAU BETWEEN ? AND ?
                      AND p.TRANGTHAI = N'ĐÃ KẾT THÚC'
                GROUP BY m.MAMAY, m.TENMAY, m.LOAIMAY, m.VITRI
                ORDER BY TONGDOANHTHU DESC
            """
            return self._execute_query(query, (limit, start_date, end_date))
        else:
            query = """
                SELECT TOP (?) 
                    m.MAMAY, m.TENMAY, m.LOAIMAY, m.VITRI,
                    COUNT(p.MAPHIEN) AS SOLANSUYDUNG,
                    ISNULL(SUM(p.TONGTHOIGIANPHUT), 0) AS TONGTHOIGIANPHUT,
                    ISNULL(SUM(p.THANHTIEN), 0) AS TONGDOANHTHU
                FROM MAYTRAM m
                LEFT JOIN PHIENCHOI p ON m.MAMAY = p.MAMAY AND p.TRANGTHAI = N'ĐÃ KẾT THÚC'
                GROUP BY m.MAMAY, m.TENMAY, m.LOAIMAY, m.VITRI
                ORDER BY TONGDOANHTHU DESC
            """
            return self._execute_query(query, (limit,))
