"""
Billing Service - Xử lý thanh toán, hóa đơn
"""
from typing import Dict, Any, List
from .base_service import BaseService
from ..repositories import (
    InvoiceRepository, SessionRepository, CustomerRepository,
    PromotionRepository, LogRepository
)


class BillingService(BaseService):
    """Xử lý thanh toán, hóa đơn"""
    
    def __init__(self):
        super().__init__()
        self._invoice_repo = None
        self._session_repo = None
        self._customer_repo = None
        self._promotion_repo = None
        self._log_repo = None
    
    @property
    def invoice_repo(self) -> InvoiceRepository:
        if self._invoice_repo is None:
            self._invoice_repo = InvoiceRepository()
        return self._invoice_repo
    
    @property
    def session_repo(self) -> SessionRepository:
        if self._session_repo is None:
            self._session_repo = SessionRepository()
        return self._session_repo
    
    @property
    def customer_repo(self) -> CustomerRepository:
        if self._customer_repo is None:
            self._customer_repo = CustomerRepository()
        return self._customer_repo
    
    @property
    def promotion_repo(self) -> PromotionRepository:
        if self._promotion_repo is None:
            self._promotion_repo = PromotionRepository()
        return self._promotion_repo
    
    @property
    def log_repo(self) -> LogRepository:
        if self._log_repo is None:
            self._log_repo = LogRepository()
        return self._log_repo
    
    def create_invoice(self, session_id: int, customer_id: int = None) -> Dict[str, Any]:
        """
        Tạo hóa đơn cho phiên
        
        Args:
            session_id: Mã phiên chơi
            customer_id: Mã khách hàng (tùy chọn)
            
        Returns:
            Dict chứa thông tin hóa đơn
        """
        try:
            if not session_id:
                return self._validation_error("Mã phiên không hợp lệ", "session_id")
            
            # Get session info
            session = self.session_repo.get_by_id(session_id)
            if not session:
                return self._error_response("Phiên không tồn tại", "SESSION_NOT_FOUND")
            
            # Use customer from session if not provided
            if not customer_id:
                customer_id = session.get('MAKHACHHANG')
            
            # Calculate amounts
            time_charge = float(session.get('THANHTIEN', 0))
            
            # Create invoice
            invoice_id = self.invoice_repo.create(
                customer_id=customer_id,
                invoice_type='THANH TOÁN PHIÊN CHƠI',
                session_id=session_id,
                time_charge=time_charge,
                payment_method='TIỀN MẶT'
            )
            
            if not invoice_id:
                return self._error_response("Tạo hóa đơn thất bại", "CREATE_FAILED")
            
            # Add detail
            duration = session.get('TONGTHOIGIANPHUT', 0)
            self.invoice_repo.add_detail(
                invoice_id=invoice_id,
                detail_type='TIỀN GIỜ',
                description=f"Chơi game {duration} phút",
                quantity=1,
                unit_price=time_charge
            )
            
            # Log action
            self.log_repo.log_action(
                "TẠO HÓA ĐƠN",
                "HÓA ĐƠN",
                invoice_id,
                f"Tạo hóa đơn cho phiên {session_id} - {time_charge:,.0f} VNĐ"
            )
            
            # Get created invoice
            invoice = self.invoice_repo.get_by_id(invoice_id)
            
            return self._success_response(
                data=invoice,
                message="Tạo hóa đơn thành công"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi tạo hóa đơn: {str(e)}", "CREATE_ERROR")
    
    def pay_invoice(self, invoice_id: int, payment_method: str = "TIỀN MẶT") -> Dict[str, Any]:
        """
        Thanh toán hóa đơn
        
        Args:
            invoice_id: Mã hóa đơn
            payment_method: Phương thức thanh toán
            
        Returns:
            Dict chứa status
        """
        try:
            if not invoice_id:
                return self._validation_error("Mã hóa đơn không hợp lệ", "invoice_id")
            
            invoice = self.invoice_repo.get_by_id(invoice_id)
            if not invoice:
                return self._error_response("Hóa đơn không tồn tại", "INVOICE_NOT_FOUND")
            
            if invoice.get('TRANGTHAI') == 'ĐÃ THANH TOÁN':
                return self._error_response("Hóa đơn đã thanh toán", "ALREADY_PAID")
            
            if invoice.get('TRANGTHAI') == 'ĐÃ HỦY':
                return self._error_response("Hóa đơn đã bị hủy", "INVOICE_CANCELLED")
            
            customer_id = invoice.get('MAKHACHHANG')
            total = float(invoice.get('TONGTHANHTOAN', 0))
            
            # Deduct from customer balance if paying with account balance
            if payment_method == 'SỐ DƯ TÀI KHOẢN' and customer_id:
                customer = self.customer_repo.get_by_id(customer_id)
                if not customer:
                    return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
                
                current_balance = float(customer.get('SODU', 0))
                if current_balance < total:
                    return self._error_response(
                        f"Số dư không đủ (cần: {total:,.0f} VNĐ, có: {current_balance:,.0f} VNĐ)",
                        "INSUFFICIENT_BALANCE"
                    )
                
                self.customer_repo.deduct_balance(customer_id, total)
            
            # Update invoice status
            success = self.invoice_repo.pay(invoice_id, payment_method)
            if not success:
                return self._error_response("Thanh toán thất bại", "PAY_FAILED")
            
            # Log action
            self.log_repo.log_action(
                "THANH TOÁN",
                "HÓA ĐƠN",
                invoice_id,
                f"Thanh toán hóa đơn {invoice_id} - {total:,.0f} VNĐ - {payment_method}"
            )
            
            return self._success_response(
                message=f"Thanh toán thành công: {total:,.0f} VNĐ"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi thanh toán: {str(e)}", "PAY_ERROR")
    
    def get_invoice(self, invoice_id: int) -> Dict[str, Any]:
        """
        Lấy thông tin hóa đơn
        
        Args:
            invoice_id: Mã hóa đơn
            
        Returns:
            Dict chứa thông tin hóa đơn
        """
        try:
            if not invoice_id:
                return self._validation_error("Mã hóa đơn không hợp lệ", "invoice_id")
            
            invoice = self.invoice_repo.get_by_id(invoice_id)
            if not invoice:
                return self._error_response("Hóa đơn không tồn tại", "INVOICE_NOT_FOUND")
            
            # Get details
            details = self.invoice_repo.get_details(invoice_id)
            invoice['CHITIET'] = details
            
            return self._success_response(data=invoice)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy hóa đơn: {str(e)}", "GET_ERROR")
    
    def get_unpaid_invoices(self, customer_id: int = None) -> Dict[str, Any]:
        """
        Lấy hóa đơn chưa thanh toán
        
        Args:
            customer_id: Mã khách hàng (tùy chọn)
            
        Returns:
            Dict chứa danh sách hóa đơn
        """
        try:
            if customer_id:
                # Get unpaid invoices for specific customer
                all_unpaid = self.invoice_repo.get_unpaid()
                invoices = [inv for inv in all_unpaid if inv.get('MAKHACHHANG') == customer_id]
            else:
                invoices = self.invoice_repo.get_unpaid()
            
            return self._success_response(data=invoices)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy hóa đơn: {str(e)}", "GET_UNPAID_ERROR")
    
    def apply_promotion(self, invoice_id: int, promotion_id: int) -> Dict[str, Any]:
        """
        Áp dụng khuyến mãi vào hóa đơn
        
        Args:
            invoice_id: Mã hóa đơn
            promotion_id: Mã khuyến mãi
            
        Returns:
            Dict chứa thông tin sau khi áp dụng
        """
        try:
            if not invoice_id or not promotion_id:
                return self._validation_error("Mã hóa đơn và mã khuyến mãi không hợp lệ")
            
            # Get invoice
            invoice = self.invoice_repo.get_by_id(invoice_id)
            if not invoice:
                return self._error_response("Hóa đơn không tồn tại", "INVOICE_NOT_FOUND")
            
            if invoice.get('TRANGTHAI') == 'ĐÃ THANH TOÁN':
                return self._error_response("Hóa đơn đã thanh toán", "ALREADY_PAID")
            
            if invoice.get('TRANGTHAI') == 'ĐÃ HỦY':
                return self._error_response("Hóa đơn đã bị hủy", "INVOICE_CANCELLED")
            
            # Get promotion
            promotion = self.promotion_repo.get_by_id(promotion_id)
            if not promotion:
                return self._error_response("Khuyến mãi không tồn tại", "PROMOTION_NOT_FOUND")
            
            if promotion.get('TRANGTHAI') != 'ÁP DỤNG':
                return self._error_response("Khuyến mãi không còn áp dụng", "PROMOTION_INACTIVE")
            
            # Calculate discount
            original_total = float(invoice.get('TONGTHANHTOAN', 0))
            discount = self.promotion_repo.calculate_discount(promotion_id, original_total)
            
            # Update invoice
            new_total = original_total - discount
            self.invoice_repo.update(
                invoice_id,
                discount=discount
            )
            
            # Add discount detail
            self.invoice_repo.add_detail(
                invoice_id=invoice_id,
                detail_type='GIẢM GIÁ',
                description=f"Khuyến mãi: {promotion.get('TENKHUYENMAI')}",
                quantity=1,
                unit_price=-discount
            )
            
            # Log action
            self.log_repo.log_action(
                "ÁP DỤNG KHUYẾN MÃI",
                "HÓA ĐƠN",
                invoice_id,
                f"Áp dụng khuyến mãi {promotion.get('TENKHUYENMAI')} - Giảm {discount:,.0f} VNĐ"
            )
            
            # Get updated invoice
            updated_invoice = self.invoice_repo.get_by_id(invoice_id)
            
            return self._success_response(
                data={
                    'invoice': updated_invoice,
                    'original_total': original_total,
                    'discount': discount,
                    'new_total': new_total,
                    'promotion': promotion
                },
                message=f"Áp dụng khuyến mãi thành công: -{discount:,.0f} VNĐ"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi áp dụng khuyến mãi: {str(e)}", "APPLY_PROMO_ERROR")
    
    def cancel_invoice(self, invoice_id: int, reason: str = None) -> Dict[str, Any]:
        """
        Hủy hóa đơn
        
        Args:
            invoice_id: Mã hóa đơn
            reason: Lý do hủy
            
        Returns:
            Dict chứa status
        """
        try:
            if not invoice_id:
                return self._validation_error("Mã hóa đơn không hợp lệ", "invoice_id")
            
            invoice = self.invoice_repo.get_by_id(invoice_id)
            if not invoice:
                return self._error_response("Hóa đơn không tồn tại", "INVOICE_NOT_FOUND")
            
            if invoice.get('TRANGTHAI') == 'ĐÃ HỦY':
                return self._error_response("Hóa đơn đã bị hủy", "ALREADY_CANCELLED")
            
            if invoice.get('TRANGTHAI') == 'ĐÃ THANH TOÁN':
                return self._error_response("Hóa đơn đã thanh toán, không thể hủy", "ALREADY_PAID")
            
            success = self.invoice_repo.cancel(invoice_id)
            if not success:
                return self._error_response("Hủy hóa đơn thất bại", "CANCEL_FAILED")
            
            # Log action
            self.log_repo.log_action(
                "HỦY HÓA ĐƠN",
                "HÓA ĐƠN",
                invoice_id,
                f"Hủy hóa đơn - Lý do: {reason or 'Không rõ'}"
            )
            
            return self._success_response(message="Hủy hóa đơn thành công")
            
        except Exception as e:
            return self._error_response(f"Lỗi hủy hóa đơn: {str(e)}", "CANCEL_ERROR")
    
    def create_recharge_invoice(self, customer_id: int, amount: float, payment_method: str = "TIỀN MẶT") -> Dict[str, Any]:
        """
        Tạo hóa đơn nạp tiền
        
        Args:
            customer_id: Mã khách hàng
            amount: Số tiền nạp
            payment_method: Phương thức thanh toán
            
        Returns:
            Dict chứa thông tin hóa đơn
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            if amount <= 0:
                return self._validation_error("Số tiền nạp phải lớn hơn 0", "amount")
            
            customer = self.customer_repo.get_by_id(customer_id)
            if not customer:
                return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
            
            # Create invoice
            invoice_id = self.invoice_repo.create(
                customer_id=customer_id,
                invoice_type='NẠP TIỀN',
                time_charge=amount,
                payment_method=payment_method
            )
            
            if not invoice_id:
                return self._error_response("Tạo hóa đơn thất bại", "CREATE_FAILED")
            
            # Add detail
            self.invoice_repo.add_detail(
                invoice_id=invoice_id,
                detail_type='NẠP TIỀN',
                description=f"Nạp tiền vào tài khoản",
                quantity=1,
                unit_price=amount
            )
            
            # Auto-pay the invoice
            if not self.invoice_repo.pay(invoice_id, payment_method):
                self.invoice_repo.cancel(invoice_id)
                return self._error_response("Thanh toán hóa đơn nạp tiền thất bại", "PAY_FAILED")
            
            # Add to customer balance
            if not self.customer_repo.add_balance(customer_id, amount):
                self.invoice_repo.cancel(invoice_id)
                return self._error_response("Nạp tiền thất bại", "ADD_BALANCE_FAILED")
            
            # Log action
            self.log_repo.log_action(
                "NẠP TIỀN",
                "HÓA ĐƠN",
                invoice_id,
                f"Nạp tiền {amount:,.0f} VNĐ - {payment_method}"
            )
            
            # Get updated customer
            updated_customer = self.customer_repo.get_by_id(customer_id)
            
            return self._success_response(
                data={
                    'invoice_id': invoice_id,
                    'amount': amount,
                    'new_balance': updated_customer.get('SODU'),
                    'payment_method': payment_method
                },
                message=f"Nạp tiền thành công: {amount:,.0f} VNĐ"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi nạp tiền: {str(e)}", "RECHARGE_ERROR")
    
    def get_customer_invoices(self, customer_id: int, limit: int = 50) -> Dict[str, Any]:
        """
        Lấy lịch sử hóa đơn của khách hàng
        
        Args:
            customer_id: Mã khách hàng
            limit: Số lượng hóa đơn cần lấy
            
        Returns:
            Dict chứa danh sách hóa đơn
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            invoices = self.invoice_repo.get_by_customer(customer_id)[:limit]
            
            return self._success_response(data=invoices)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy lịch sử: {str(e)}", "HISTORY_ERROR")
