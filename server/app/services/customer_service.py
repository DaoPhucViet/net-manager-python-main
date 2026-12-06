"""
Customer Service - Quản lý khách hàng
"""
from typing import Dict, Any, List
from .base_service import BaseService
from ..repositories import CustomerRepository, LogRepository, InvoiceRepository


class CustomerService(BaseService):
    """Quản lý khách hàng"""
    
    def __init__(self):
        super().__init__()
        self._customer_repo = None
        self._log_repo = None
        self._invoice_repo = None
    
    @property
    def customer_repo(self) -> CustomerRepository:
        if self._customer_repo is None:
            self._customer_repo = CustomerRepository()
        return self._customer_repo
    
    @property
    def log_repo(self) -> LogRepository:
        if self._log_repo is None:
            self._log_repo = LogRepository()
        return self._log_repo
    
    @property
    def invoice_repo(self) -> InvoiceRepository:
        if self._invoice_repo is None:
            self._invoice_repo = InvoiceRepository()
        return self._invoice_repo
    
    def register(self, name: str, phone: str = None, username: str = None, password: str = None) -> Dict[str, Any]:
        """
        Đăng ký khách hàng mới
        
        Args:
            name: Họ tên khách hàng
            phone: Số điện thoại (tùy chọn)
            username: Tên đăng nhập (tùy chọn)
            password: Mật khẩu (tùy chọn)
            
        Returns:
            Dict chứa thông tin khách hàng mới
        """
        try:
            # Validate
            if not name or len(name.strip()) == 0:
                return self._validation_error("Họ tên không được để trống", "name")
            
            name = name.strip()
            
            # Check if username already exists
            if username:
                existing = self.customer_repo.get_by_username(username)
                if existing:
                    return self._validation_error("Tên đăng nhập đã tồn tại", "username")
            
            # Check if phone already exists
            if phone:
                existing = self.customer_repo.get_by_phone(phone)
                if existing:
                    return self._validation_error("Số điện thoại đã được sử dụng", "phone")
            
            # Create customer. CustomerRepository.create() dùng tên cột thật
            # của bảng KHACHHANG: HOTEN, TENDANGNHAP, MATKHAU, SODIENTHOAI.
            customer_id = self.customer_repo.create(
                hoten=name,
                tendangnhap=username or None,
                matkhau=password or '',
                sodienthoai=phone
            )
            
            if not customer_id:
                return self._error_response("Đăng ký thất bại", "REGISTER_FAILED")
            
            # Log action
            self.log_repo.log_action("ĐĂNG KÝ", "KHÁCH HÀNG", customer_id, f"Đăng ký khách hàng: {name}")
            
            # Get created customer
            customer = self.customer_repo.get_by_id(customer_id)
            
            return self._success_response(
                data=customer,
                message="Đăng ký thành công"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi đăng ký: {str(e)}", "REGISTER_ERROR")
    
    def get_customer(self, customer_id: int) -> Dict[str, Any]:
        """
        Lấy thông tin khách hàng
        
        Args:
            customer_id: Mã khách hàng
            
        Returns:
            Dict chứa thông tin khách hàng
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            customer = self.customer_repo.get_by_id(customer_id)
            if not customer:
                return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
            
            return self._success_response(data=customer)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy thông tin: {str(e)}", "GET_ERROR")
    
    def get_all_customers(self) -> Dict[str, Any]:
        """
        Lấy danh sách tất cả khách hàng
        
        Returns:
            Dict chứa danh sách khách hàng
        """
        try:
            customers = self.customer_repo.get_all()
            return self._success_response(data=customers)
        except Exception as e:
            return self._error_response(f"Lỗi lấy danh sách: {str(e)}", "GET_ALL_ERROR")
    
    def get_all(self) -> Dict[str, Any]:
        """Alias tương thích cho controller/UI cũ."""
        return self.get_all_customers()

    def update_balance(self, customer_id: int, amount: float, reason: str = "Nạp tiền") -> Dict[str, Any]:
        """
        Nạp tiền vào tài khoản
        
        Args:
            customer_id: Mã khách hàng
            amount: Số tiền nạp (phải > 0)
            reason: Lý do nạp tiền
            
        Returns:
            Dict chứa thông tin tài khoản sau khi nạp
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            if amount <= 0:
                return self._validation_error("Số tiền nạp phải lớn hơn 0", "amount")
            
            customer = self.customer_repo.get_by_id(customer_id)
            if not customer:
                return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
            
            if customer.get('TRANGTHAI') == 'KHÓA':
                return self._error_response("Tài khoản đã bị khóa", "ACCOUNT_LOCKED")
            
            invoice_id = None
            try:
                payment_method = "TIỀN MẶT"
                if reason:
                    parts = reason.split(" - ", 1)
                    first_part = parts[0].strip()
                    if first_part in ["TIỀN MẶT", "CHUYỂN KHOẢN", "VÍ ĐIỆN TỬ", "SỐ DƯ TÀI KHOẢN"]:
                        payment_method = first_part
                
                invoice_id = self.invoice_repo.create(
                    customer_id=customer_id,
                    invoice_type='NẠP TIỀN',
                    time_charge=amount,
                    payment_method=payment_method
                )
                if not invoice_id:
                    return self._error_response("Tạo hóa đơn nạp tiền thất bại", "CREATE_RECHARGE_INVOICE_FAILED")

                if not self.invoice_repo.add_detail(
                    invoice_id=invoice_id,
                    detail_type='NẠP TIỀN',
                    description=reason or "Nạp tiền vào tài khoản",
                    quantity=1,
                    unit_price=amount
                ):
                    self.invoice_repo.cancel(invoice_id)
                    return self._error_response("Tạo chi tiết hóa đơn nạp tiền thất bại", "CREATE_RECHARGE_DETAIL_FAILED")

                if not self.invoice_repo.pay(invoice_id, payment_method):
                    self.invoice_repo.cancel(invoice_id)
                    return self._error_response("Thanh toán hóa đơn nạp tiền thất bại", "PAY_RECHARGE_INVOICE_FAILED")
            except Exception as inv_err:
                return self._error_response(f"Lỗi tạo hóa đơn nạp tiền: {inv_err}", "RECHARGE_INVOICE_ERROR")

            success = self.customer_repo.add_balance(customer_id, amount)
            if not success:
                if invoice_id:
                    self.invoice_repo.cancel(invoice_id)
                return self._error_response("Nạp tiền thất bại", "ADD_BALANCE_FAILED")

            # Get updated customer
            updated_customer = self.customer_repo.get_by_id(customer_id)
            
            # Log action
            self.log_repo.log_action(
                "NẠP TIỀN",
                "KHÁCH HÀNG",
                customer_id,
                f"Nạp {amount:,.0f} VNĐ - Lý do: {reason}"
            )
            
            return self._success_response(
                data=updated_customer,
                message=f"Nạp tiền thành công: {amount:,.0f} VNĐ"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi nạp tiền: {str(e)}", "RECHARGE_ERROR")
    
    def deduct_balance(self, customer_id: int, amount: float, reason: str = "Thanh toán") -> Dict[str, Any]:
        """
        Trừ tiền từ tài khoản
        
        Args:
            customer_id: Mã khách hàng
            amount: Số tiền cần trừ
            reason: Lý do
            
        Returns:
            Dict chứa thông tin tài khoản sau khi trừ
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            if amount <= 0:
                return self._validation_error("Số tiền phải lớn hơn 0", "amount")
            
            customer = self.customer_repo.get_by_id(customer_id)
            if not customer:
                return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
            
            current_balance = float(customer.get('SODU', 0))
            if current_balance < amount:
                return self._error_response(
                    f"Số dư không đủ (hiện tại: {current_balance:,.0f} VNĐ)",
                    "INSUFFICIENT_BALANCE"
                )
            
            success = self.customer_repo.deduct_balance(customer_id, amount)
            if not success:
                return self._error_response("Trừ tiền thất bại", "DEDUCT_FAILED")
            
            # Get updated customer
            updated_customer = self.customer_repo.get_by_id(customer_id)
            
            # Log action
            self.log_repo.log_action(
                "TRỪ TIỀN",
                "KHÁCH HÀNG",
                customer_id,
                f"Trừ {amount:,.0f} VNĐ - Lý do: {reason}"
            )
            
            return self._success_response(
                data=updated_customer,
                message=f"Trừ tiền thành công: {amount:,.0f} VNĐ"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi trừ tiền: {str(e)}", "DEDUCT_ERROR")
    
    def search_customer(self, keyword: str) -> Dict[str, Any]:
        """
        Tìm kiếm khách hàng
        
        Args:
            keyword: Từ khóa tìm kiếm (tên, SĐT, username)
            
        Returns:
            Dict chứa danh sách khách hàng tìm được
        """
        try:
            if not keyword or len(keyword.strip()) < 2:
                return self._validation_error("Từ khóa phải có ít nhất 2 ký tự", "keyword")
            
            customers = self.customer_repo.search(keyword.strip())
            return self._success_response(data=customers)
            
        except Exception as e:
            return self._error_response(f"Lỗi tìm kiếm: {str(e)}", "SEARCH_ERROR")
    
    def update_customer(self, customer_id: int, **kwargs) -> Dict[str, Any]:
        """
        Cập nhật thông tin khách hàng
        
        Args:
            customer_id: Mã khách hàng
            **kwargs: Các trường cần cập nhật
            
        Returns:
            Dict chứa thông tin khách hàng sau cập nhật
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            customer = self.customer_repo.get_by_id(customer_id)
            if not customer:
                return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
            
            # Update
            success = self.customer_repo.update(customer_id, **kwargs)
            if not success:
                return self._error_response("Cập nhật thất bại", "UPDATE_FAILED")
            
            # Get updated customer
            updated_customer = self.customer_repo.get_by_id(customer_id)
            
            # Log action
            self.log_repo.log_action(
                "CẬP NHẬT",
                "KHÁCH HÀNG",
                customer_id,
                f"Cập nhật thông tin: {kwargs}"
            )
            
            return self._success_response(
                data=updated_customer,
                message="Cập nhật thành công"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi cập nhật: {str(e)}", "UPDATE_ERROR")
    
    def lock_customer(self, customer_id: int, reason: str = None) -> Dict[str, Any]:
        """
        Khóa tài khoản khách hàng
        
        Args:
            customer_id: Mã khách hàng
            reason: Lý do khóa
            
        Returns:
            Dict chứa status
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            customer = self.customer_repo.get_by_id(customer_id)
            if not customer:
                return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
            
            if customer.get('TRANGTHAI') == 'KHÓA':
                return self._error_response("Tài khoản đã bị khóa", "ALREADY_LOCKED")
            
            success = self.customer_repo.lock_customer(customer_id)
            if not success:
                return self._error_response("Khóa tài khoản thất bại", "LOCK_FAILED")
            
            # Log action
            self.log_repo.log_action(
                "KHÓA",
                "KHÁCH HÀNG",
                customer_id,
                f"Khóa tài khoản - Lý do: {reason or 'Không rõ'}"
            )
            
            return self._success_response(message="Khóa tài khoản thành công")
            
        except Exception as e:
            return self._error_response(f"Lỗi khóa tài khoản: {str(e)}", "LOCK_ERROR")
    
    def unlock_customer(self, customer_id: int) -> Dict[str, Any]:
        """
        Mở khóa tài khoản khách hàng
        
        Args:
            customer_id: Mã khách hàng
            
        Returns:
            Dict chứa status
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            customer = self.customer_repo.get_by_id(customer_id)
            if not customer:
                return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
            
            if customer.get('TRANGTHAI') != 'KHÓA':
                return self._error_response("Tài khoản không bị khóa", "NOT_LOCKED")
            
            success = self.customer_repo.unlock_customer(customer_id)
            if not success:
                return self._error_response("Mở khóa thất bại", "UNLOCK_FAILED")
            
            # Log action
            self.log_repo.log_action(
                "MỞ KHÓA",
                "KHÁCH HÀNG",
                customer_id,
                "Mở khóa tài khoản"
            )
            
            return self._success_response(message="Mở khóa tài khoản thành công")
            
        except Exception as e:
            return self._error_response(f"Lỗi mở khóa: {str(e)}", "UNLOCK_ERROR")

    def add_playtime(self, customer_id: int, minutes: int, reason: str = "Cộng giờ chơi") -> Dict[str, Any]:
        """
        Cộng giờ chơi cho khách hàng.
        
        Args:
            customer_id: Mã khách hàng
            minutes: Số phút cần cộng
            reason: Lý do
            
        Returns:
            Dict chứa status
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            if minutes <= 0:
                return self._validation_error("Số phút phải lớn hơn 0", "minutes")
            
            customer = self.customer_repo.get_by_id(customer_id)
            if not customer:
                return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
            
            success = self.customer_repo.add_playtime(customer_id, minutes)
            if not success:
                return self._error_response("Cộng giờ chơi thất bại", "ADD_PLAYTIME_FAILED")
            
            # Get updated customer
            updated_customer = self.customer_repo.get_by_id(customer_id)
            
            # Log action
            self.log_repo.log_action(
                "CỘNG GIỜ CHƠI",
                "KHÁCH HÀNG",
                customer_id,
                f"Cộng {minutes} phút - Lý do: {reason}"
            )
            
            return self._success_response(
                data=updated_customer,
                message=f"Cộng giờ chơi thành công: {minutes} phút"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi cộng giờ chơi: {str(e)}", "ADD_PLAYTIME_ERROR")

    def deduct_playtime(self, customer_id: int, minutes: int, reason: str = "Trừ giờ chơi") -> Dict[str, Any]:
        """
        Trừ giờ chơi của khách hàng.
        
        Args:
            customer_id: Mã khách hàng
            minutes: Số phút cần trừ
            reason: Lý do
            
        Returns:
            Dict chứa status
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            if minutes <= 0:
                return self._validation_error("Số phút phải lớn hơn 0", "minutes")
            
            customer = self.customer_repo.get_by_id(customer_id)
            if not customer:
                return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
            
            current_playtime = int(customer.get('TONGGIOCHOI', 0) or 0)
            if current_playtime < minutes:
                return self._error_response(
                    f"Số giờ chơi không đủ (hiện tại: {current_playtime} phút)",
                    "INSUFFICIENT_PLAYTIME"
                )
            
            success = self.customer_repo.deduct_playtime(customer_id, minutes)
            if not success:
                return self._error_response("Trừ giờ chơi thất bại", "DEDUCT_PLAYTIME_FAILED")
            
            # Get updated customer
            updated_customer = self.customer_repo.get_by_id(customer_id)
            
            # Log action
            self.log_repo.log_action(
                "TRỪ GIỜ CHƠI",
                "KHÁCH HÀNG",
                customer_id,
                f"Trừ {minutes} phút - Lý do: {reason}"
            )
            
            return self._success_response(
                data=updated_customer,
                message=f"Trừ giờ chơi thành công: {minutes} phút"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi trừ giờ chơi: {str(e)}", "DEDUCT_PLAYTIME_ERROR")

    def change_password(self, customer_id: int, new_password: str, phone: str = None) -> Dict[str, Any]:
        """
        Đổi mật khẩu khách hàng (yêu cầu xác minh SĐT).
        
        Args:
            customer_id: Mã khách hàng
            new_password: Mật khẩu mới
            phone: Số điện thoại để xác minh
            
        Returns:
            Dict chứa status
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            if not new_password or len(new_password) < 1:
                return self._validation_error("Mật khẩu phải có ít nhất 1 ký tự", "new_password")
            
            if not phone:
                return self._validation_error("Phải nhập SĐT để xác minh", "phone")
            
            customer = self.customer_repo.get_by_id(customer_id)
            if not customer:
                return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
            
            # Verify phone number
            customer_phone = str(customer.get('SDT', '') or customer.get('SODIENTHOAI', '') or '').strip()
            if customer_phone != phone.strip():
                return self._error_response("Số điện thoại không khớp với tài khoản", "PHONE_MISMATCH")
            
            success = self.customer_repo.change_password(customer_id, new_password)
            if not success:
                return self._error_response("Đổi mật khẩu thất bại", "CHANGE_PASSWORD_FAILED")
            
            # Log action
            self.log_repo.log_action(
                "ĐỔI MẬT KHẨU",
                "KHÁCH HÀNG",
                customer_id,
                "Đổi mật khẩu tài khoản"
            )
            
            return self._success_response(message="Đổi mật khẩu thành công")
            
        except Exception as e:
            return self._error_response(f"Lỗi đổi mật khẩu: {str(e)}", "CHANGE_PASSWORD_ERROR")
    
    def get_top_customers(self, limit: int = 10) -> Dict[str, Any]:
        """
        Lấy danh sách khách hàng VIP/Top
        
        Args:
            limit: Số lượng khách hàng
            
        Returns:
            Dict chứa danh sách khách hàng
        """
        try:
            customers = self.customer_repo.get_top_customers(limit)
            return self._success_response(data=customers)
        except Exception as e:
            return self._error_response(f"Lỗi lấy danh sách: {str(e)}", "GET_TOP_ERROR")
