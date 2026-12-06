"""
Promotion Service - Quản lý khuyến mãi
"""
from typing import Dict, Any, List
from datetime import datetime
from .base_service import BaseService
from ..repositories import PromotionRepository


class PromotionService(BaseService):
    """Quản lý khuyến mãi"""
    
    def __init__(self):
        super().__init__()
        self._promotion_repo = None
    
    @property
    def promotion_repo(self) -> PromotionRepository:
        if self._promotion_repo is None:
            self._promotion_repo = PromotionRepository()
        return self._promotion_repo
    
    def get_all_promotions(self) -> Dict[str, Any]:
        """
        Lấy tất cả khuyến mãi
        
        Returns:
            Dict chứa danh sách khuyến mãi
        """
        try:
            promotions = self.promotion_repo.get_all()
            return self._success_response(data=promotions)
        except Exception as e:
            return self._error_response(f"Lỗi lấy danh sách: {str(e)}", "GET_ALL_ERROR")
    
    def get_active_promotions(self) -> Dict[str, Any]:
        """
        Lấy các khuyến mãi đang áp dụng
        
        Returns:
            Dict chứa danh sách khuyến mãi
        """
        try:
            promotions = self.promotion_repo.get_active()
            return self._success_response(data=promotions)
        except Exception as e:
            return self._error_response(f"Lỗi lấy khuyến mãi: {str(e)}", "GET_ACTIVE_ERROR")
    
    def get_promotion(self, promotion_id: int) -> Dict[str, Any]:
        """
        Lấy thông tin một khuyến mãi
        
        Args:
            promotion_id: Mã khuyến mãi
            
        Returns:
            Dict chứa thông tin khuyến mãi
        """
        try:
            if not promotion_id:
                return self._validation_error("Mã khuyến mãi không hợp lệ", "promotion_id")
            
            promotion = self.promotion_repo.get_by_id(promotion_id)
            if not promotion:
                return self._error_response("Khuyến mãi không tồn tại", "NOT_FOUND")
            
            return self._success_response(data=promotion)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy khuyến mãi: {str(e)}", "GET_ERROR")
    
    def calculate_discount(self, promotion_id: int, amount: float) -> Dict[str, Any]:
        """
        Tính số tiền được giảm
        
        Args:
            promotion_id: Mã khuyến mãi
            amount: Số tiền gốc
            
        Returns:
            Dict chứa thông tin giảm giá
        """
        try:
            if not promotion_id:
                return self._validation_error("Mã khuyến mãi không hợp lệ", "promotion_id")
            
            if amount <= 0:
                return self._validation_error("Số tiền phải lớn hơn 0", "amount")
            
            promotion = self.promotion_repo.get_by_id(promotion_id)
            if not promotion:
                return self._error_response("Khuyến mãi không tồn tại", "NOT_FOUND")
            
            if promotion.get('TRANGTHAI') != 'ÁP DUNG':
                return self._error_response("Khuyến mãi không còn áp dụng", "INACTIVE")
            
            discount = self.promotion_repo.calculate_discount(promotion_id, amount)
            final_amount = amount - discount
            
            return self._success_response(data={
                'promotion_id': promotion_id,
                'promotion_name': promotion.get('TENKHUYENMAI'),
                'original_amount': amount,
                'discount': discount,
                'final_amount': final_amount
            })
            
        except Exception as e:
            return self._error_response(f"Lỗi tính giảm giá: {str(e)}", "CALCULATE_ERROR")
    
    def get_best_promotion(self, amount: float) -> Dict[str, Any]:
        """
        Lấy khuyến mãi tốt nhất cho một số tiền
        
        Args:
            amount: Số tiền cần thanh toán
            
        Returns:
            Dict chứa khuyến mãi tốt nhất
        """
        try:
            if amount <= 0:
                return self._validation_error("Số tiền phải lớn hơn 0", "amount")
            
            promotions = self.promotion_repo.get_active()
            if not promotions:
                return self._success_response(
                    data=None,
                    message="Không có khuyến mãi nào"
                )
            
            best_promotion = None
            best_discount = 0
            
            for promo in promotions:
                discount = self.promotion_repo.calculate_discount(promo['MAKHUYENMAI'], amount)
                if discount > best_discount:
                    best_discount = discount
                    best_promotion = promo
            
            if not best_promotion:
                return self._success_response(
                    data=None,
                    message="Không có khuyến mãi phù hợp"
                )
            
            return self._success_response(data={
                'promotion': best_promotion,
                'discount': best_discount,
                'original_amount': amount,
                'final_amount': amount - best_discount
            })
            
        except Exception as e:
            return self._error_response(f"Lỗi tìm khuyến mãi: {str(e)}", "GET_BEST_ERROR")
    
    def create_promotion(
        self,
        name: str,
        promo_type: str,
        discount_value: float,
        start_date: datetime,
        end_date: datetime,
        condition: str = None
    ) -> Dict[str, Any]:
        """
        Tạo khuyến mãi mới
        
        Args:
            name: Tên khuyến mãi
            promo_type: Loại (PHẦN TRĂM hoặc SỐ TIỀN)
            discount_value: Giá trị giảm
            start_date: Ngày bắt đầu
            end_date: Ngày kết thúc
            condition: Điều kiện áp dụng
            
        Returns:
            Dict chứa thông tin khuyến mãi
        """
        try:
            # Validate
            if not name or len(name.strip()) == 0:
                return self._validation_error("Tên khuyến mãi không được để trống", "name")
            
            if promo_type not in ['PHẦN TRĂM', 'SỐ TIỀN']:
                return self._validation_error("Loại khuyến mãi không hợp lệ", "promo_type")
            
            if discount_value <= 0:
                return self._validation_error("Giá trị giảm phải lớn hơn 0", "discount_value")
            
            if promo_type == 'PHẦN TRĂM' and discount_value > 100:
                return self._validation_error("Phần trăm giảm không thể lớn hơn 100%", "discount_value")
            
            if end_date <= start_date:
                return self._validation_error("Ngày kết thúc phải sau ngày bắt đầu", "end_date")
            
            # Create promotion
            promotion_id = self.promotion_repo.create(
                name=name.strip(),
                promo_type=promo_type,
                discount_value=discount_value,
                start_date=start_date,
                end_date=end_date,
                condition=condition
            )
            
            if not promotion_id:
                return self._error_response("Tạo khuyến mãi thất bại", "CREATE_FAILED")
            
            promotion = self.promotion_repo.get_by_id(promotion_id)
            
            return self._success_response(
                data=promotion,
                message="Tạo khuyến mãi thành công"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi tạo khuyến mãi: {str(e)}", "CREATE_ERROR")
    
    def update_promotion(self, promotion_id: int, **kwargs) -> Dict[str, Any]:
        """
        Cập nhật khuyến mãi
        
        Args:
            promotion_id: Mã khuyến mãi
            **kwargs: Các trường cần cập nhật
            
        Returns:
            Dict chứa thông tin khuyến mãi sau cập nhật
        """
        try:
            if not promotion_id:
                return self._validation_error("Mã khuyến mãi không hợp lệ", "promotion_id")
            
            promotion = self.promotion_repo.get_by_id(promotion_id)
            if not promotion:
                return self._error_response("Khuyến mãi không tồn tại", "NOT_FOUND")
            
            success = self.promotion_repo.update(promotion_id, **kwargs)
            if not success:
                return self._error_response("Cập nhật thất bại", "UPDATE_FAILED")
            
            updated = self.promotion_repo.get_by_id(promotion_id)
            
            return self._success_response(
                data=updated,
                message="Cập nhật thành công"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi cập nhật: {str(e)}", "UPDATE_ERROR")
    
    def deactivate_promotion(self, promotion_id: int) -> Dict[str, Any]:
        """
        Ngừng áp dụng khuyến mãi
        
        Args:
            promotion_id: Mã khuyến mãi
            
        Returns:
            Dict chứa status
        """
        try:
            if not promotion_id:
                return self._validation_error("Mã khuyến mãi không hợp lệ", "promotion_id")
            
            promotion = self.promotion_repo.get_by_id(promotion_id)
            if not promotion:
                return self._error_response("Khuyến mãi không tồn tại", "NOT_FOUND")
            
            success = self.promotion_repo.deactivate(promotion_id)
            if not success:
                return self._error_response("Ngừng khuyến mãi thất bại", "DEACTIVATE_FAILED")
            
            return self._success_response(message="Ngừng khuyến mãi thành công")
            
        except Exception as e:
            return self._error_response(f"Lỗi ngừng khuyến mãi: {str(e)}", "DEACTIVATE_ERROR")
    
    def activate_promotion(self, promotion_id: int) -> Dict[str, Any]:
        """
        Kích hoạt lại khuyến mãi
        
        Args:
            promotion_id: Mã khuyến mãi
            
        Returns:
            Dict chứa status
        """
        try:
            if not promotion_id:
                return self._validation_error("Mã khuyến mãi không hợp lệ", "promotion_id")
            
            promotion = self.promotion_repo.get_by_id(promotion_id)
            if not promotion:
                return self._error_response("Khuyến mãi không tồn tại", "NOT_FOUND")
            
            success = self.promotion_repo.activate(promotion_id)
            if not success:
                return self._error_response("Kích hoạt thất bại", "ACTIVATE_FAILED")
            
            return self._success_response(message="Kích hoạt khuyến mãi thành công")
            
        except Exception as e:
            return self._error_response(f"Lỗi kích hoạt: {str(e)}", "ACTIVATE_ERROR")
    
    def get_expired_promotions(self) -> Dict[str, Any]:
        """
        Lấy các khuyến mãi đã hết hạn
        
        Returns:
            Dict chứa danh sách khuyến mãi
        """
        try:
            promotions = self.promotion_repo.get_expired()
            return self._success_response(data=promotions)
        except Exception as e:
            return self._error_response(f"Lỗi lấy danh sách: {str(e)}", "GET_EXPIRED_ERROR")
