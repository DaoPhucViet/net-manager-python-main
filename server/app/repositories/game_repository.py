"""
Game Repository - Repository cho bảng GAME và MAY_GAME
"""
from typing import List, Optional, Dict, Any
from .base_repository import BaseRepository


class GameRepository(BaseRepository):
    """Repository cho bảng GAME"""
    
    table_name = "GAME"
    primary_key = "MAGAME"
    
    # Status constants
    STATUS_ACTIVE = "HOẠT ĐỘNG"
    STATUS_INACTIVE = "NGỪNG SỬ DỤNG"
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Lấy tất cả game"""
        query = """
            SELECT MAGAME, TENGAME, THELOAI, NHAPHATHANH, TRANGTHAI
            FROM GAME
            ORDER BY TENGAME
        """
        return self._execute_query(query)
    
    def get_active(self) -> List[Dict[str, Any]]:
        """Lấy các game đang hoạt động"""
        query = """
            SELECT MAGAME, TENGAME, THELOAI, NHAPHATHANH, TRANGTHAI
            FROM GAME
            WHERE TRANGTHAI = 'HOẠT ĐỘNG'
            ORDER BY TENGAME
        """
        return self._execute_query(query)
    
    def get_by_id(self, game_id: int) -> Optional[Dict[str, Any]]:
        """Lấy game theo ID"""
        query = """
            SELECT MAGAME, TENGAME, THELOAI, NHAPHATHANH, TRANGTHAI
            FROM GAME
            WHERE MAGAME = ?
        """
        results = self._execute_query(query, (game_id,))
        return results[0] if results else None
    
    def get_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """Lấy game theo tên"""
        query = """
            SELECT MAGAME, TENGAME, THELOAI, NHAPHATHANH, TRANGTHAI
            FROM GAME
            WHERE TENGAME = ?
        """
        results = self._execute_query(query, (name,))
        return results[0] if results else None
    
    def get_by_genre(self, genre: str) -> List[Dict[str, Any]]:
        """Lấy game theo thể loại"""
        query = """
            SELECT MAGAME, TENGAME, THELOAI, NHAPHATHANH, TRANGTHAI
            FROM GAME
            WHERE THELOAI = ?
            ORDER BY TENGAME
        """
        return self._execute_query(query, (genre,))
    
    def get_genres(self) -> List[str]:
        """Lấy danh sách thể loại game"""
        query = """
            SELECT DISTINCT THELOAI
            FROM GAME
            WHERE THELOAI IS NOT NULL
            ORDER BY THELOAI
        """
        results = self._execute_query(query)
        return [r['THELOAI'] for r in results]
    
    def create(
        self,
        name: str,
        genre: str = None,
        publisher: str = None
    ) -> Optional[int]:
        """Tạo game mới"""
        query = """
            INSERT INTO GAME (TENGAME, THELOAI, NHAPHATHANH)
            VALUES (?, ?, ?);
            SELECT SCOPE_IDENTITY();
        """
        params = (name, genre, publisher)
        return self._execute_insert_with_id(query, params)
    
    def update(self, game_id: int, **kwargs) -> bool:
        """Cập nhật game"""
        allowed_fields = ['TENGAME', 'THELOAI', 'NHAPHATHANH', 'TRANGTHAI']
        
        updates = {k.upper(): v for k, v in kwargs.items() if k.upper() in allowed_fields}
        
        if not updates:
            return False
        
        set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
        query = f"UPDATE GAME SET {set_clause} WHERE MAGAME = ?"
        
        params = tuple(updates.values()) + (game_id,)
        return self._execute_non_query(query, params)
    
    def deactivate(self, game_id: int) -> bool:
        """Ngừng sử dụng game"""
        return self.update(game_id, trangthai="NGỪNG SỬ DỤNG")
    
    def activate(self, game_id: int) -> bool:
        """Kích hoạt game"""
        return self.update(game_id, trangthai="HOẠT ĐỘNG")
    
    def search(self, keyword: str) -> List[Dict[str, Any]]:
        """Tìm kiếm game"""
        query = """
            SELECT MAGAME, TENGAME, THELOAI, NHAPHATHANH, TRANGTHAI
            FROM GAME
            WHERE TENGAME LIKE ? OR THELOAI LIKE ?
            ORDER BY TENGAME
        """
        pattern = f"%{keyword}%"
        return self._execute_query(query, (pattern, pattern))


class ComputerGameRepository(BaseRepository):
    """Repository cho bảng MAY_GAME (Game cài trên máy)"""
    
    table_name = "MAY_GAME"
    
    # Status constants
    STATUS_INSTALLED = "ĐÃ CÀI"
    STATUS_ERROR = "LỖI"
    STATUS_UPDATING = "ĐANG CẬP NHẬT"
    STATUS_REMOVED = "ĐÃ GỠ"
    
    def get_by_computer(self, computer_id: int) -> List[Dict[str, Any]]:
        """Lấy game cài trên một máy"""
        query = """
            SELECT mg.MAMAY, mg.MAGAME, mg.TRANGTHAICAIDAT, mg.NGAYCAIDAT, mg.GHICHU,
                   g.TENGAME, g.THELOAI, g.NHAPHATHANH
            FROM MAY_GAME mg
            INNER JOIN GAME g ON mg.MAGAME = g.MAGAME
            WHERE mg.MAMAY = ? AND mg.TRANGTHAICAIDAT != 'ĐÃ GỠ'
            ORDER BY g.TENGAME
        """
        return self._execute_query(query, (computer_id,))
    
    def get_by_game(self, game_id: int) -> List[Dict[str, Any]]:
        """Lấy máy cài một game"""
        query = """
            SELECT mg.MAMAY, mg.MAGAME, mg.TRANGTHAICAIDAT, mg.NGAYCAIDAT, mg.GHICHU,
                   m.TENMAY, m.LOAIMAY, m.TRANGTHAI AS TRANGTHAIMAY
            FROM MAY_GAME mg
            INNER JOIN MAYTRAM m ON mg.MAMAY = m.MAMAY
            WHERE mg.MAGAME = ? AND mg.TRANGTHAICAIDAT != 'ĐÃ GỠ'
            ORDER BY m.TENMAY
        """
        return self._execute_query(query, (game_id,))
    
    def get_installed(self) -> List[Dict[str, Any]]:
        """Lấy tất cả game đã cài"""
        query = """
            SELECT mg.MAMAY, mg.MAGAME, mg.TRANGTHAICAIDAT, mg.NGAYCAIDAT,
                   m.TENMAY AS TENMAY, g.TENGAME AS TENGAME
            FROM MAY_GAME mg
            INNER JOIN MAYTRAM m ON mg.MAMAY = m.MAMAY
            INNER JOIN GAME g ON mg.MAGAME = g.MAGAME
            WHERE mg.TRANGTHAICAIDAT = 'ĐÃ CÀI'
            ORDER BY m.TENMAY, g.TENGAME
        """
        return self._execute_query(query)
    
    def is_installed(self, computer_id: int, game_id: int) -> bool:
        """Kiểm tra game đã cài trên máy chưa"""
        query = """
            SELECT 1 FROM MAY_GAME
            WHERE MAMAY = ? AND MAGAME = ? AND TRANGTHAICAIDAT = 'ĐÃ CÀI'
        """
        result = self._execute_scalar(query, (computer_id, game_id))
        return result is not None
    
    def install(
        self,
        computer_id: int,
        game_id: int,
        note: str = None
    ) -> bool:
        """Cài game lên máy"""
        # Check if already exists
        query = """
            SELECT 1 FROM MAY_GAME
            WHERE MAMAY = ? AND MAGAME = ?
        """
        exists = self._execute_scalar(query, (computer_id, game_id))
        
        if exists:
            # Update existing
            update_query = """
                UPDATE MAY_GAME
                SET TRANGTHAICAIDAT = 'ĐÃ CÀI',
                    NGAYCAIDAT = GETDATE(),
                    GHICHU = ?
                WHERE MAMAY = ? AND MAGAME = ?
            """
            return self._execute_non_query(update_query, (note, computer_id, game_id))
        else:
            # Insert new
            insert_query = """
                INSERT INTO MAY_GAME (MAMAY, MAGAME, GHICHU)
                VALUES (?, ?, ?)
            """
            return self._execute_non_query(insert_query, (computer_id, game_id, note))
    
    def uninstall(self, computer_id: int, game_id: int) -> bool:
        """Gỡ game khỏi máy"""
        query = """
            UPDATE MAY_GAME
            SET TRANGTHAICAIDAT = 'ĐÃ GỠ'
            WHERE MAMAY = ? AND MAGAME = ?
        """
        return self._execute_non_query(query, (computer_id, game_id))
    
    def update_status(
        self,
        computer_id: int,
        game_id: int,
        status: str,
        note: str = None
    ) -> bool:
        """Cập nhật trạng thái cài đặt"""
        valid_statuses = [
            self.STATUS_INSTALLED, self.STATUS_ERROR,
            self.STATUS_UPDATING, self.STATUS_REMOVED
        ]
        
        if status not in valid_statuses:
            return False
        
        query = """
            UPDATE MAY_GAME
            SET TRANGTHAICAIDAT = ?, GHICHU = ?
            WHERE MAMAY = ? AND MAGAME = ?
        """
        return self._execute_non_query(query, (status, note, computer_id, game_id))
    
    def mark_error(self, computer_id: int, game_id: int, note: str = None) -> bool:
        """Đánh dấu lỗi"""
        return self.update_status(computer_id, game_id, self.STATUS_ERROR, note)
    
    def mark_fixed(self, computer_id: int, game_id: int) -> bool:
        """Đánh dấu đã sửa"""
        return self.update_status(computer_id, game_id, self.STATUS_INSTALLED)
    
    def get_game_count_by_computer(self, computer_id: int) -> int:
        """Đếm số game đã cài trên máy"""
        query = """
            SELECT COUNT(*) FROM MAY_GAME
            WHERE MAMAY = ? AND TRANGTHAICAIDAT = 'ĐÃ CÀI'
        """
        result = self._execute_scalar(query, (computer_id,))
        return result or 0
    
    def get_computer_count_by_game(self, game_id: int) -> int:
        """Đếm số máy đã cài game"""
        query = """
            SELECT COUNT(*) FROM MAY_GAME
            WHERE MAGAME = ? AND TRANGTHAICAIDAT = 'ĐÃ CÀI'
        """
        result = self._execute_scalar(query, (game_id,))
        return result or 0
