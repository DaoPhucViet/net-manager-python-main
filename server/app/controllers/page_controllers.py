"""
Page Controllers - Kết nối UI pages với Services
"""
from PyQt6.QtCore import QObject, pyqtSignal
from typing import Optional, List, Dict, Any
from datetime import date, datetime

from ..services import (
    ComputerService, CustomerService, SessionService,
    ServiceOrderService, BillingService, LogService
)
from ..repositories.price_repository import PriceRepository
from ..repositories.service_repository import ServiceRepository
from ..repositories.invoice_repository import InvoiceRepository


class WorkstationPageController(QObject):
    """Controller cho Workstation page"""
    
    computers_updated = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        self._computer_service = ComputerService()
    
    def get_all_computers(self) -> List[Dict]:
        """Lấy tất cả máy"""
        result = self._computer_service.get_all_computers()
        if result.get('status') == 'success':
            computers = result.get('data', [])
            self.computers_updated.emit(computers)
            return computers
        return []
    
    def get_available_computers(self) -> List[Dict]:
        """Lấy máy trống"""
        result = self._computer_service.get_available_computers()
        if result.get('status') == 'success':
            return result.get('data', [])
        return []
    
    def get_by_status(self, status: str) -> List[Dict]:
        """Lấy máy theo trạng thái"""
        result = self._computer_service.get_by_status(status)
        if result.get('status') == 'success':
            return result.get('data', [])
        return []
    
    def update_status(self, computer_id: int, status: str) -> Dict:
        """Cập nhật trạng thái máy"""
        return self._computer_service.update_status(computer_id, status)
    
    def get_status_summary(self) -> Dict:
        """Lấy tổng kết trạng thái"""
        return self._computer_service.get_status_summary()


class CustomerPageController(QObject):
    """Controller cho Customer page"""
    
    customers_updated = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        self._customer_service = CustomerService()
    
    def get_all_customers(self) -> List[Dict]:
        """Lấy tất cả khách hàng"""
        result = self._customer_service.get_all_customers()
        if result.get('status') == 'success':
            customers = result.get('data', [])
            self.customers_updated.emit(customers)
            return customers
        return []
    
    def search_customers(self, keyword: str) -> List[Dict]:
        """Tìm kiếm khách hàng"""
        result = self._customer_service.search_customer(keyword)
        if result.get('status') == 'success':
            return result.get('data', [])
        return []
    
    def get_customer(self, customer_id: int) -> Optional[Dict]:
        """Lấy thông tin khách hàng"""
        result = self._customer_service.get_customer(customer_id)
        if result.get('status') == 'success':
            return result.get('data')
        return None
    
    def create_customer(self, data: Dict) -> Dict:
        """Tạo khách hàng mới"""
        return self._customer_service.register(
            name=data.get('TENKHACHHANG', ''),
            phone=data.get('SDT'),
            username=data.get('TENDANGNHAP'),
            password=data.get('MATKHAU')
        )
    
    def update_customer(self, customer_id: int, data: Dict) -> Dict:
        """Cập nhật khách hàng"""
        return {'status': 'error', 'message': 'Chưa implement'}
    
    def lock_customer(self, customer_id: int) -> Dict:
        """Khóa khách hàng"""
        return self._customer_service.lock_customer(customer_id)
    
    def unlock_customer(self, customer_id: int) -> Dict:
        """Mở khóa khách hàng"""
        return self._customer_service.unlock_customer(customer_id)


