"""
Message Handler - Xử lý message từ Client và gọi Services
"""
import logging
from datetime import datetime
from typing import Any, Optional

from .client_handler import ClientHandler
from .protocol import MessageProtocol, ClientActions, ServerActions

# Import Services
from ..services import (
    AuthService,
    SessionService, 
    CustomerService,
    ComputerService,
    ServiceOrderService,
    BillingService
)


class MessageHandler:
    """
    Xử lý message từ Client
    
    Nhận message → Gọi Service tương ứng → Trả về response
    """
    
    def __init__(self, server):
        self.server = server
        self.logger = logging.getLogger("MessageHandler")
        
        # Khởi tạo Services
        self._auth_service: Optional[AuthService] = None
        self._session_service: Optional[SessionService] = None
        self._customer_service: Optional[CustomerService] = None
        self._computer_service: Optional[ComputerService] = None
        self._service_order_service: Optional[ServiceOrderService] = None
        self._billing_service: Optional[BillingService] = None
    
    # ==================== SERVICES ====================
    
    @property
    def auth_service(self) -> AuthService:
        if self._auth_service is None:
            self._auth_service = AuthService()
        return self._auth_service
    
    @property
    def session_service(self) -> SessionService:
        if self._session_service is None:
            self._session_service = SessionService()
        return self._session_service
    
    @property
    def customer_service(self) -> CustomerService:
        if self._customer_service is None:
            self._customer_service = CustomerService()
        return self._customer_service
    
    @property
    def computer_service(self) -> ComputerService:
        if self._computer_service is None:
            self._computer_service = ComputerService()
        return self._computer_service
    
    @property
    def service_order_service(self) -> ServiceOrderService:
        if self._service_order_service is None:
            self._service_order_service = ServiceOrderService()
        return self._service_order_service
    
    @property
    def billing_service(self) -> BillingService:
        if self._billing_service is None:
            self._billing_service = BillingService()
        return self._billing_service

    @staticmethod
    def _to_int(value: Any) -> Optional[int]:
        try:
            if value is None or str(value).strip() == "":
                return None
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _customer_payload(customer: dict) -> dict:
        return {
            'customer_id': customer.get('MAKHACHHANG') or customer.get('customer_id'),
            'customer_name': customer.get('HOTEN') or customer.get('TENKHACHHANG') or customer.get('hoten'),
            'balance': customer.get('SODU') or customer.get('sodu') or 0,
            'customer_type': customer.get('LOAIKHACH') or customer.get('LOAIKHACHHANG'),
            'phone': customer.get('SODIENTHOAI') or customer.get('sodienthoai') or '',
            'username': customer.get('TENDANGNHAP') or customer.get('tendangnhap') or '',
            'status': customer.get('TRANGTHAI') or customer.get('trangthai') or '',
        }

    def _active_session_for_client(self, client: ClientHandler) -> Optional[dict]:
        computer_id = self._to_int(getattr(client, "computer_id", None))
        if not computer_id:
            return None
        try:
            return self.session_service.session_repo.get_active_session_by_computer(computer_id)
        except Exception as exc:
            self.logger.warning(f"Không lấy được active session cho máy {computer_id}: {exc}")
            return None

    @staticmethod
    def _active_session_cost(active: dict) -> tuple[int, float]:
        if not active:
            return 0, 0.0
        start_time = active.get('THOIGIANBATDAU')
        if not start_time:
            return 0, 0.0
        try:
            if isinstance(start_time, str):
                text = start_time.replace('T', ' ')
                if '.' in text:
                    text = text.split('.', 1)[0]
                start_time = datetime.fromisoformat(text)
            elapsed_minutes = max(0, int((datetime.now() - start_time).total_seconds() // 60))
            price = float(active.get('DONGIAGIO') or 0)
            cost = (elapsed_minutes / 60.0) * price if price > 0 else 0.0
            return elapsed_minutes, cost
        except Exception:
            return 0, 0.0

    def _sync_active_session_charge(self, active: dict, customer: dict) -> tuple[dict, dict]:
        """Deduct the unpaid elapsed cost before returning session state to a client."""
        if not active or not customer:
            return active, customer

        elapsed_minutes, target_cost = self._active_session_cost(active)
        charged_cost = max(0.0, float(active.get('THANHTIEN') or 0))
        balance = max(0.0, float(customer.get('SODU') or 0))
        charge_now = min(max(0.0, target_cost - charged_cost), balance)

        if charge_now <= 0:
            return active, customer

        customer_id = self._to_int(customer.get('MAKHACHHANG') or active.get('MAKHACHHANG'))
        session_id = self._to_int(active.get('MAPHIEN'))
        if not customer_id or not session_id:
            return active, customer

        if self.customer_service.customer_repo.deduct_balance(customer_id, charge_now):
            charged_cost += charge_now
            balance = max(0.0, balance - charge_now)
            self.session_service.session_repo.update_running_charge(
                session_id,
                elapsed_minutes,
                charged_cost,
            )
            active['THANHTIEN'] = charged_cost
            active['TONGTHOIGIANPHUT'] = elapsed_minutes
            customer['SODU'] = balance

        return active, customer

    def _normalize_order_items(self, items: list) -> list:
        normalized = []
        for item in items or []:
            if not isinstance(item, dict):
                continue
            service_id = self._to_int(item.get('madichvu', item.get('service_id')))
            quantity = self._to_int(item.get('soluong', item.get('quantity', 1))) or 1
            if service_id and quantity > 0:
                normalized.append({'madichvu': service_id, 'soluong': quantity})
        return normalized
    
    # ==================== HANDLE MESSAGE ====================
    
    def handle_message(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """
        Xử lý message từ Client
        
        Args:
            client: ClientHandler đã gửi message
            computer_name: Tên máy
            message: Dict message
            
        Returns:
            Dict response (hoặc None nếu không cần response)
        """
        msg_type = str(message.get('type', '')).lower()
        
        self.logger.info(f"[{computer_name}] Message: {msg_type}")
        
        # Dispatch tới handler tương ứng
        handlers = {
            'login': self._handle_login,
            'quick_login': self._handle_quick_login,
            'logout': self._handle_logout,
            'change_password': self._handle_change_password,
            'update_customer': self._handle_update_customer,
            'start_session': self._handle_start_session,
            'end_session': self._handle_end_session,
            'get_session_info': self._handle_get_session_info,
            'cancel_session': self._handle_cancel_session,
            'recharge': self._handle_recharge,
            'buy_time': self._handle_buy_time,
            'get_balance': self._handle_get_balance,
            'order_service': self._handle_order_service,
            'order': self._handle_order_service,  # alias cho client cũ
            'get_menu': self._handle_get_menu,
            'cancel_order': self._handle_cancel_order,
            'get_transaction_history': self._handle_get_transaction_history,
            'get_session_history': self._handle_get_session_history,
            'send_message': self._handle_send_message,
            'chat': self._handle_send_message,  # alias cho client cũ
            'client_message': self._handle_send_message,
            'support_request': self._handle_send_message,
            'get_messages': self._handle_get_messages,
            'heartbeat': self._handle_heartbeat,
            'ping': self._handle_ping,
            'get_computers': self._handle_get_computers,
            'register_computer': self._handle_register_computer,
        }
        
        handler = handlers.get(msg_type)
        if handler:
            return handler(client, computer_name, message)
        else:
            return self._unknown_command(client, computer_name, msg_type)
    
    # ==================== AUTH HANDLERS ====================
    
    def _handle_login(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý đăng nhập"""
        username = message.get('username', '').strip()
        password = message.get('password', '').strip()
        
        if not username or not password:
            return MessageProtocol.login_response(
                success=False,
                message="Tên đăng nhập và mật khẩu không được để trống"
            )
        
        print(f"[LOGIN] Client {computer_name} đăng nhập bằng tài khoản/SĐT='{username}'")

        try:
            from ..repositories.customer_repository import CustomerRepository
            from ..repositories.computer_repository import ComputerRepository

            customer = CustomerRepository().authenticate(username, password)
            if not customer:
                print(f"[LOGIN] Thất bại: {username} - Sai tài khoản hoặc mật khẩu")
                return MessageProtocol.login_response(
                    success=False,
                    message="Tên đăng nhập hoặc mật khẩu không đúng"
                )

            if str(customer.get('TRANGTHAI', '')).upper() in {'KHÓA', 'KHOA', 'LOCKED'}:
                return MessageProtocol.login_response(
                    success=False,
                    message="Tài khoản đã bị khóa"
                )

            customer_id = self._to_int(customer.get('MAKHACHHANG'))
            computer_id = self._to_int(getattr(client, 'computer_id', None))
            if not computer_id:
                return MessageProtocol.login_response(
                    success=False,
                    message="Client chưa đăng ký máy trạm hợp lệ"
                )

            active = self._active_session_for_client(client)
            if active:
                active_customer_id = self._to_int(active.get('MAKHACHHANG'))
                if active_customer_id and active_customer_id != customer_id:
                    return MessageProtocol.login_response(
                        success=False,
                        message="Máy này đang có phiên chơi của khách khác"
                    )

                active, customer = self._sync_active_session_charge(active, customer)
                customer_balance = float(customer.get('SODU') or 0)
                _, active_cost = self._active_session_cost(active)
                already_charged = max(0.0, float(active.get('THANHTIEN') or 0))
                unpaid_cost = max(0.0, active_cost - already_charged)
                if customer_balance <= 0 and unpaid_cost > 0:
                    self.logger.warning(
                        "Cancel stale active session #%s on %s: cost %.0f exceeds balance %.0f",
                        active.get('MAPHIEN'),
                        computer_name,
                        unpaid_cost,
                        customer_balance,
                    )
                    self.session_service.cancel_session(
                        active.get('MAPHIEN'),
                        "Tự hủy phiên treo khi đăng nhập lại: tiền tạm tính vượt số dư",
                    )
                    active = None

            def _mark_client_authenticated(session_id, start_time=None):
                client.authenticated = True
                client.current_session_id = self._to_int(session_id)
                client.current_customer_id = customer_id
                client.current_customer_name = customer.get('HOTEN') or customer.get('TENKHACHHANG') or username
                client.session_start_time = start_time
                try:
                    self.server._cancel_pending_session_cleanup(client)
                except Exception:
                    pass

            if active:
                payload = self._customer_payload(customer)
                payload.update({
                    'session_id': active.get('MAPHIEN'),
                    'computer_id': computer_id,
                    'computer_name': active.get('TENMAY') or computer_name,
                    'start_time': active.get('THOIGIANBATDAU'),
                    'price_per_hour': active.get('DONGIAGIO'),
                    'charged_cost': active.get('THANHTIEN') or 0,
                })
                _mark_client_authenticated(active.get('MAPHIEN'), active.get('THOIGIANBATDAU'))
                print(f"[LOGIN] Reuse phiên #{active.get('MAPHIEN')}: {username} trên {computer_name}")
                return MessageProtocol.login_response(
                    success=True,
                    data=payload,
                    message="Đăng nhập thành công"
                )

            computer_repo = ComputerRepository()
            computer = computer_repo.get_by_id(computer_id)
            if computer and computer.get('TRANGTHAI') in ('ĐANG SỬ DỤNG', 'MẤT KẾT NỐI', None, ''):
                computer_repo.update_status(computer_id, 'TRỐNG')

            result = self.session_service.start_session(
                computer_id=computer_id,
                customer_id=customer_id,
                socket_server=self.server,
            )
            if result.get('status') != 'success':
                msg = result.get('message', 'Không bắt đầu được phiên chơi')
                if result.get('error_code') == 'MACHINE_ALREADY_ACTIVE':
                    msg = "Máy này đã có người chơi. Vui lòng chờ phiên hiện tại kết thúc."
                return MessageProtocol.login_response(
                    success=False,
                    message=msg
                )

            session_data = result.get('data', {}) or {}
            payload = self._customer_payload(customer)
            start_time = session_data.get('start_time')
            payload.update({
                'session_id': session_data.get('session_id'),
                'computer_id': session_data.get('computer_id') or computer_id,
                'computer_name': session_data.get('computer_name') or computer_name,
                'computer_type': session_data.get('computer_type'),
                'start_time': start_time,
                'price_per_hour': session_data.get('price_per_hour'),
                'charged_cost': 0,
            })

            _mark_client_authenticated(payload.get('session_id'), start_time)
            print(f"[LOGIN] Thành công: {username} trên {computer_name}, phiên #{payload.get('session_id')}")
            return MessageProtocol.login_response(
                success=True,
                data=payload,
                message="Đăng nhập thành công"
            )
        except Exception as exc:
            self.logger.exception("Legacy login failed")
            return MessageProtocol.login_response(
                success=False,
                message=f"Lỗi đăng nhập: {exc}"
            )
    
    def _handle_quick_login(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý đăng nhập nhanh (khách vãng lai)"""
        # Tạo tài khoản khách tạm thời
        # Hoặc sử dụng khách hàng mặc định
        return MessageProtocol.login_response(
            success=True,
            data={
                'customer_id': None,
                'customer_name': 'Khách vãng lai',
                'balance': 0,
                'customer_type': 'VÃNG_LAI',
                'computer_name': computer_name,
                'quick_login': True
            },
            message="Đăng nhập nhanh thành công"
        )
    
    def _handle_logout(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý đăng xuất"""
        session_id = self._to_int(message.get('session_id'))
        if not session_id:
            session_id = self._to_int(getattr(client, 'current_session_id', None))
        if not session_id:
            active = self._active_session_for_client(client)
            session_id = self._to_int(active.get('MAPHIEN')) if active else None

        if not session_id:
            return {
                "type": "logout_response",
                "status": "success",
                "data": {},
                "message": "Không tìm thấy phiên đang hoạt động để đăng xuất",
                "timestamp": datetime.now().isoformat()
            }

        result = self.session_service.end_session(session_id=session_id)
        if result.get('status') == 'success':
            client.authenticated = False
            client.current_session_id = None
            client.current_customer_id = None
            client.current_customer_name = ""
            client.session_start_time = None
            return {
                "type": "logout_response",
                "status": "success",
                "data": result.get('data', {}),
                "message": result.get('message', "Đăng xuất thành công"),
                "timestamp": datetime.now().isoformat()
            }

        if result.get('error_code') in {'SESSION_ALREADY_ENDED', 'SESSION_NOT_FOUND'}:
            client.authenticated = False
            client.current_session_id = None
            client.current_customer_id = None
            client.current_customer_name = ""
            return {
                "type": "logout_response",
                "status": "success",
                "data": result.get('data', {}),
                "message": result.get('message', "Phiên đã kết thúc, client đã đăng xuất"),
                "timestamp": datetime.now().isoformat()
            }

        return {
            "type": "logout_response",
            "status": "error",
            "message": result.get('message', 'Đăng xuất thất bại'),
            "error_code": result.get('error_code', ''),
            "timestamp": datetime.now().isoformat()
        }
    
    def _handle_change_password(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý đổi mật khẩu"""
        customer_id = self._to_int(message.get('customer_id'))
        if not customer_id:
            customer_id = self._to_int(getattr(client, 'current_customer_id', None))
        if not customer_id:
            active = self._active_session_for_client(client)
            customer_id = self._to_int(active.get('MAKHACHHANG')) if active else None
        old_password = message.get('old_password', '')
        new_password = message.get('new_password', '')
        
        if not customer_id:
            return MessageProtocol.error_response('change_password', 'Không xác định được khách hàng', 'INVALID_CUSTOMER')
        
        if not old_password or not new_password:
            return MessageProtocol.error_response('change_password', 'Mật khẩu không được để trống', 'EMPTY_PASSWORD')
        
        if len(new_password) < 6:
            return MessageProtocol.error_response('change_password', 'Mật khẩu mới phải có ít nhất 6 ký tự', 'PASSWORD_TOO_SHORT')
        
        # Gọi Customer Service
        customer = self.customer_service.customer_repo.get_by_id(customer_id)
        if not customer:
            return MessageProtocol.error_response('change_password', 'Khong tim thay khach hang', 'CUSTOMER_NOT_FOUND')
        if not self.customer_service.customer_repo.verify_password(customer_id, old_password):
            return MessageProtocol.error_response('change_password', 'Mat khau hien tai khong dung', 'INVALID_OLD_PASSWORD')

        if self.customer_service.customer_repo.change_password(customer_id, new_password):
            result = {'status': 'success'}
        else:
            result = {
                'status': 'error',
                'message': 'Doi mat khau that bai',
            }
        
        if result['status'] == 'success':
            return MessageProtocol.success_response('change_password', message="Đổi mật khẩu thành công")
        else:
            return MessageProtocol.error_response('change_password', result.get('message', 'Lỗi đổi mật khẩu'))
    
    def _handle_update_customer(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý cập nhật thông tin khách hàng"""
        customer_id = message.get('customer_id')
        fullname = message.get('fullname')
        phone = message.get('phone')
        
        if not customer_id:
            return MessageProtocol.error_response('update_customer', 'Không xác định được khách hàng', 'INVALID_CUSTOMER')
        
        update_data = {}
        if fullname is not None:
            update_data['hoten'] = fullname.strip()
        if phone is not None:
            update_data['sodienthoai'] = phone.strip()
            
        if not update_data:
            return MessageProtocol.error_response('update_customer', 'Không có thông tin thay đổi')
            
        result = self.customer_service.update_customer(customer_id, **update_data)
        
        if result['status'] == 'success':
            updated_customer = result.get('data', {})
            # Cập nhật thông tin phiên nếu cần
            return MessageProtocol.success_response('update_customer', 
                data=self._customer_payload(updated_customer),
                message="Cập nhật thông tin thành công"
            )
        else:
            return MessageProtocol.error_response('update_customer', result.get('message', 'Lỗi cập nhật thông tin'))
    
    # ==================== SESSION HANDLERS ====================
    
    def _handle_start_session(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý bắt đầu phiên"""
        customer_id = message.get('customer_id')  # Có thể là None cho khách
        
        # Gọi Session Service
        result = self.session_service.start_session(
            computer_id=client.computer_id,
            customer_id=customer_id,
            socket_server=self.server,
        )
        
        if result['status'] == 'success':
            data = result.get('data', {})
            client.authenticated = True
            client.current_session_id = self._to_int(data.get('session_id'))
            client.current_customer_id = self._to_int(customer_id)
            response = {
                "type": "session_started",
                "status": "success",
                "data": {
                    'session_id': data.get('session_id'),
                    'computer_name': computer_name,
                    'customer_id': customer_id,
                    'start_time': data.get('start_time'),
                    'price_per_hour': data.get('price_per_hour')
                },
                "message": "Bắt đầu phiên thành công",
                "timestamp": datetime.now().isoformat()
            }
            
            # Cập nhật trạng thái máy trên Server Dashboard
            # (sẽ được gọi qua callback)
            
            return response
        else:
            return MessageProtocol.session_response(
                'start',
                success=False,
                message=result.get('message', 'Lỗi bắt đầu phiên')
            )
    
    def _handle_end_session(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý kết thúc phiên"""
        session_id = message.get('session_id')
        payment_method = message.get('payment_method', 'TIỀN MẶT')
        
        # Gọi Session Service
        result = self.session_service.end_session(
            session_id=session_id,
            payment_method=payment_method
        )
        
        if result['status'] == 'success':
            data = result.get('data', {})
            client.authenticated = False
            client.current_session_id = None
            client.current_customer_id = None
            client.current_customer_name = ""
            return {
                "type": "session_ended",
                "status": "success",
                "data": {
                    'session_id': data.get('session_id'),
                    'duration_minutes': data.get('duration_minutes'),
                    'total_cost': data.get('total_cost'),
                    'remaining_balance': data.get('remaining_balance'),
                    'invoice_id': data.get('invoice_id')
                },
                "message": "Kết thúc phiên thành công",
                "timestamp": datetime.now().isoformat()
            }
        else:
            return MessageProtocol.session_response(
                'end',
                success=False,
                message=result.get('message', 'Lỗi kết thúc phiên')
            )
    
    def _handle_get_session_info(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý lấy thông tin phiên"""
        customer_id = message.get('customer_id')
        
        result = self.session_service.get_active_session(
            customer_id=customer_id,
            computer_id=client.computer_id
        )
        
        if result['status'] == 'success':
            return {
                "type": "session_info",
                "status": "success",
                "data": result.get('data'),
                "timestamp": datetime.now().isoformat()
            }
        else:
            return {
                "type": "session_info",
                "status": "success",
                "data": None,
                "message": "Không có phiên đang hoạt động",
                "timestamp": datetime.now().isoformat()
            }
    
    def _handle_cancel_session(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý hủy phiên"""
        session_id = message.get('session_id')
        reason = message.get('reason', '')
        
        result = self.session_service.cancel_session(session_id, reason)
        
        return MessageProtocol.success_response('cancel_session', 
            data=result.get('data'),
            message=result.get('message', 'Hủy phiên thành công') if result['status'] == 'success' else result.get('message')
        ) if result['status'] == 'success' else MessageProtocol.error_response('cancel_session', result.get('message', 'Lỗi hủy phiên'))
    
    # ==================== MONEY HANDLERS ====================
    
    def _handle_recharge(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý yêu cầu nạp tiền"""
        customer_id = self._to_int(message.get('customer_id'))
        amount = message.get('amount', 0)
        payment_method = message.get('payment_method', 'TIỀN MẶT')
        computer_id = self._to_int(message.get('computer_id')) or self._to_int(getattr(client, 'computer_id', None))

        if not customer_id and computer_id and bool(getattr(client, 'authenticated', False)):
            try:
                active = self.session_service.session_repo.get_active_session_by_computer(computer_id)
                socket_session_id = str(getattr(client, 'current_session_id', '') or '').strip()
                active_session_id = str(active.get('MAPHIEN') or '').strip() if active else ''
                if active and socket_session_id and socket_session_id == active_session_id:
                    customer_id = self._to_int(active.get('MAKHACHHANG'))
            except Exception as exc:
                self.logger.error(f"[SOCKET] Error resolving recharge customer from machine: {exc}")

        try:
            amount = float(amount or 0)
        except (TypeError, ValueError):
            amount = 0
        
        if not customer_id:
            return MessageProtocol.error_response('recharge', 'Không xác định được khách hàng', 'INVALID_CUSTOMER')
        
        if amount <= 0:
            return MessageProtocol.error_response('recharge', 'Số tiền nạp phải lớn hơn 0', 'INVALID_AMOUNT')
        
        # Ghi log yêu cầu nạp tiền vào NHATKYHETHONG dưới dạng Yêu cầu nạp
        try:
            from server.app.repositories.log_repository import LogRepository
            log_repo = LogRepository()
            log_repo.create(
                action=LogRepository.ACTION_RECHARGE,
                target_type="KHACHHANG",
                target_id=customer_id,
                content=f"Yêu cầu nạp: {amount:,.0f}đ từ máy {computer_name} cho tài khoản #{customer_id}"
            )
            log_repo.close()
        except Exception as e:
            self.logger.error(f"[SOCKET] Error logging recharge request: {e}")
            
        return {
            "type": "recharge_success",
            "status": "success",
            "data": {
                'amount': amount,
                'customer_id': customer_id,
                'computer_id': computer_id,
                'computer_name': computer_name,
                'payment_method': payment_method,
                'pending': True
            },
            "message": f"Đã gửi yêu cầu nạp {amount:,.0f}đ. Vui lòng đợi nhân viên xác nhận!",
            "timestamp": datetime.now().isoformat()
        }
    
    def _handle_buy_time(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý mua thêm giờ"""
        customer_id = message.get('customer_id')
        minutes = message.get('minutes', 0)
        
        if not customer_id or minutes <= 0:
            return MessageProtocol.error_response('buy_time', 'Thông tin không hợp lệ', 'INVALID_INFO')
        
        # Tính tiền
        price_per_hour = 5000  # Mặc định
        cost = (minutes / 60) * price_per_hour
        
        result = self.customer_service.deduct_balance(customer_id, cost)
        
        if result['status'] == 'success':
            return {
                "type": "buy_time_success",
                "status": "success",
                "data": {
                    'minutes': minutes,
                    'cost': cost,
                    'new_balance': result.get('data', {}).get('new_balance', 0)
                },
                "message": f"Mua {minutes} phút thành công",
                "timestamp": datetime.now().isoformat()
            }
        else:
            return MessageProtocol.error_response('buy_time', result.get('message', 'Lỗi mua giờ'))
    
    def _handle_get_balance(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý lấy số dư"""
        customer_id = message.get('customer_id')
        
        if not customer_id:
            return MessageProtocol.error_response('get_balance', 'Không xác định được khách hàng', 'INVALID_CUSTOMER')
        
        customer = self.customer_service.get_by_id(customer_id)
        
        if customer and customer.get('data'):
            return {
                "type": "balance_info",
                "status": "success",
                "data": {
                    'customer_id': customer_id,
                    'balance': customer['data'].get('sodu', 0)
                },
                "timestamp": datetime.now().isoformat()
            }
        else:
            return MessageProtocol.error_response('get_balance', 'Không tìm thấy khách hàng', 'NOT_FOUND')
    
    # ==================== SERVICE ORDER HANDLERS ====================
    
    def _handle_order_service(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý đặt dịch vụ"""
        customer_id = self._to_int(message.get('customer_id'))
        session_id = self._to_int(message.get('session_id'))
        items = self._normalize_order_items(message.get('items', []))
        
        if not items:
            return MessageProtocol.error_response('order_service', 'Danh sách đặt hàng trống', 'EMPTY_ORDER')

        if not session_id:
            active = self._active_session_for_client(client)
            if active:
                session_id = self._to_int(active.get('MAPHIEN'))
                customer_id = customer_id or self._to_int(active.get('MAKHACHHANG'))

        if not session_id:
            return MessageProtocol.error_response(
                'order_service',
                'Không tìm thấy phiên chơi đang hoạt động',
                'NO_ACTIVE_SESSION'
            )
        
        result = self.service_order_service.create_order(
            customer_id=customer_id,
            session_id=session_id,
            items=items
        )
        
        if result['status'] == 'success':
            return {
                "type": "order_confirmed",
                "status": "success",
                "data": {
                    'order_id': result.get('data', {}).get('order_id'),
                    'total': result.get('data', {}).get('total', 0),
                    'items_count': len(items)
                },
                "message": "Đặt hàng thành công",
                "timestamp": datetime.now().isoformat()
            }
        else:
            return MessageProtocol.error_response('order_service', result.get('message', 'Lỗi đặt hàng'))
    
    def _handle_get_menu(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý lấy menu dịch vụ"""
        result = self.service_order_service.get_menu()

        if result['status'] == 'success':
            menu = result.get('data', [])
            return {
                "type": "menu_data",
                "status": "success",
                "data": menu,
                "timestamp": datetime.now().isoformat()
            }
        else:
            return {
                "type": "menu_data",
                "status": "success",
                "data": self._get_default_menu(),
                "timestamp": datetime.now().isoformat()
            }
    
    def _handle_cancel_order(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý hủy đơn hàng"""
        order_id = message.get('order_id')
        
        if not order_id:
            return MessageProtocol.error_response('cancel_order', 'Không có mã đơn hàng', 'INVALID_ORDER')
        
        result = self.service_order_service.cancel_order(order_id)
        
        return MessageProtocol.success_response('cancel_order', 
            message="Hủy đơn thành công"
        ) if result['status'] == 'success' else MessageProtocol.error_response('cancel_order', result.get('message', 'Lỗi hủy đơn'))
    
    def _get_default_menu(self) -> list:
        """Menu mặc định"""
        return [
            {"MADICHVU": 1, "TENDICHVU": "Nước lọc", "DONGIA": 5000, "LOAIDICHVU": "NƯỚC UỐNG", "SOLUONGTON": 99, "TRANGTHAI": "ĐANG BÁN"},
            {"MADICHVU": 2, "TENDICHVU": "Coca Cola", "DONGIA": 10000, "LOAIDICHVU": "NƯỚC UỐNG", "SOLUONGTON": 99, "TRANGTHAI": "ĐANG BÁN"},
            {"MADICHVU": 3, "TENDICHVU": "Pepsi", "DONGIA": 10000, "LOAIDICHVU": "NƯỚC UỐNG", "SOLUONGTON": 99, "TRANGTHAI": "ĐANG BÁN"},
            {"MADICHVU": 4, "TENDICHVU": "Cà phê", "DONGIA": 15000, "LOAIDICHVU": "NƯỚC UỐNG", "SOLUONGTON": 99, "TRANGTHAI": "ĐANG BÁN"},
            {"MADICHVU": 5, "TENDICHVU": "Trà sữa", "DONGIA": 20000, "LOAIDICHVU": "NƯỚC UỐNG", "SOLUONGTON": 99, "TRANGTHAI": "ĐANG BÁN"},
            {"MADICHVU": 6, "TENDICHVU": "Mì gói", "DONGIA": 8000, "LOAIDICHVU": "ĐỒ ĂN", "SOLUONGTON": 99, "TRANGTHAI": "ĐANG BÁN"},
            {"MADICHVU": 7, "TENDICHVU": "Bánh bao", "DONGIA": 12000, "LOAIDICHVU": "ĐỒ ĂN", "SOLUONGTON": 99, "TRANGTHAI": "ĐANG BÁN"},
            {"MADICHVU": 8, "TENDICHVU": "Khoai tây chiên", "DONGIA": 15000, "LOAIDICHVU": "ĐỒ ĂN", "SOLUONGTON": 99, "TRANGTHAI": "ĐANG BÁN"},
        ]
    
    # ==================== HISTORY HANDLERS ====================
    
    def _handle_get_transaction_history(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý lấy lịch sử giao dịch"""
        customer_id = message.get('customer_id')
        limit = message.get('limit', 20)
        
        if not customer_id:
            return MessageProtocol.error_response('get_transaction_history', 'Không xác định được khách hàng')
        
        # Lấy từ Invoice Service
        from ..services import InvoiceService
        invoice_service = InvoiceService()
        result = invoice_service.get_by_customer(customer_id, limit)
        
        return {
            "type": "transaction_history",
            "status": "success",
            "data": result.get('data', []) if result['status'] == 'success' else [],
            "timestamp": datetime.now().isoformat()
        }
    
    def _handle_get_session_history(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý lấy lịch sử phiên"""
        customer_id = message.get('customer_id')
        limit = message.get('limit', 20)
        
        if not customer_id:
            return MessageProtocol.error_response('get_session_history', 'Không xác định được khách hàng')
        
        result = self.session_service.get_session_history(customer_id, limit)
        
        return {
            "type": "session_history",
            "status": "success",
            "data": result.get('data', []) if result['status'] == 'success' else [],
            "timestamp": datetime.now().isoformat()
        }
    
    # ==================== CHAT HANDLERS ====================
    
    def _handle_send_message(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý gửi tin nhắn"""
        # Lưu tin nhắn hoặc forward tới dashboard
        chat_message = message.get('message', '')
        category = message.get('category', 'chat')
        
        self.logger.info(f"[{computer_name}] Chat: {chat_message}")

        try:
            from ..repositories.log_repository import LogRepository
            customer_id = self._to_int(message.get('customer_id'))
            computer_id = self._to_int(message.get('computer_id')) or self._to_int(getattr(client, 'computer_id', None))
            target_id = customer_id or computer_id
            LogRepository().log_action(
                "YÊU CẦU HỖ TRỢ" if category == "support" else "TIN NHẮN CLIENT",
                "KHÁCH HÀNG" if customer_id else "MÁY TRẠM",
                target_id,
                f"{computer_name}: {chat_message}"
            )
        except Exception as exc:
            self.logger.warning(f"Không ghi được log tin nhắn client: {exc}")
        
        return {
            "type": "message_sent",
            "status": "success",
            "data": {
                "computer_id": message.get('computer_id') or getattr(client, 'computer_id', None),
                "computer_name": message.get('computer_name') or computer_name,
                "customer_id": message.get('customer_id'),
                "category": category,
                "message": chat_message,
            },
            "message": "Tin nhắn đã gửi",
            "timestamp": datetime.now().isoformat()
        }
    
    def _handle_get_messages(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý lấy tin nhắn mới"""
        # Trả về danh sách tin nhắn từ admin
        return {
            "type": "messages_data",
            "status": "success",
            "data": [],
            "timestamp": datetime.now().isoformat()
        }
    
    # ==================== SYSTEM HANDLERS ====================
    
    def _handle_heartbeat(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý heartbeat"""
        return {
            "type": "heartbeat_ack",
            "timestamp": datetime.now().isoformat()
        }
    
    def _handle_ping(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý ping"""
        return {
            "type": "pong",
            "timestamp": datetime.now().isoformat()
        }
    
    def _handle_get_computers(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý lấy danh sách máy trạm.

        Client fullscreen login cần danh sách máy để chọn. Nếu query DB lỗi do
        schema cũ/thiếu cột, vẫn trả ít nhất các client socket runtime để UI
        không bị trống.
        """
        computers = []

        try:
            # Ưu tiên repository để lấy đầy đủ DB, fallback an toàn nếu query join lỗi.
            from server.app.repositories.computer_repository import ComputerRepository
            repo = ComputerRepository()
            try:
                computers = repo.get_with_current_session()
                # BaseRepository trả [] khi query join lỗi schema, không raise exception.
                if not computers:
                    fallback_rows = repo.get_all()
                    if fallback_rows:
                        self.logger.warning("get_with_current_session returned empty; fallback get_all")
                        computers = fallback_rows
            except Exception as exc:
                self.logger.warning(f"get_with_current_session failed: {exc}; fallback get_all")
                computers = repo.get_all()
        except Exception as exc:
            self.logger.warning(f"Không lấy được danh sách máy từ DB: {exc}")
            computers = []

        # Ghép thêm runtime clients đang kết nối để client vừa register vẫn thấy máy.
        by_name = {str(c.get('TENMAY') or ''): dict(c) for c in computers if c.get('TENMAY')}
        try:
            with self.server.clients_lock:
                connected_clients = list(self.server.clients.items())
            for registered_name, handler in connected_clients:
                name = getattr(handler, 'computer_name', None) or registered_name
                if not name:
                    continue
                item = by_name.get(name, {})
                item.update({
                    'MAMAY': getattr(handler, 'computer_id', None) or item.get('MAMAY'),
                    'TENMAY': name,
                    'LOAIMAY': item.get('LOAIMAY') or 'CLIENT',
                    'TRANGTHAI': item.get('TRANGTHAI') or 'TRỐNG',
                    'SOCKET_ONLINE': True,
                    'IPMAY': f"{handler.address[0]}:{handler.address[1]}",
                })
                by_name[name] = item
            computers = list(by_name.values())
        except Exception as exc:
            self.logger.warning(f"Không ghép được runtime clients vào computer_list: {exc}")

        return {
            "type": "computer_list",
            "status": "success",
            "computers": computers,
            "timestamp": datetime.now().isoformat()
        }
    
    def _handle_register_computer(self, client: ClientHandler, computer_name: str, message: dict) -> dict:
        """Xử lý đăng ký máy trạm"""
        computer_id = message.get('computer_id')
        computer_name = message.get('computer_name', computer_name)
        
        # Cập nhật thông tin client với computer_id
        if computer_id:
            client.computer_id = computer_id
            client.computer_name = computer_name
        
        return {
            "type": "computer_registered",
            "status": "success",
            "computer_id": computer_id,
            "computer_name": computer_name,
            "timestamp": datetime.now().isoformat()
        }
    
    def _unknown_command(self, client: ClientHandler, computer_name: str, cmd: str) -> dict:
        """Xử lý lệnh không xác định"""
        self.logger.warning(f"[{computer_name}] Unknown command: {cmd}")
        return MessageProtocol.error_response(cmd, f"Lệnh không xác định: {cmd}", "UNKNOWN_COMMAND")
