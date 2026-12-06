"""
Session Service - Quản lý phiên chơi game
"""
from typing import Dict, Any, List, Optional
from datetime import datetime
from .base_service import BaseService
from ..repositories import (
    SessionRepository, ComputerRepository, CustomerRepository,
    PriceRepository, InvoiceRepository, LogRepository
)


class SessionService(BaseService):
    """Quản lý phiên chơi game"""

    @staticmethod
    def _to_int(value) -> Optional[int]:
        try:
            if value is None or str(value).strip() == "":
                return None
            return int(value)
        except (TypeError, ValueError):
            return None

    def __init__(self):
        super().__init__()
        self._session_repo = None
        self._computer_repo = None
        self._customer_repo = None
        self._price_repo = None
        self._invoice_repo = None
        self._log_repo = None
    
    @property
    def session_repo(self) -> SessionRepository:
        if self._session_repo is None:
            self._session_repo = SessionRepository()
        return self._session_repo
    
    @property
    def computer_repo(self) -> ComputerRepository:
        if self._computer_repo is None:
            self._computer_repo = ComputerRepository()
        return self._computer_repo
    
    @property
    def customer_repo(self) -> CustomerRepository:
        if self._customer_repo is None:
            self._customer_repo = CustomerRepository()
        return self._customer_repo
    
    @property
    def price_repo(self) -> PriceRepository:
        if self._price_repo is None:
            self._price_repo = PriceRepository()
        return self._price_repo
    
    @property
    def invoice_repo(self) -> InvoiceRepository:
        if self._invoice_repo is None:
            self._invoice_repo = InvoiceRepository()
        return self._invoice_repo
    
    @property
    def log_repo(self) -> LogRepository:
        if self._log_repo is None:
            self._log_repo = LogRepository()
        return self._log_repo
    
    def start_session(self, computer_id: int, customer_id: int = None, socket_server=None) -> Dict[str, Any]:
        """
        Bắt đầu phiên chơi mới
        
        Args:
            computer_id: Mã máy trạm
            customer_id: Mã khách hàng (None nếu không đăng nhập)
            socket_server: SocketServer instance để kiểm tra kết nối thật của máy cũ
            
        Returns:
            Dict chứa thông tin phiên mới
        """
        try:
            # Validate computer
            if not computer_id:
                return self._validation_error("Mã máy không hợp lệ", "computer_id")
            
            computer = self.computer_repo.get_by_id(computer_id)
            if not computer:
                return self._error_response("Máy không tồn tại", "COMPUTER_NOT_FOUND")

            # Guard: Kiểm tra trực tiếp PHIENCHOI thay vì MAYTRAM.TRANGTHAI.
            # PHIENCHOI là nguồn thật, MAYTRAM.TRANGTHAI có thể bị stale khi server restart
            # hoặc client mất kết nối mà chưa kịp cập nhật.
            active_check = self.session_repo.get_active_session_by_computer(computer_id)
            db_in_use = active_check is not None

            if db_in_use:
                return self._error_response(
                    f"Máy đang có người chơi trên phiên #{active_check.get('MAPHIEN')}. Vui lòng chờ.",
                    "MACHINE_ALREADY_ACTIVE"
                )

            # Nếu MAYTRAM.TRANGTHAI bị lệch (hiện ĐANG SỬ DỤNG nhưng không có phiên),
            # tự động fix trạng thái và cho phép đăng nhập.
            if computer.get('TRANGTHAI') not in ('TRỐNG', None, ''):
                self.computer_repo.update_status(computer_id, 'TRỐNG')
                print(f"[FIX] Tự động fix trạng thái máy #{computer_id} từ '{computer.get('TRANGTHAI')}' -> TRỐNG (không có phiên ĐANG CHƠI)")
            
            # Validate customer if provided
            customer = None
            if customer_id:
                customer = self.customer_repo.get_by_id(customer_id)
                if not customer:
                    return self._error_response("Khách hàng không tồn tại", "CUSTOMER_NOT_FOUND")
                
                if customer.get('TRANGTHAI') == 'KHÓA':
                    return self._error_response("Tài khoản đã bị khóa", "ACCOUNT_LOCKED")
                
                # Check balance - PHẢI có số dư > 0
                sodu = float(customer.get('SODU', 0) or 0)
                if sodu <= 0:
                    return self._error_response(
                        f"Khách hàng {customer.get('HOTEN')} không có số dư!\n"
                        f"Vui lòng nạp tiền trước khi bắt đầu phiên chơi.",
                        "INSUFFICIENT_BALANCE"
                    )
                
                # Check if customer already has active session
                # Dùng ignore_machine để luôn tìm thấy phiên, kể cả khi máy đã bị xóa khỏi MAYTRAM.
                active = self.session_repo.get_active_session_by_customer_ignore_machine(customer_id)
                if active:
                    # Chỉ chặn nếu máy đang ONLINE thật sự (DB + socket).
                    # 'Mất kết nối' hoặc máy không tồn tại trong MAYTRAM → xem xét hủy phiên cũ.
                    old_mamay = active.get('MAMAY')
                    machine_status = active.get('TRANGTHAI_MAY')

                    # Kiểm tra socket connection thật sự của máy cũ
                    old_machine_connected = False
                    if socket_server and old_mamay:
                        try:
                            with socket_server.clients_lock:
                                for _, client in socket_server.clients.items():
                                    if self._to_int(getattr(client, 'computer_id', None)) == old_mamay:
                                        if getattr(client, 'authenticated', False):
                                            old_machine_connected = True
                                            break
                        except Exception:
                            pass

                    is_stale = (
                        machine_status is None
                        or machine_status == 'Mất kết nối'
                        or not old_machine_connected
                    )

                    if not is_stale:
                        return self._error_response(
                            "Khách hàng đang có phiên chơi trên máy khác",
                            "ALREADY_HAS_SESSION"
                        )

                    # Máy offline / không tồn tại / không còn kết nối → hủy phiên cũ và cho phép đăng nhập mới
                    old_session_id = active.get('MAPHIEN')
                    stale_mamay = active.get('MAMAY')
                    # Gọi repo trực tiếp (1 arg) để tránh refund tiền cho phiên treo
                    self.session_repo.cancel_session(old_session_id)
                    if stale_mamay:
                        self.computer_repo.update_status(stale_mamay, 'TRỐNG')
                    active = None
                    print(f"[LOGIN] Đã tự hủy phiên treo #{old_session_id} của {customer.get('HOTEN')}: máy {machine_status or 'không tồn tại'} (socket={old_machine_connected})")
            
            # Get price for this computer type (Hardcoded defaults as per client specification)
            computer_type = computer.get('LOAIMAY', 'THƯỜNG')
            price = 13000 if computer_type == 'VIP' else 9000
            
            # Create session với LOAIMAY
            session_id = self.session_repo.start_session(
                customer_id=customer_id,
                computer_id=computer_id,
                price_per_hour=price
            )
            
            # Update LOAIMAY trong phiên vừa tạo
            if session_id:
                self.session_repo.update_computer_type(session_id, computer_type)

            if not session_id:
                # session_repo.start_session trả None khi máy đã có phiên ĐANG CHƠI.
                # Trả về lỗi rõ ràng thay vì thất bại chung chung.
                computer_name = computer.get('TENMAY') or f"Máy #{computer_id}"
                return self._error_response(
                    f"{computer_name} đã có người chơi. Vui lòng chờ phiên hiện tại kết thúc.",
                    "MACHINE_ALREADY_ACTIVE"
                )
            
            # Update computer status
            self.computer_repo.update_status(computer_id, 'ĐANG SỬ DỤNG')
            
            # Log action
            customer_name = customer.get('HOTEN') if customer else "Khách vãng lai"
            sodu = float(customer.get('SODU', 0)) if customer else 0
            self.log_repo.log_action(
                "BẮT ĐẦU PHIÊN",
                "PHIÊN CHƠI",
                session_id,
                f"{customer_name} bắt đầu chơi trên máy {computer.get('TENMAY')} [{computer_type}] - Giá: {price:,.0f}đ/h - Số dư: {sodu:,.0f}đ"
            )
            
            # Get created session
            session = self.session_repo.get_by_id(session_id)
            
            return self._success_response(
                data={
                    'session_id': session_id,
                    'computer_id': computer_id,
                    'computer_name': computer.get('TENMAY'),
                    'computer_type': computer_type,
                    'customer_id': customer_id,
                    'customer_name': customer_name,
                    'balance': sodu,
                    'price_per_hour': price,
                    'start_time': session.get('THOIGIANBATDAU') if session else None
                },
                message=f"Bắt đầu phiên thành công! Số dư: {sodu:,.0f}đ"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi bắt đầu phiên: {str(e)}", "START_SESSION_ERROR")
    
    def end_session(self, session_id: int, payment_method: str = "TIỀN MẶT") -> Dict[str, Any]:
        """
        Kết thúc phiên chơi, trả về thông tin thanh toán
        
        Args:
            session_id: Mã phiên chơi
            payment_method: Phương thức thanh toán
            
        Returns:
            Dict chứa thông tin thanh toán
        """
        try:
            if not session_id:
                return self._validation_error("Mã phiên không hợp lệ", "session_id")
            
            session = self.session_repo.get_by_id(session_id)
            if not session:
                return self._error_response("Phiên không tồn tại", "SESSION_NOT_FOUND")
            
            if session.get('TRANGTHAI') != 'ĐANG CHƠI':
                return self._error_response("Phiên đã kết thúc", "SESSION_ALREADY_ENDED")
            
            computer_id = session.get('MAMAY')
            customer_id = session.get('MAKHACHHANG')
            charged_amount = max(0.0, float(session.get('THANHTIEN') or 0))
            customer_id = session.get('MAKHACHHANG')
            
            # Calculate duration and cost. Active sessions may already have charged
            # part of this amount while the customer is playing.
            duration_minutes = self.session_repo.calculate_duration(session_id)
            price_per_hour = float(session.get('DONGIAGIO', 0))
            raw_total_cost = (duration_minutes / 60) * price_per_hour if duration_minutes > 0 else 0
            
            # Round to nearest 1000
            raw_total_cost = round(raw_total_cost / 1000) * 1000
            already_charged = max(0.0, float(session.get('THANHTIEN') or 0))
            total_cost = max(raw_total_cost, already_charged)
            amount_to_deduct = max(0.0, total_cost - already_charged)
            customer = self.customer_repo.get_by_id(customer_id) if customer_id else None
            if customer:
                current_balance = float(customer.get('SODU', 0) or 0)
                amount_to_deduct = min(amount_to_deduct, current_balance)
                total_cost = already_charged + amount_to_deduct
            
            # End session
            success = self.session_repo.end_session(
                session_id=session_id,
                end_time=datetime.now(),
                total_minutes=duration_minutes,
                total_cost=total_cost,
            )
            if not success:
                return self._error_response("Kết thúc phiên thất bại", "END_SESSION_FAILED")
            
            # Update computer status
            self.computer_repo.update_status(computer_id, 'TRỐNG')
            
            # Create invoice if customer is logged in or if there's cost
            invoice_id = None
            if customer_id and total_cost > 0:
                invoice_id = self.invoice_repo.create(
                    customer_id=customer_id,
                    invoice_type='THANH TOÁN PHIÊN CHƠI',
                    session_id=session_id,
                    time_charge=total_cost,
                    payment_method=payment_method
                )
                
                # Add invoice detail
                if invoice_id:
                    self.invoice_repo.add_detail(
                        invoice_id=invoice_id,
                        detail_type='TIỀN GIỜ',
                        description=f"Chơi {duration_minutes} phút",
                        quantity=1,
                        unit_price=total_cost
                    )
            
            # Deduct only the uncharged delta. Realtime billing stores the amount
            # already deducted in PHIENCHOI.THANHTIEN.
            if customer_id and amount_to_deduct > 0:
                self.customer_repo.deduct_balance(customer_id, amount_to_deduct)
                customer = self.customer_repo.get_by_id(customer_id)
            elif not customer:
                customer = None

            if customer_id and duration_minutes > 0:
                try:
                    self.customer_repo.add_playtime(customer_id, duration_minutes)
                except Exception:
                    pass
            
            # Log action
            computer = self.computer_repo.get_by_id(computer_id)
            computer_name = computer.get('TENMAY') if computer else f"Máy {computer_id}"
            self.log_repo.log_action(
                "KẾT THÚC PHIÊN",
                "PHIÊN CHƠI",
                session_id,
                f"Kết thúc trên {computer_name} - {duration_minutes} phút - {total_cost:,.0f} VNĐ"
            )
            
            # Get updated session
            updated_session = self.session_repo.get_by_id(session_id)
            
            return self._success_response(
                data={
                    'session_id': session_id,
                    'computer_id': computer_id,
                    'computer_name': computer_name,
                    'customer_id': customer_id,
                    'start_time': session.get('THOIGIANBATDAU'),
                    'end_time': updated_session.get('THOIGIANKETTHUC') if updated_session else datetime.now(),
                    'duration_minutes': duration_minutes,
                    'price_per_hour': price_per_hour,
                    'total_cost': total_cost,
                    'invoice_id': invoice_id,
                    'remaining_balance': customer.get('SODU') if customer else None,
                    'payment_method': payment_method
                },
                message=f"Kết thúc phiên: {duration_minutes} phút - {total_cost:,.0f} VNĐ"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi kết thúc phiên: {str(e)}", "END_SESSION_ERROR")
    
    def get_active_session(self, customer_id: int = None, computer_id: int = None) -> Dict[str, Any]:
        """
        Lấy phiên đang hoạt động
        
        Args:
            customer_id: Mã khách hàng (tùy chọn)
            computer_id: Mã máy (tùy chọn)
            
        Returns:
            Dict chứa thông tin phiên
        """
        try:
            if not customer_id and not computer_id:
                return self._validation_error("Cần cung cấp customer_id hoặc computer_id")
            
            session = None
            
            if computer_id:
                session = self.session_repo.get_active_session_by_computer(computer_id)
            elif customer_id:
                session = self.session_repo.get_active_session_by_customer(customer_id)
            
            if not session:
                return self._success_response(
                    data=None,
                    message="Không có phiên đang hoạt động"
                )
            
            # Calculate current cost
            duration = self.session_repo.calculate_duration(session['MAPHIEN'])
            price = float(session.get('DONGIAGIO', 0))
            current_cost = (duration / 60) * price
            
            session['THOIGIANHIENTAI'] = duration
            session['TIENHIENTAI'] = round(current_cost)
            
            return self._success_response(data=session)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy phiên: {str(e)}", "GET_SESSION_ERROR")
    
    def get_current_cost(self, session_id: int) -> Dict[str, Any]:
        """
        Tính tiền hiện tại của phiên
        
        Args:
            session_id: Mã phiên chơi
            
        Returns:
            Dict chứa thông tin tiền
        """
        try:
            if not session_id:
                return self._validation_error("Mã phiên không hợp lệ", "session_id")
            
            session = self.session_repo.get_by_id(session_id)
            if not session:
                return self._error_response("Phiên không tồn tại", "SESSION_NOT_FOUND")
            
            duration = self.session_repo.calculate_duration(session_id)
            price_per_hour = float(session.get('DONGIAGIO', 0))
            current_cost = (duration / 60) * price_per_hour
            
            return self._success_response(data={
                'session_id': session_id,
                'duration_minutes': duration,
                'price_per_hour': price_per_hour,
                'current_cost': round(current_cost),
                'start_time': session.get('THOIGIANBATDAU')
            })
            
        except Exception as e:
            return self._error_response(f"Lỗi tính tiền: {str(e)}", "CALCULATE_ERROR")
    
    def get_session_history(self, customer_id: int, limit: int = 20) -> Dict[str, Any]:
        """
        Lấy lịch sử phiên của khách
        
        Args:
            customer_id: Mã khách hàng
            limit: Số lượng phiên cần lấy
            
        Returns:
            Dict chứa danh sách phiên
        """
        try:
            if not customer_id:
                return self._validation_error("Mã khách hàng không hợp lệ", "customer_id")
            
            sessions = self.session_repo.get_by_customer(customer_id, limit)
            return self._success_response(data=sessions)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy lịch sử: {str(e)}", "HISTORY_ERROR")
    
    def get_all_active_sessions(self) -> Dict[str, Any]:
        """
        Lấy tất cả phiên đang hoạt động
        
        Returns:
            Dict chứa danh sách phiên
        """
        try:
            sessions = self.session_repo.get_active_sessions()
            return self._success_response(data=sessions)
        except Exception as e:
            return self._error_response(f"Lỗi lấy danh sách: {str(e)}", "GET_ALL_ERROR")
    
    def cancel_session(self, session_id: int, reason: str = None) -> Dict[str, Any]:
        """
        Hủy phiên chơi (không tính tiền)
        
        Args:
            session_id: Mã phiên chơi
            reason: Lý do hủy
            
        Returns:
            Dict chứa status
        """
        try:
            if not session_id:
                return self._validation_error("Mã phiên không hợp lệ", "session_id")
            
            session = self.session_repo.get_by_id(session_id)
            if not session:
                return self._error_response("Phiên không tồn tại", "SESSION_NOT_FOUND")
            
            if session.get('TRANGTHAI') != 'ĐANG CHƠI':
                return self._error_response("Phiên đã kết thúc", "SESSION_ENDED")
            
            computer_id = session.get('MAMAY')
            customer_id = session.get('MAKHACHHANG')
            charged_amount = max(0.0, float(session.get('THANHTIEN') or 0))
            
            # Cancel session
            success = self.session_repo.cancel_session(session_id)
            if success and customer_id and charged_amount > 0:
                self.customer_repo.add_balance(customer_id, charged_amount)
            if not success:
                return self._error_response("Hủy phiên thất bại", "CANCEL_FAILED")
            
            # Update computer status
            self.computer_repo.update_status(computer_id, 'TRỐNG')
            
            # Log action
            self.log_repo.log_action(
                "HỦY PHIÊN",
                "PHIÊN CHƠI",
                session_id,
                f"Hủy phiên - Lý do: {reason or 'Không rõ'}"
            )
            
            return self._success_response(message="Hủy phiên thành công")
            
        except Exception as e:
            return self._error_response(f"Lỗi hủy phiên: {str(e)}", "CANCEL_ERROR")