class SessionPageController(QObject):
    """Controller cho Session/Playtime page"""
    
    sessions_updated = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        self._session_service = SessionService()
    
    def get_all_active_sessions(self) -> List[Dict]:
        """Lấy tất cả phiên đang hoạt động"""
        result = self._session_service.get_all_active_sessions()
        if result.get('status') == 'success':
            sessions = result.get('data', [])
            self.sessions_updated.emit(sessions)
            return sessions
        return []
    
    def get_active_sessions(self) -> List[Dict]:
        """Alias cho get_all_active_sessions - tương thích với page_logic"""
        return self.get_all_active_sessions()

    def get_active_sessions_envelope(self) -> Dict:
        result = self._session_service.get_all_active_sessions()
        if result.get('status') == 'success':
            self.sessions_updated.emit(result.get('data', []))
        return result

    def get_active_sessions(self) -> Dict:
        return self.get_active_sessions_envelope()
    
    def get_session_history(self, limit: int = 100) -> Dict:
        """Lấy lịch sử phiên đã kết thúc"""
        from server.app.repositories import SessionRepository
        repo = SessionRepository()
        sessions = repo.get_ended_sessions(limit)
        return {'status': 'success', 'data': sessions}
    
    def start_session(self, computer_id: int, customer_id: int = None) -> Dict:
        """Bắt đầu phiên"""
        result = self._session_service.start_session(computer_id, customer_id)
        self.get_all_active_sessions()
        return result
    
    def end_session(self, session_id: int, payment_method: str = "TIỀN MẶT") -> Dict:
        """Kết thúc phiên"""
        result = self._session_service.end_session(session_id, payment_method)
        self.get_all_active_sessions()
        return result
    
    def get_session_info(self, session_id: int) -> Optional[Dict]:
        """Lấy thông tin phiên"""
        result = self._session_service.get_active_session(session_id=session_id)
        if result.get('status') == 'success':
            return result.get('data')
        return None
    
    def get_current_cost(self, session_id: int) -> Dict:
        """Tính tiền hiện tại"""
        return self._session_service.get_current_cost(session_id)
    
    def cancel_session(self, session_id: int, reason: str = "") -> Dict:
        """Hủy phiên"""
        result = self._session_service.cancel_session(session_id, reason)
        self.get_all_active_sessions()
        return result


class ServicePageController(QObject):
    """Controller cho Service page"""
    
    services_updated = pyqtSignal(list)
    orders_updated = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        self._service_repo = ServiceRepository()
        self._order_service = ServiceOrderService()
    
    def get_all_services(self) -> List[Dict]:
        """Lấy tất cả dịch vụ"""
        services = self._service_repo.get_all()
        if services:
            self.services_updated.emit(services)
            return services
        return []
    
    def get_available_services(self) -> List[Dict]:
        """Lấy dịch vụ có sẵn"""
        return self._service_repo.get_available()
    
    def create_service(self, data: Dict) -> Dict:
        """Tạo dịch vụ mới"""
        try:
            result = self._service_repo.create(**data)
            self.get_all_services()
            return result
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
    
    def update_service(self, service_id: int, data: Dict) -> Dict:
        """Cập nhật dịch vụ"""
        try:
            result = self._service_repo.update(service_id, **data)
            self.get_all_services()
            return result
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
    
    def get_pending_orders(self) -> List[Dict]:
        """Lấy đơn hàng chờ"""
        result = self._order_service.get_pending_orders()
        if result.get('status') == 'success':
            orders = result.get('data', [])
            self.orders_updated.emit(orders)
            return orders
        return []
    
    def mark_order_delivered(self, order_id: int) -> Dict:
        """Đánh dấu đã giao"""
        result = self._order_service.mark_delivered(order_id)
        self.get_pending_orders()
        return result


