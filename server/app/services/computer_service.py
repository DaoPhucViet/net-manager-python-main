"""
Computer Service - Quản lý máy trạm
"""
from typing import Dict, Any, List
from .base_service import BaseService
from ..repositories import ComputerRepository, GameRepository


class ComputerService(BaseService):
    """Quản lý máy trạm"""
    
    def __init__(self):
        super().__init__()
        self._computer_repo = None
        self._game_repo = None
    
    @property
    def computer_repo(self) -> ComputerRepository:
        if self._computer_repo is None:
            self._computer_repo = ComputerRepository()
        return self._computer_repo
    
    @property
    def game_repo(self) -> GameRepository:
        if self._game_repo is None:
            self._game_repo = GameRepository()
        return self._game_repo
    
    def get_all_computers(self) -> Dict[str, Any]:
        """
        Lấy danh sách tất cả máy
        
        Returns:
            Dict chứa danh sách máy
        """
        try:
            computers = self.computer_repo.get_all()
            print(f"[DEBUG] computer_service.get_all_computers: {len(computers)} computers")
            return self._success_response(data=computers)
        except Exception as e:
            print(f"[ERROR] computer_service.get_all_computers: {e}")
            return self._error_response(f"Lỗi lấy danh sách máy: {str(e)}", "GET_ALL_ERROR")
    
    def get_all(self) -> Dict[str, Any]:
        """Alias cho get_all_computers - dùng trong message handler"""
        return self.get_all_computers()
    
    def get_available_computers(self) -> Dict[str, Any]:
        """
        Lấy danh sách máy trống

        Returns:
            Dict chứa danh sách máy trống
        """
        try:
            computers = self.computer_repo.get_available()
            return self._success_response(data=computers)
        except Exception as e:
            return self._error_response(f"Lỗi lấy máy trống: {str(e)}", "GET_AVAILABLE_ERROR")

    def get_by_status(self, status: str) -> Dict[str, Any]:
        """
        Lấy danh sách máy theo trạng thái

        Args:
            status: Trạng thái cần lọc (TRỐNG, ĐANG SỬ DỤNG, BẢO TRÌ, KHÓA)

        Returns:
            Dict chứa danh sách máy
        """
        try:
            computers = self.computer_repo.get_by_status(status)
            return self._success_response(data=computers)
        except Exception as e:
            return self._error_response(f"Lỗi lấy máy theo trạng thái: {str(e)}", "GET_BY_STATUS_ERROR")
    
    def get_computer_by_id(self, computer_id: int) -> Dict[str, Any]:
        """
        Lấy thông tin một máy
        
        Args:
            computer_id: Mã máy trạm
            
        Returns:
            Dict chứa thông tin máy
        """
        try:
            if not computer_id:
                return self._validation_error("Mã máy không hợp lệ", "computer_id")
            
            computer = self.computer_repo.get_by_id(computer_id)
            if not computer:
                return self._error_response("Máy không tồn tại", "COMPUTER_NOT_FOUND")
            
            return self._success_response(data=computer)
        except Exception as e:
            return self._error_response(f"Lỗi lấy thông tin máy: {str(e)}", "GET_BY_ID_ERROR")
    
    def lock_computer(self, computer_id: int) -> Dict[str, Any]:
        """
        Khóa máy
        
        Args:
            computer_id: Mã máy trạm
            
        Returns:
            Dict chứa status
        """
        try:
            if not computer_id:
                return self._validation_error("Mã máy không hợp lệ", "computer_id")
            
            computer = self.computer_repo.get_by_id(computer_id)
            if not computer:
                return self._error_response("Máy không tồn tại", "COMPUTER_NOT_FOUND")
            
            if computer.get('TRANGTHAI') == 'KHÓA':
                return self._error_response("Máy đã bị khóa", "ALREADY_LOCKED")
            
            if computer.get('TRANGTHAI') == 'ĐANG SỬ DỤNG':
                return self._error_response("Máy đang được sử dụng, không thể khóa", "COMPUTER_IN_USE")
            
            success = self.computer_repo.lock(computer_id)
            if success:
                return self._success_response(message="Khóa máy thành công")
            return self._error_response("Khóa máy thất bại", "LOCK_FAILED")
            
        except Exception as e:
            return self._error_response(f"Lỗi khóa máy: {str(e)}", "LOCK_ERROR")
    
    def unlock_computer(self, computer_id: int) -> Dict[str, Any]:
        """
        Mở khóa máy
        
        Args:
            computer_id: Mã máy trạm
            
        Returns:
            Dict chứa status
        """
        try:
            if not computer_id:
                return self._validation_error("Mã máy không hợp lệ", "computer_id")
            
            computer = self.computer_repo.get_by_id(computer_id)
            if not computer:
                return self._error_response("Máy không tồn tại", "COMPUTER_NOT_FOUND")
            
            if computer.get('TRANGTHAI') != 'KHÓA':
                return self._error_response("Máy không bị khóa", "NOT_LOCKED")
            
            success = self.computer_repo.unlock(computer_id)
            if success:
                return self._success_response(message="Mở khóa máy thành công")
            return self._error_response("Mở khóa máy thất bại", "UNLOCK_FAILED")
            
        except Exception as e:
            return self._error_response(f"Lỗi mở khóa máy: {str(e)}", "UNLOCK_ERROR")
    
    def set_maintenance(self, computer_id: int) -> Dict[str, Any]:
        """
        Đặt máy vào chế độ bảo trì
        
        Args:
            computer_id: Mã máy trạm
            
        Returns:
            Dict chứa status
        """
        try:
            if not computer_id:
                return self._validation_error("Mã máy không hợp lệ", "computer_id")
            
            computer = self.computer_repo.get_by_id(computer_id)
            if not computer:
                return self._error_response("Máy không tồn tại", "COMPUTER_NOT_FOUND")
            
            if computer.get('TRANGTHAI') == 'ĐANG SỬ DỤNG':
                return self._error_response("Máy đang được sử dụng, không thể bảo trì", "COMPUTER_IN_USE")
            
            success = self.computer_repo.set_maintenance(computer_id)
            if success:
                return self._success_response(message="Đặt máy vào bảo trì thành công")
            return self._error_response("Đặt bảo trì thất bại", "MAINTENANCE_FAILED")
            
        except Exception as e:
            return self._error_response(f"Lỗi bảo trì máy: {str(e)}", "MAINTENANCE_ERROR")
    
    def set_available(self, computer_id: int) -> Dict[str, Any]:
        """
        Đặt máy về trạng thái trống
        
        Args:
            computer_id: Mã máy trạm
            
        Returns:
            Dict chứa status
        """
        try:
            if not computer_id:
                return self._validation_error("Mã máy không hợp lệ", "computer_id")
            
            success = self.computer_repo.update_status(computer_id, 'TRỐNG')
            if success:
                return self._success_response(message="Đặt máy về trạng thái trống thành công")
            return self._error_response("Cập nhật trạng thái thất bại", "UPDATE_FAILED")
            
        except Exception as e:
            return self._error_response(f"Lỗi cập nhật máy: {str(e)}", "UPDATE_ERROR")
    
    def get_computers_by_status(self, status: str) -> Dict[str, Any]:
        """
        Lấy danh sách máy theo trạng thái

        Args:
            status: Trạng thái cần lọc

        Returns:
            Dict chứa danh sách máy
        """
        try:
            computers = self.computer_repo.get_by_status(status)
            return self._success_response(data=computers)
        except Exception as e:
            return self._error_response(f"Lỗi lọc máy: {str(e)}", "FILTER_ERROR")

    def update_status(self, computer_id: int, status: str) -> Dict[str, Any]:
        """
        Cập nhật trạng thái máy

        Args:
            computer_id: Mã máy trạm
            status: Trạng thái mới (TRỐNG, ĐANG SỬ DỤNG, BẢO TRÌ, KHÓA)

        Returns:
            Dict chứa status
        """
        try:
            if not computer_id:
                return self._validation_error("Mã máy không hợp lệ", "computer_id")

            success = self.computer_repo.update_status(computer_id, status)
            if success:
                return self._success_response(message=f"Cập nhật trạng thái thành: {status}")
            return self._error_response("Cập nhật trạng thái thất bại", "UPDATE_FAILED")

        except Exception as e:
            return self._error_response(f"Lỗi cập nhật trạng thái: {str(e)}", "UPDATE_ERROR")

    def get_computer_stats(self) -> Dict[str, Any]:
        """
        Lấy thống kê tổng quan về máy
        
        Returns:
            Dict chứa thống kê
        """
        try:
            all_computers = self.computer_repo.get_all()
            
            stats = {
                'total': len(all_computers),
                'available': 0,
                'in_use': 0,
                'locked': 0,
                'maintenance': 0
            }
            
            for computer in all_computers:
                status = computer.get('TRANGTHAI', '')
                if status == 'TRỐNG':
                    stats['available'] += 1
                elif status == 'ĐANG SỬ DỤNG':
                    stats['in_use'] += 1
                elif status == 'KHÓA':
                    stats['locked'] += 1
                elif status == 'BẢO TRÌ':
                    stats['maintenance'] += 1
            
            return self._success_response(data=stats)
        except Exception as e:
            return self._error_response(f"Lỗi thống kê máy: {str(e)}", "STATS_ERROR")
    
    def get_computer_games(self, computer_id: int) -> Dict[str, Any]:
        """
        Lấy danh sách game cài trên máy
        
        Args:
            computer_id: Mã máy trạm
            
        Returns:
            Dict chứa danh sách game
        """
        try:
            if not computer_id:
                return self._validation_error("Mã máy không hợp lệ", "computer_id")
            
            games = self.game_repo.get_by_computer(computer_id)
            return self._success_response(data=games)
        except Exception as e:
            return self._error_response(f"Lỗi lấy game: {str(e)}", "GAMES_ERROR")
    
    def install_game(self, computer_id: int, game_id: int, note: str = None) -> Dict[str, Any]:
        """
        Cài game lên máy
        
        Args:
            computer_id: Mã máy trạm
            game_id: Mã game
            note: Ghi chú
            
        Returns:
            Dict chứa status
        """
        try:
            if not computer_id or not game_id:
                return self._validation_error("Mã máy và mã game không hợp lệ")
            
            success = self.game_repo.install_game(computer_id, game_id, note)
            if success:
                return self._success_response(message="Cài game thành công")
            return self._error_response("Cài game thất bại", "INSTALL_FAILED")
            
        except Exception as e:
            return self._error_response(f"Lỗi cài game: {str(e)}", "INSTALL_ERROR")
    
    def uninstall_game(self, computer_id: int, game_id: int) -> Dict[str, Any]:
        """
        Gỡ game khỏi máy
        
        Args:
            computer_id: Mã máy trạm
            game_id: Mã game
            
        Returns:
            Dict chứa status
        """
        try:
            if not computer_id or not game_id:
                return self._validation_error("Mã máy và mã game không hợp lệ")
            
            success = self.game_repo.uninstall_game(computer_id, game_id)
            if success:
                return self._success_response(message="Gỡ game thành công")
            return self._error_response("Gỡ game thất bại", "UNINSTALL_FAILED")
            
        except Exception as e:
            return self._error_response(f"Lỗi gỡ game: {str(e)}", "UNINSTALL_ERROR")
