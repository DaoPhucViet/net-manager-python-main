"""
Statistics Service - Thống kê và báo cáo
"""
from typing import Dict, Any, List
from datetime import datetime, timedelta
from .base_service import BaseService
from ..repositories import (
    InvoiceRepository, SessionRepository, ComputerRepository,
    CustomerRepository, ServiceRepository, ServiceOrderRepository
)


class StatisticsService(BaseService):
    """Thống kê và báo cáo"""
    
    def __init__(self):
        super().__init__()
        self._invoice_repo = None
        self._session_repo = None
        self._computer_repo = None
        self._customer_repo = None
        self._service_repo = None
        self._order_repo = None
    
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
    def service_repo(self) -> ServiceRepository:
        if self._service_repo is None:
            self._service_repo = ServiceRepository()
        return self._service_repo
    
    @property
    def order_repo(self) -> ServiceOrderRepository:
        if self._order_repo is None:
            self._order_repo = ServiceOrderRepository()
        return self._order_repo
    
    def get_dashboard(self) -> Dict[str, Any]:
        """
        Dashboard tổng quan - số máy, phiên, doanh thu
        
        Returns:
            Dict chứa thông tin tổng quan
        """
        try:
            # Get computer stats
            computers = self.computer_repo.get_all()
            computer_stats = {
                'total': len(computers),
                'available': 0,
                'in_use': 0,
                'locked': 0,
                'maintenance': 0
            }
            for c in computers:
                status = c.get('TRANGTHAI', '')
                if status == 'TRỐNG':
                    computer_stats['available'] += 1
                elif status == 'ĐANG SỬ DỤNG':
                    computer_stats['in_use'] += 1
                elif status == 'KHÓA':
                    computer_stats['locked'] += 1
                elif status == 'BẢO TRÌ':
                    computer_stats['maintenance'] += 1
            
            # Get active sessions
            active_sessions = self.session_repo.get_active_sessions()
            
            # Get today's revenue
            today = datetime.now().strftime('%Y-%m-%d')
            today_revenue = self.invoice_repo.get_revenue_by_date(today)
            
            # Get customer stats
            customers = self.customer_repo.get_all()
            total_customers = len(customers)
            vip_customers = len([c for c in customers if c.get('LOAIKHACH') == 'VIP'])
            
            # Get pending orders
            pending_orders = self.order_repo.get_pending()
            
            dashboard = {
                'computers': computer_stats,
                'active_sessions': len(active_sessions),
                'today_revenue': {
                    'doanh_thu': today_revenue.get('TONGDOANHTHU', 0) or 0,
                    'so_hoadon': today_revenue.get('SOHOADON', 0) or 0,
                    'tien_gio': today_revenue.get('TONGTIENGIO', 0) or 0,
                    'tien_dich_vu': today_revenue.get('TONGTIENDICHVU', 0) or 0
                },
                'customers': {
                    'total': total_customers,
                    'vip': vip_customers
                },
                'pending_orders': len(pending_orders),
                'timestamp': datetime.now()
            }
            
            return self._success_response(data=dashboard)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy dashboard: {str(e)}", "DASHBOARD_ERROR")
    
    def get_daily_revenue(self, days: int = 7) -> Dict[str, Any]:
        """
        Doanh thu theo ngày
        
        Args:
            days: Số ngày cần lấy
            
        Returns:
            Dict chứa danh sách doanh thu
        """
        try:
            if days <= 0 or days > 365:
                return self._validation_error("Số ngày phải từ 1 đến 365", "days")
            
            daily = self.invoice_repo.get_daily_revenue(days)
            return self._success_response(data=daily)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy doanh thu: {str(e)}", "REVENUE_ERROR")
    
    def get_monthly_revenue(self, months: int = 12) -> Dict[str, Any]:
        """
        Doanh thu theo tháng
        
        Args:
            months: Số tháng cần lấy
            
        Returns:
            Dict chứa danh sách doanh thu
        """
        try:
            if months <= 0 or months > 24:
                return self._validation_error("Số tháng phải từ 1 đến 24", "months")
            
            monthly = self.invoice_repo.get_monthly_revenue(months)
            return self._success_response(data=monthly)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy doanh thu: {str(e)}", "REVENUE_ERROR")
    
    def get_revenue_by_date_range(self, start_date: str, end_date: str) -> Dict[str, Any]:
        """
        Doanh thu trong khoảng ngày
        
        Args:
            start_date: Ngày bắt đầu (YYYY-MM-DD)
            end_date: Ngày kết thúc (YYYY-MM-DD)
            
        Returns:
            Dict chứa thông tin doanh thu
        """
        try:
            if not start_date or not end_date:
                return self._validation_error("Cần cung cấp ngày bắt đầu và kết thúc")
            
            if len(str(start_date)) == 10:
                start_date = f"{start_date} 00:00:00"
            if len(str(end_date)) == 10:
                end_date = f"{end_date} 23:59:59"

            revenue = self.invoice_repo.get_revenue_by_date_range(start_date, end_date)
            return self._success_response(data=revenue)
            
        except Exception as e:
            return self._error_response(f"Lỗi lấy doanh thu: {str(e)}", "REVENUE_ERROR")
    
    def get_computer_usage(self) -> Dict[str, Any]:
        """
        Thống kê sử dụng máy
        
        Returns:
            Dict chứa thông tin sử dụng máy
        """
        try:
            computers = self.computer_repo.get_all()
            
            usage_list = []
            for computer in computers:
                computer_id = computer.get('MAMAY')
                
                # Get sessions for this computer (last 30 days)
                sessions = self.session_repo.get_by_computer(computer_id, limit=100)
                
                total_time = sum(s.get('TONGTHOIGIANPHUT', 0) for s in sessions)
                total_revenue = sum(s.get('THANHTIEN', 0) for s in sessions)
                
                usage_list.append({
                    'computer_id': computer_id,
                    'computer_name': computer.get('TENMAY'),
                    'computer_type': computer.get('LOAIMAY'),
                    'status': computer.get('TRANGTHAI'),
                    'total_sessions': len(sessions),
                    'total_minutes': total_time,
                    'total_revenue': total_revenue
                })
            
            # Sort by total revenue
            usage_list.sort(key=lambda x: x['total_revenue'], reverse=True)
            
            return self._success_response(data=usage_list)
            
        except Exception as e:
            return self._error_response(f"Lỗi thống kê: {str(e)}", "USAGE_ERROR")
    
    def get_top_customers(self, limit: int = 10) -> Dict[str, Any]:
        """
        Top khách hàng theo doanh thu
        
        Args:
            limit: Số lượng khách hàng cần lấy
            
        Returns:
            Dict chứa danh sách khách hàng
        """
        try:
            if limit <= 0 or limit > 100:
                return self._validation_error("Limit phải từ 1 đến 100", "limit")
            
            customers = self.customer_repo.get_all()
            
            customer_stats = []
            for customer in customers:
                customer_id = customer.get('MAKHACHHANG')
                
                # Get invoices for this customer
                invoices = self.invoice_repo.get_by_customer(customer_id)
                total_spent = sum(
                    float(inv.get('TONGTHANHTOAN', 0) or 0)
                    for inv in invoices
                    if inv.get('TRANGTHAI') == 'ĐÃ THANH TOÁN'
                    and inv.get('LOAIHOADON') in {'MUA DỊCH VỤ', 'NẠP TIỀN'}
                )
                
                # Get session count
                sessions = self.session_repo.get_by_customer(customer_id)
                
                customer_stats.append({
                    'customer_id': customer_id,
                    'name': customer.get('HOTEN'),
                    'phone': customer.get('SODIENTHOAI'),
                    'customer_type': customer.get('LOAIKHACH'),
                    'balance': customer.get('SODU'),
                    'total_spent': total_spent,
                    'total_sessions': len(sessions)
                })
            
            # Sort by total spent
            customer_stats.sort(key=lambda x: x['total_spent'], reverse=True)
            
            return self._success_response(data=customer_stats[:limit])
            
        except Exception as e:
            return self._error_response(f"Lỗi thống kê: {str(e)}", "TOP_CUSTOMERS_ERROR")
    
    def get_service_stats(self) -> Dict[str, Any]:
        """
        Thống kê dịch vụ
        
        Returns:
            Dict chứa thông tin thống kê dịch vụ
        """
        try:
            # Get all services
            services = self.service_repo.get_all()
            
            service_stats = []
            for service in services:
                service_id = service.get('MADICHVU')
                
                # Count orders
                all_orders = self.order_repo.get_all()
                order_count = 0
                revenue = 0
                
                for order in all_orders:
                    order_id = order.get('MADONDICHVU')
                    details = self.order_repo.get_details(order_id)
                    
                    for detail in details:
                        if detail.get('MADICHVU') == service_id:
                            order_count += detail.get('SOLUONG', 1)
                            revenue += float(detail.get('THANHTIEN', 0))
                
                service_stats.append({
                    'service_id': service_id,
                    'service_name': service.get('TENDICHVU'),
                    'service_type': service.get('LOAIDICHVU'),
                    'price': service.get('DONGIA'),
                    'stock': service.get('SOLUONGTON'),
                    'status': service.get('TRANGTHAI'),
                    'total_orders': order_count,
                    'total_revenue': revenue
                })
            
            # Sort by revenue
            service_stats.sort(key=lambda x: x['total_revenue'], reverse=True)
            
            # Calculate totals
            total_service_revenue = sum(s['total_revenue'] for s in service_stats)
            total_service_orders = sum(s['total_orders'] for s in service_stats)
            
            return self._success_response(data={
                'services': service_stats,
                'summary': {
                    'total_revenue': total_service_revenue,
                    'total_orders': total_service_orders,
                    'total_services': len(services)
                }
            })
            
        except Exception as e:
            return self._error_response(f"Lỗi thống kê: {str(e)}", "SERVICE_STATS_ERROR")
    
    def get_session_stats(self, days: int = 30) -> Dict[str, Any]:
        """
        Thống kê phiên chơi
        
        Args:
            days: Số ngày cần thống kê
            
        Returns:
            Dict chứa thông tin thống kê
        """
        try:
            if days <= 0 or days > 365:
                return self._validation_error("Số ngày phải từ 1 đến 365", "days")
            
            # Get all sessions (simplified - in production would filter by date)
            all_sessions = self.session_repo.get_all()
            
            total_sessions = len(all_sessions)
            total_minutes = sum(s.get('TONGTHOIGIANPHUT', 0) for s in all_sessions)
            total_revenue = sum(float(s.get('THANHTIEN', 0)) for s in all_sessions)
            
            # Calculate average
            avg_minutes = total_minutes / total_sessions if total_sessions > 0 else 0
            avg_revenue = total_revenue / total_sessions if total_sessions > 0 else 0
            
            # Peak hours (simplified)
            peak_stats = {}
            for session in all_sessions:
                start_time = session.get('THOIGIANBATDAU')
                if start_time:
                    hour = start_time.hour
                    if hour not in peak_stats:
                        peak_stats[hour] = 0
                    peak_stats[hour] += 1
            
            return self._success_response(data={
                'total_sessions': total_sessions,
                'total_minutes': total_minutes,
                'total_revenue': total_revenue,
                'average_minutes': round(avg_minutes, 1),
                'average_revenue': round(avg_revenue, 2),
                'peak_hours': peak_stats
            })
            
        except Exception as e:
            return self._error_response(f"Lỗi thống kê: {str(e)}", "SESSION_STATS_ERROR")
    
    def get_summary_report(self) -> Dict[str, Any]:
        """
        Báo cáo tổng hợp
        
        Returns:
            Dict chứa báo cáo tổng hợp
        """
        try:
            # Get date range (last 30 days)
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)
            start_str = start_date.strftime('%Y-%m-%d 00:00:00')
            end_str = end_date.strftime('%Y-%m-%d 23:59:59')
            
            # Revenue
            revenue = self.invoice_repo.get_revenue_by_date_range(start_str, end_str)
            
            # Computer usage
            computers = self.computer_repo.get_all()
            
            # Customer stats
            customers = self.customer_repo.get_all()
            
            # Service stats
            services = self.service_repo.get_all()
            
            report = {
                'period': {
                    'start_date': start_str,
                    'end_date': end_str,
                    'days': 30
                },
                'revenue': {
                    'total': revenue.get('TONGDOANHTHU', 0) or 0,
                    'from_time': revenue.get('TONGTIENGIO', 0) or 0,
                    'from_services': revenue.get('TONGTIENDICHVU', 0) or 0,
                    'discounts': revenue.get('TONGGIAMGIA', 0) or 0,
                    'invoice_count': revenue.get('SOHOADON', 0) or 0
                },
                'computers': {
                    'total': len(computers),
                    'available': len([c for c in computers if c.get('TRANGTHAI') == 'TRỐNG']),
                    'in_use': len([c for c in computers if c.get('TRANGTHAI') == 'ĐANG SỬ DỤNG'])
                },
                'customers': {
                    'total': len(customers),
                    'vip': len([c for c in customers if c.get('LOAIKHACH') == 'VIP'])
                },
                'services': {
                    'total': len(services),
                    'available': len([s for s in services if s.get('TRANGTHAI') == 'ĐANG BÁN'])
                },
                'generated_at': datetime.now()
            }
            
            return self._success_response(data=report)
            
        except Exception as e:
            return self._error_response(f"Lỗi tạo báo cáo: {str(e)}", "REPORT_ERROR")