class InvoicePageController(QObject):
    """Controller cho Payment/Invoice page"""
    
    invoices_updated = pyqtSignal(list)
    REVENUE_INVOICE_TYPES = {
        InvoiceRepository.TYPE_SERVICE,
        InvoiceRepository.TYPE_RECHARGE,
    }
    
    def __init__(self):
        super().__init__()
        self._invoice_repo = InvoiceRepository()
    
    def get_all_invoices(self) -> List[Dict]:
        """Lấy tất cả hóa đơn"""
        invoices = [
            invoice for invoice in self._invoice_repo.get_revenue_invoices_by_date_range(
                "1900-01-01 00:00:00",
                "9999-12-31 23:59:59",
            )
        ]
        if invoices:
            self.invoices_updated.emit(invoices)
            return invoices
        return []
    
    def get_unpaid_invoices(self) -> List[Dict]:
        """Lấy hóa đơn chưa thanh toán"""
        return self._invoice_repo.get_unpaid()
    
    def pay_invoice(self, invoice_id: int) -> Dict:
        """Thanh toán hóa đơn"""
        result = self._invoice_repo.pay(invoice_id)
        self.get_all_invoices()
        return result
    
    def get_daily_revenue(self) -> float:
        """Lấy doanh thu trong ngày"""
        revenue = self._invoice_repo.get_revenue_by_date(date.today().isoformat())
        return float(revenue.get("TONGDOANHTHU") or 0)
    
    def get_monthly_revenue(self) -> float:
        """Lấy doanh thu trong tháng"""
        now = datetime.now()
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        revenue = self._invoice_repo.get_revenue_by_date_range(
            start.strftime("%Y-%m-%d %H:%M:%S"),
            now.strftime("%Y-%m-%d %H:%M:%S"),
        )
        return float(revenue.get("TONGDOANHTHU") or 0)


class LogPageController(QObject):
    """Controller cho System Log page"""
    
    logs_updated = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        from ..repositories.log_repository import LogRepository
        self._log_repo = LogRepository()
    
    def get_recent_logs(self, limit: int = 100) -> List[Dict]:
        """Lấy nhật ký gần đây"""
        logs = self._log_repo.get_all(limit)
        if logs:
            self.logs_updated.emit(logs)
            return logs
        return []
    
    def get_logs_by_action(self, action: str, limit: int = 50) -> List[Dict]:
        """Lấy nhật ký theo hành động"""
        return self._log_repo.get_by_action(action, limit)
    
    def get_logs_by_date_range(self, start_date: str, end_date: str) -> List[Dict]:
        """Lấy nhật ký theo ngày"""
        return self._log_repo.get_by_date_range(start_date, end_date)


class PricePageController(QObject):
    """Controller cho Price page"""
    
    prices_updated = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        self._price_repo = PriceRepository()
    
    def get_all_prices(self) -> List[Dict]:
        """Lấy tất cả bảng giá"""
        result = self._price_repo.get_all()
        if result.get('status') == 'success':
            prices = result.get('data', [])
            self.prices_updated.emit(prices)
            return prices
        return []
    
    def get_active_prices(self) -> List[Dict]:
        """Lấy giá đang áp dụng"""
        result = self._price_repo.get_active()
        if result.get('status') == 'success':
            return result.get('data', [])
        return []
    
    def get_current_price(self, machine_type: str) -> float:
        """Lấy giá hiện tại cho loại máy"""
        price = self._price_repo.get_current_price(machine_type)
        if price:
            return price.get('DONGIAGIO', 0)
        # Giá mặc định
        return 13000 if machine_type == 'VIP' else 9000
    
    def create_price(self, data: Dict) -> Dict:
        """Tạo bảng giá mới"""
        result = self._price_repo.create(**data)
        self.get_all_prices()
        return result
    
    def update_price(self, price_id: int, data: Dict) -> Dict:
        """Cập nhật bảng giá"""
        result = self._price_repo.update(price_id, **data)
        self.get_all_prices()
        return result


