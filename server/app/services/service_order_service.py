"""
Service Order Service - Quản lý đơn dịch vụ (đồ ăn, nước uống)
"""
from typing import Dict, Any, List
from .base_service import BaseService
from ..repositories import (
    ServiceRepository, ServiceOrderRepository, InvoiceRepository,
    SessionRepository, CustomerRepository, LogRepository
)


class ServiceOrderService(BaseService):
    """Quản lý đơn dịch vụ (đồ ăn, nước uống)"""
    
    def __init__(self):
        super().__init__()
        self._service_repo = None
        self._order_repo = None
        self._invoice_repo = None
        self._session_repo = None
        self._customer_repo = None
        self._log_repo = None
    
    @property
    def service_repo(self) -> ServiceRepository:
        if self._service_repo is None:
            self._service_repo = ServiceRepository()
        return self._service_repo
    
    @property
    def order_repo(self) -> ServiceOrderRepository:
        if self._order_repo is None:
            self._order_repo = ServiceOrderRepository()
        return self._order_repo
    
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
    def log_repo(self) -> LogRepository:
        if self._log_repo is None:
            self._log_repo = LogRepository()
        return self._log_repo
    
    def create_order(self, session_id: int, items: List[Dict], customer_id: int = None) -> Dict[str, Any]:
        """
        Tạo đơn dịch vụ mới
        
        Args:
            session_id: Mã phiên chơi
            items: Danh sách items [{'madichvu': 1, 'soluong': 2}, ...]
            customer_id: Mã khách hàng (tùy chọn)
            
        Returns:
            Dict chứa thông tin đơn hàng
        """
        try:
            if not session_id:
                return self._validation_error("Mã phiên không hợp lệ", "session_id")
            
            if not items or len(items) == 0:
                return self._validation_error("Danh sách items không được rỗng", "items")
            
            # Get session info
            session = self.session_repo.get_by_id(session_id)
            if not session:
                return self._error_response("Phiên không tồn tại", "SESSION_NOT_FOUND")
            
            computer_id = session.get('MAMAY')
            
            # Use customer from session if not provided
            if not customer_id:
                customer_id = session.get('MAKHACHHANG')
            
            # Validate and calculate items
            total_amount = 0
            valid_items = []
            
            for item in items:
                service_id = item.get('madichvu')
                quantity = item.get('soluong', 1)
                
                if not service_id:
                    continue
                
                # Get service info
                service = self.service_repo.get_by_id(service_id)
                if not service:
                    continue
                
                if service.get('TRANGTHAI') != 'ĐANG BÁN':
                    return self._error_response(
                        f"Dịch vụ '{service.get('TENDICHVU')}' hiện không có",
                        "SERVICE_UNAVAILABLE"
                    )
                
                stock = service.get('SOLUONGTON', 0)
                if stock < quantity:
                    return self._error_response(
                        f"Dịch vụ '{service.get('TENDICHVU')}' không đủ số lượng (còn {stock})",
                        "INSUFFICIENT_STOCK"
                    )
                
                price = float(service.get('DONGIA', 0))
                item_total = price * quantity
                total_amount += item_total
                
                valid_items.append({
                    'service_id': service_id,
                    'service_name': service.get('TENDICHVU'),
                    'quantity': quantity,
                    'unit_price': price,
                    'total': item_total
                })
            
            if len(valid_items) == 0:
                return self._error_response("Không có dịch vụ hợp lệ", "NO_VALID_ITEMS")
            
            # Create order
            order_id = self.order_repo.create(
                customer_id=customer_id,
                computer_id=computer_id,
                session_id=session_id
            )
            
            if not order_id:
                return self._error_response("Tạo đơn thất bại", "CREATE_FAILED")
            
            # Add items to order
            for item in valid_items:
                self.order_repo.add_item(
                    order_id=order_id,
                    service_id=item['service_id'],
                    quantity=item['quantity'],
                    unit_price=item['unit_price']
                )
                
                # Update stock
                self.service_repo.update_stock(item['service_id'], -item['quantity'])
            
            # Log action
            item_names = ", ".join([f"{i['quantity']}x {i['service_name']}" for i in valid_items])
            self.log_repo.log_action(
                "TẠO ĐƠN DỊCH VỤ",
                "ĐƠN DỊCH VỤ",
                order_id,
                f"Đơn: {item_names} - Tổng: {total_amount:,.0f} VNĐ"
            )
            
            # Get created order
            order = self.order_repo.get_by_id(order_id)
            order['ITEMS'] = valid_items
            
            return self._success_response(
                data={
                    'order_id': order_id,
                    'items': valid_items,
                    'total': total_amount,
                    'status': 'ĐÃ GỌI'
                },
                message=f"Tạo đơn thành công: {total_amount:,.0f} VNĐ"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi tạo đơn: {str(e)}", "CREATE_ORDER_ERROR")
    
    def get_order(self, order_id: int) -> Dict[str, Any]:
        """
        Lấy thông tin đơn
        
        Args:
            order_id: Mã đơn dịch vụ
            
        Returns:
            Dict chứa thông tin đơn
        """
        try:
            if not order_id:
                return self._validation_error("Mã đơn không hợp lệ", "order_id")
            
            order = self.order_repo.get_by_id(order_id)
            if not order:
                return self._error_response("Đơn không tồn tại", "ORDER_NOT_FOUND")
            
            # Get order details
            details = self.order_repo.get_details(order_id)
            order['ITEMS'] = details
            
            return self._success_response(data=order)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy đơn: {str(e)}", "GET_ERROR")
    
    def get_pending_orders(self) -> Dict[str, Any]:
        """
        Lấy các đơn chưa giao
        
        Returns:
            Dict chứa danh sách đơn
        """
        try:
            orders = self.order_repo.get_pending()
            return self._success_response(data=orders)
        except Exception as e:
            return self._error_response(f"Lỗi lấy đơn: {str(e)}", "GET_PENDING_ERROR")
    
    def get_orders_by_session(self, session_id: int) -> Dict[str, Any]:
        """
        Lấy đơn theo phiên chơi
        
        Args:
            session_id: Mã phiên chơi
            
        Returns:
            Dict chứa danh sách đơn
        """
        try:
            if not session_id:
                return self._validation_error("Mã phiên không hợp lệ", "session_id")
            
            orders = self.order_repo.get_by_session(session_id)
            return self._success_response(data=orders)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy đơn: {str(e)}", "GET_BY_SESSION_ERROR")

    def _create_paid_service_invoice_for_order(self, order: Dict[str, Any]) -> int:
        """Create a paid service invoice for a delivered order."""
        order_id = order.get('MADONDICHVU')
        total = float(order.get('TONGTIEN', 0) or 0)
        if total <= 0:
            return None

        existing_invoice = self._find_paid_invoice_for_order(order_id)
        if existing_invoice:
            return existing_invoice

        invoice_id = self.invoice_repo.create(
            customer_id=order.get('MAKHACHHANG'),
            invoice_type='MUA DỊCH VỤ',
            session_id=order.get('MAPHIEN'),
            service_charge=total,
            payment_method='TIỀN MẶT'
        )
        if not invoice_id:
            raise RuntimeError("Tạo hóa đơn dịch vụ thất bại")

        details = self.order_repo.get_details(order_id)
        for detail in details:
            service_name = detail.get('TENDICHVU') or f"Dịch vụ #{detail.get('MADICHVU', '')}"
            ok = self.invoice_repo.add_detail(
                invoice_id=invoice_id,
                detail_type='DỊCH VỤ',
                description=f"Đơn #{order_id} - {service_name}",
                quantity=detail.get('SOLUONG', 1),
                unit_price=detail.get('DONGIA', 0)
            )
            if not ok:
                self.invoice_repo.cancel(invoice_id)
                raise RuntimeError("Tạo chi tiết hóa đơn dịch vụ thất bại")

        if not self.invoice_repo.pay(invoice_id, 'TIỀN MẶT'):
            self.invoice_repo.cancel(invoice_id)
            raise RuntimeError("Thanh toán hóa đơn dịch vụ thất bại")

        return invoice_id

    def _find_paid_invoice_for_order(self, order_id: int) -> int:
        if not order_id:
            return None
        try:
            rows = self.invoice_repo._execute_query(
                """
                SELECT TOP 1 h.MAHOADON
                FROM HOADON h
                INNER JOIN CHITIETHOADON cth ON cth.MAHOADON = h.MAHOADON
                WHERE h.LOAIHOADON = N'MUA DỊCH VỤ'
                  AND h.TRANGTHAI = N'ĐÃ THANH TOÁN'
                  AND cth.MOTA LIKE ?
                ORDER BY h.NGAYLAP DESC
                """,
                (f"Đơn #{order_id}%",)
            )
            return rows[0].get('MAHOADON') if rows else None
        except Exception:
            return None
    
    def mark_delivered(self, order_id: int) -> Dict[str, Any]:
        """
        Đánh dấu đã giao và ghi nhận doanh thu dịch vụ.
        
        Args:
            order_id: Mã đơn
            
        Returns:
            Dict chứa status
        """
        try:
            if not order_id:
                return self._validation_error("Mã đơn không hợp lệ", "order_id")
            
            order = self.order_repo.get_by_id(order_id)
            if not order:
                return self._error_response("Đơn không tồn tại", "ORDER_NOT_FOUND")
            
            if order.get('TRANGTHAI') == 'ĐÃ GIAO':
                invoice_id = self._create_paid_service_invoice_for_order(order)
                if invoice_id:
                    self.log_repo.log_action(
                        "GHI NHẬN DOANH THU ĐƠN",
                        "ĐƠN DỊCH VỤ",
                        order_id,
                        f"Tạo bổ sung hóa đơn #{invoice_id} cho đơn đã giao"
                    )
                    return self._success_response(
                        data={
                            'order_id': order_id,
                            'total': float(order.get('TONGTIEN', 0) or 0),
                            'invoice_id': invoice_id,
                            'status': 'ĐÃ GIAO',
                        },
                        message="Đơn đã giao, đã ghi nhận doanh thu"
                    )
                return self._error_response("Đơn đã được giao", "ALREADY_DELIVERED")
            
            if order.get('TRANGTHAI') == 'ĐÃ HỦY':
                return self._error_response("Đơn đã bị hủy", "ORDER_CANCELLED")

            total = float(order.get('TONGTIEN', 0) or 0)
            try:
                invoice_id = self._create_paid_service_invoice_for_order(order)
            except Exception as exc:
                return self._error_response(str(exc), "CREATE_PAID_INVOICE_FAILED")
            
            success = self.order_repo.mark_delivered(order_id)
            if not success:
                if invoice_id:
                    self.invoice_repo.cancel(invoice_id)
                return self._error_response("Cập nhật thất bại", "UPDATE_FAILED")
            
            # Log action
            self.log_repo.log_action(
                "GIAO ĐƠN",
                "ĐƠN DỊCH VỤ",
                order_id,
                f"Đánh dấu đã giao - Doanh thu: {total:,.0f} VNĐ"
                + (f" - Hóa đơn #{invoice_id}" if invoice_id else "")
            )
            
            return self._success_response(
                data={
                    'order_id': order_id,
                    'total': total,
                    'invoice_id': invoice_id,
                    'status': 'ĐÃ GIAO',
                },
                message="Đánh dấu giao thành công"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi cập nhật: {str(e)}", "UPDATE_ERROR")
    
    def mark_paid(self, order_id: int) -> Dict[str, Any]:
        """
        Đánh dấu đã thanh toán và tạo hóa đơn
        
        Args:
            order_id: Mã đơn
            
        Returns:
            Dict chứa thông tin hóa đơn
        """
        try:
            if not order_id:
                return self._validation_error("Mã đơn không hợp lệ", "order_id")
            
            order = self.order_repo.get_by_id(order_id)
            if not order:
                return self._error_response("Đơn không tồn tại", "ORDER_NOT_FOUND")
            
            if order.get('TRANGTHAI') == 'ĐÃ THANH TOÁN':
                return self._error_response("Đơn đã được thanh toán", "ALREADY_PAID")
            
            if order.get('TRANGTHAI') == 'ĐÃ HỦY':
                return self._error_response("Đơn đã bị hủy", "ORDER_CANCELLED")
            
            total = float(order.get('TONGTIEN', 0))
            customer_id = order.get('MAKHACHHANG')
            session_id = order.get('MAPHIEN')
            existing_invoice_id = self._find_paid_invoice_for_order(order_id)
            
            # Create invoice if customer exists
            invoice_id = existing_invoice_id
            if not existing_invoice_id and customer_id and total > 0:
                invoice_id = self.invoice_repo.create(
                    customer_id=customer_id,
                    invoice_type='MUA DỊCH VỤ',
                    session_id=session_id,
                    service_charge=total,
                    payment_method='TIỀN MẶT'
                )
                
                # Add details
                details = self.order_repo.get_details(order_id)
                for detail in details:
                    self.invoice_repo.add_detail(
                        invoice_id=invoice_id,
                        detail_type='DỊCH VỤ',
                        description=detail.get('TENDICHVU'),
                        quantity=detail.get('SOLUONG', 1),
                        unit_price=detail.get('DONGIA', 0)
                    )
                
                # Deduct from balance if has account
                self.customer_repo.deduct_balance(customer_id, total)
            
            # Mark order as paid
            self.order_repo.mark_paid(order_id)
            
            # Log action
            self.log_repo.log_action(
                "THANH TOÁN ĐƠN",
                "ĐƠN DỊCH VỤ",
                order_id,
                f"Thanh toán đơn dịch vụ: {total:,.0f} VNĐ"
            )
            
            return self._success_response(
                data={
                    'order_id': order_id,
                    'total': total,
                    'invoice_id': invoice_id
                },
                message=f"Thanh toán thành công: {total:,.0f} VNĐ"
            )
            
        except Exception as e:
            return self._error_response(f"Lỗi thanh toán: {str(e)}", "PAY_ERROR")
    
    def cancel_order(self, order_id: int, reason: str = None) -> Dict[str, Any]:
        """
        Hủy đơn
        
        Args:
            order_id: Mã đơn
            reason: Lý do hủy
            
        Returns:
            Dict chứa status
        """
        try:
            if not order_id:
                return self._validation_error("Mã đơn không hợp lệ", "order_id")
            
            order = self.order_repo.get_by_id(order_id)
            if not order:
                return self._error_response("Đơn không tồn tại", "ORDER_NOT_FOUND")
            
            if order.get('TRANGTHAI') == 'ĐÃ THANH TOÁN':
                return self._error_response("Đơn đã thanh toán, không thể hủy", "ALREADY_PAID")
            
            if order.get('TRANGTHAI') == 'ĐÃ HỦY':
                return self._error_response("Đơn đã bị hủy", "ALREADY_CANCELLED")
            
            # Restore stock for items
            details = self.order_repo.get_details(order_id)
            for detail in details:
                self.service_repo.update_stock(
                    detail.get('MADICHVU'),
                    detail.get('SOLUONG', 1)
                )
            
            # Cancel order
            success = self.order_repo.cancel(order_id)
            if not success:
                return self._error_response("Hủy đơn thất bại", "CANCEL_FAILED")
            
            # Log action
            self.log_repo.log_action(
                "HỦY ĐƠN",
                "ĐƠN DỊCH VỤ",
                order_id,
                f"Hủy đơn - Lý do: {reason or 'Không rõ'}"
            )
            
            return self._success_response(message="Hủy đơn thành công")
            
        except Exception as e:
            return self._error_response(f"Lỗi hủy đơn: {str(e)}", "CANCEL_ERROR")
    
    def get_menu(self) -> Dict[str, Any]:
        """
        Lấy danh sách dịch vụ có thể đặt
        
        Returns:
            Dict chứa danh sách dịch vụ
        """
        try:
            services = []
            for service in self.service_repo.get_all():
                status = str(service.get('TRANGTHAI') or '').strip().upper()
                stock = int(service.get('SOLUONGTON') or 0)
                if status == 'ĐANG BÁN' and stock > 0:
                    services.append(service)
            return self._success_response(data=services)
        except Exception as e:
            return self._error_response(f"Lỗi lấy menu: {str(e)}", "MENU_ERROR")
    
    def get_menu_by_type(self, service_type: str) -> Dict[str, Any]:
        """
        Lấy dịch vụ theo loại
        
        Args:
            service_type: Loại dịch vụ (ĐỒ ĂN, NƯỚC UỐNG, etc.)
            
        Returns:
            Dict chứa danh sách dịch vụ
        """
        try:
            services = self.service_repo.get_by_type(service_type)
            return self._success_response(data=services)
        except Exception as e:
            return self._error_response(f"Lỗi lấy danh sách: {str(e)}", "GET_BY_TYPE_ERROR")