class PromotionPageController(QObject):
    """Controller cho Promotion page - Quản lý khuyến mãi"""
    
    promotions_updated = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        from ..services import PromotionService
        self._promotion_service = PromotionService()
    
    def get_all_promotions(self) -> List[Dict]:
        """Lấy tất cả khuyến mãi"""
        result = self._promotion_service.get_all_promotions()
        if result.get('status') == 'success':
            promotions = result.get('data', [])
            self.promotions_updated.emit(promotions)
            return promotions
        return []
    
    def get_active_promotions(self) -> List[Dict]:
        """Lấy khuyến mãi đang áp dụng"""
        result = self._promotion_service.get_active_promotions()
        if result.get('status') == 'success':
            return result.get('data', [])
        return []
    
    def get_expired_promotions(self) -> List[Dict]:
        """Lấy khuyến mãi đã hết hạn"""
        result = self._promotion_service.get_expired_promotions()
        if result.get('status') == 'success':
            return result.get('data', [])
        return []
    
    def create_promotion(self, data: Dict) -> Dict:
        """Tạo khuyến mãi mới"""
        from datetime import datetime
        
        return self._promotion_service.create_promotion(
            name=data.get('TENKHUYENMAI', ''),
            promo_type=data.get('LOAIKM', 'PHAN TRAM'),
            discount_value=float(data.get('GIATRIKM', 0)),
            start_date=data.get('NGAYBATDAU', datetime.now()),
            end_date=data.get('NGAYKETTHUC', datetime.now()),
            condition=data.get('DKAPDUNG')
        )
    
    def update_promotion(self, promotion_id: int, data: Dict) -> Dict:
        """Cập nhật khuyến mãi"""
        return self._promotion_service.update_promotion(promotion_id, **data)
    
    def activate_promotion(self, promotion_id: int) -> Dict:
        """Kích hoạt khuyến mãi"""
        result = self._promotion_service.activate_promotion(promotion_id)
        self.get_all_promotions()
        return result
    
    def deactivate_promotion(self, promotion_id: int) -> Dict:
        """Ngừng khuyến mãi"""
        result = self._promotion_service.deactivate_promotion(promotion_id)
        self.get_all_promotions()
        return result
    
    def calculate_discount(self, promotion_id: int, amount: float) -> Dict:
        """Tính giảm giá"""
        return self._promotion_service.calculate_discount(promotion_id, amount)
    
    def get_best_promotion(self, amount: float) -> Dict:
        """Lấy khuyến mãi tốt nhất cho số tiền"""
        return self._promotion_service.get_best_promotion(amount)


class GamePageController(QObject):
    """Controller cho Game page"""
    
    games_updated = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        from ..repositories.game_repository import GameRepository, ComputerGameRepository
        self._game_repo = GameRepository()
        self._computer_game_repo = ComputerGameRepository()
    
    def get_all_games(self) -> List[Dict]:
        """Lấy tất cả game"""
        games = self._game_repo.get_all()
        if games:
            self.games_updated.emit(games)
        return games
    
    def get_installed_games(self) -> List[Dict]:
        """Lấy game đã cài"""
        return self._computer_game_repo.get_installed()
    
    def search_games(self, keyword: str) -> List[Dict]:
        """Tìm kiếm game"""
        return self._game_repo.search(keyword)
    
    def create_game(self, data: Dict) -> Dict:
        """Thêm game mới"""
        try:
            result = self._game_repo.create(
                name=data.get('TENGAME', data.get('name', '')),
                genre=data.get('THELOAI', data.get('genre')),
                publisher=data.get('NHAPHATHANH', data.get('publisher'))
            )
            return {'status': 'success', 'message': 'Thêm game thành công', 'id': result}
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
    
    def update_game(self, game_id: int, data: Dict) -> Dict:
        """Cập nhật game"""
        try:
            self._game_repo.update(game_id, **data)
            return {'status': 'success', 'message': 'Cập nhật game thành công'}
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
    
    def install_game(self, computer_id: int, game_id: int) -> Dict:
        """Cài đặt game lên máy"""
        try:
            self._computer_game_repo.install(computer_id, game_id)
            return {'status': 'success', 'message': 'Cài game thành công'}
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
    
    def uninstall_game(self, computer_id: int, game_id: int) -> Dict:
        """Gỡ cài đặt game khỏi máy"""
        try:
            self._computer_game_repo.uninstall(computer_id, game_id)
            return {'status': 'success', 'message': 'Gỡ game thành công'}
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
