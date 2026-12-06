"""
Invoice Repository - Repository cho bảng HOADON và CHITIETHOADON
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
import re
from .base_repository import BaseRepository


class InvoiceRepository(BaseRepository):
    """Repository cho bảng HOADON (Hóa đơn)"""
    
    table_name = "HOADON"
    primary_key = "MAHOADON"
    
    # Status constants
    STATUS_UNPAID = "CHƯA THANH TOÁN"
    STATUS_PAID = "ĐÃ THANH TOÁN"
    STATUS_CANCELLED = "ĐÃ HỦY"
    
    # Type constants
    TYPE_SESSION = "THANH TOÁN PHIÊN CHƠI"
    TYPE_RECHARGE = "NẠP TIỀN"
    TYPE_SERVICE = "MUA DỊCH VỤ"
    
    # Payment method constants
    PAYMENT_CASH = "TIỀN MẶT"
    PAYMENT_BANKING = "CHUYỂN KHOẢN"
    PAYMENT_E_WALLET = "VÍ ĐIỆN TỬ"
    PAYMENT_BALANCE = "SỐ DƯ TÀI KHOẢN"

    _REVENUE_TOTAL_CTE = """
            WITH InvoiceRevenue AS (
                SELECT
                    h.MAHOADON,
                    h.NGAYLAP,
                    h.LOAIHOADON,
                    h.TONGTIENGIO,
                    h.TONGTIENDICHVU,
                    h.GIAMGIA,
                    h.TONGTHANHTOAN,
                    COUNT(cth.MACHITIETHOADON) AS DETAIL_COUNT,
                    ISNULL(SUM(CASE WHEN cth.LOAIMUC = N'TIỀN GIỜ' THEN cth.THANHTIEN ELSE 0 END), 0) AS DETAIL_TIME,
                    ISNULL(SUM(CASE WHEN cth.LOAIMUC = N'DỊCH VỤ' THEN cth.THANHTIEN ELSE 0 END), 0) AS DETAIL_SERVICE,
                    ISNULL(SUM(CASE WHEN cth.LOAIMUC = N'NẠP TIỀN' THEN cth.THANHTIEN ELSE 0 END), 0) AS DETAIL_RECHARGE,
                    ISNULL(SUM(CASE WHEN cth.LOAIMUC = N'GIẢM GIÁ' THEN cth.THANHTIEN ELSE 0 END), 0) AS DETAIL_DISCOUNT
                FROM HOADON h
                LEFT JOIN CHITIETHOADON cth ON h.MAHOADON = cth.MAHOADON
                WHERE {where_clause}
                      AND h.TRANGTHAI = N'ĐÃ THANH TOÁN'
                      AND h.LOAIHOADON IN (N'MUA DỊCH VỤ', N'NẠP TIỀN')
                GROUP BY h.MAHOADON, h.NGAYLAP, h.LOAIHOADON,
                         h.TONGTIENGIO, h.TONGTIENDICHVU, h.GIAMGIA, h.TONGTHANHTOAN
            )
    """
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Lấy tất cả hóa đơn"""
        query = """
            SELECT h.MAHOADON, h.MAKHACHHANG, h.MAPHIEN, h.NGAYLAP,
                   h.TONGTIENGIO, h.TONGTIENDICHVU, h.GIAMGIA, h.TONGTHANHTOAN,
                   h.PHUONGTHUCTHANHTOAN, h.LOAIHOADON, h.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG
            FROM HOADON h
            LEFT JOIN KHACHHANG k ON h.MAKHACHHANG = k.MAKHACHHANG
            ORDER BY h.NGAYLAP DESC
        """
        return self._execute_query(query)
    
    def get_by_id(self, invoice_id: int) -> Optional[Dict[str, Any]]:
        """Lấy hóa đơn theo ID"""
        query = """
            SELECT h.MAHOADON, h.MAKHACHHANG, h.MAPHIEN, h.NGAYLAP,
                   h.TONGTIENGIO, h.TONGTIENDICHVU, h.GIAMGIA, h.TONGTHANHTOAN,
                   h.PHUONGTHUCTHANHTOAN, h.LOAIHOADON, h.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG
            FROM HOADON h
            LEFT JOIN KHACHHANG k ON h.MAKHACHHANG = k.MAKHACHHANG
            WHERE h.MAHOADON = ?
        """
        results = self._execute_query(query, (invoice_id,))
        return results[0] if results else None
    
    def get_by_customer(self, customer_id: int) -> List[Dict[str, Any]]:
        """Lấy tất cả hóa đơn của một khách hàng"""
        query = """
            SELECT h.MAHOADON, h.MAKHACHHANG, h.MAPHIEN, h.NGAYLAP,
                   h.TONGTIENGIO, h.TONGTIENDICHVU, h.GIAMGIA, h.TONGTHANHTOAN,
                   h.PHUONGTHUCTHANHTOAN, h.LOAIHOADON, h.TRANGTHAI
            FROM HOADON h
            WHERE h.MAKHACHHANG = ?
            ORDER BY h.NGAYLAP DESC
        """
        return self._execute_query(query, (customer_id,))
    
    def get_by_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        """Lấy hóa đơn của một phiên chơi"""
        query = """
            SELECT h.MAHOADON, h.MAKHACHHANG, h.MAPHIEN, h.NGAYLAP,
                   h.TONGTIENGIO, h.TONGTIENDICHVU, h.GIAMGIA, h.TONGTHANHTOAN,
                   h.PHUONGTHUCTHANHTOAN, h.LOAIHOADON, h.TRANGTHAI
            FROM HOADON h
            WHERE h.MAPHIEN = ?
        """
        results = self._execute_query(query, (session_id,))
        return results[0] if results else None
    
    def get_by_date_range(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """Lấy hóa đơn trong khoảng ngày"""
        query = """
            SELECT h.MAHOADON, h.MAKHACHHANG, h.MAPHIEN, h.NGAYLAP,
                   h.TONGTIENGIO, h.TONGTIENDICHVU, h.GIAMGIA, h.TONGTHANHTOAN,
                   h.PHUONGTHUCTHANHTOAN, h.LOAIHOADON, h.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG
            FROM HOADON h
            LEFT JOIN KHACHHANG k ON h.MAKHACHHANG = k.MAKHACHHANG
            WHERE h.NGAYLAP BETWEEN ? AND ?
            ORDER BY h.NGAYLAP DESC
        """
        return self._execute_query(query, (start_date, end_date))
    
    def get_unpaid(self) -> List[Dict[str, Any]]:
        """Lấy các hóa đơn chưa thanh toán"""
        query = """
            SELECT h.MAHOADON, h.MAKHACHHANG, h.MAPHIEN, h.NGAYLAP,
                   h.TONGTIENGIO, h.TONGTIENDICHVU, h.GIAMGIA, h.TONGTHANHTOAN,
                   h.PHUONGTHUCTHANHTOAN, h.LOAIHOADON, h.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG
            FROM HOADON h
            LEFT JOIN KHACHHANG k ON h.MAKHACHHANG = k.MAKHACHHANG
            WHERE h.TRANGTHAI = 'CHƯA THANH TOÁN'
            ORDER BY h.NGAYLAP DESC
        """
        return self._execute_query(query)
    
    def get_by_type(self, invoice_type: str) -> List[Dict[str, Any]]:
        """Lấy hóa đơn theo loại"""
        query = """
            SELECT h.MAHOADON, h.MAKHACHHANG, h.MAPHIEN, h.NGAYLAP,
                   h.TONGTIENGIO, h.TONGTIENDICHVU, h.GIAMGIA, h.TONGTHANHTOAN,
                   h.PHUONGTHUCTHANHTOAN, h.LOAIHOADON, h.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG
            FROM HOADON h
            LEFT JOIN KHACHHANG k ON h.MAKHACHHANG = k.MAKHACHHANG
            WHERE h.LOAIHOADON = ?
            ORDER BY h.NGAYLAP DESC
        """
        return self._execute_query(query, (invoice_type,))

    def get_revenue_invoices_by_date_range(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """Lấy hóa đơn doanh thu với tổng tiền đã chuẩn hóa từ chi tiết."""
        query = """
            SELECT h.MAHOADON, h.MAKHACHHANG, h.MAPHIEN, h.NGAYLAP,
                   h.TONGTIENGIO, h.TONGTIENDICHVU, h.GIAMGIA,
                   CASE
                       WHEN COUNT(cth.MACHITIETHOADON) > 0 THEN
                           ISNULL(SUM(CASE WHEN cth.LOAIMUC IN (N'TIỀN GIỜ', N'DỊCH VỤ', N'NẠP TIỀN') THEN cth.THANHTIEN ELSE 0 END), 0)
                           - ISNULL(SUM(CASE WHEN cth.LOAIMUC = N'GIẢM GIÁ' THEN cth.THANHTIEN ELSE 0 END), 0)
                       ELSE h.TONGTHANHTOAN
                   END AS TONGTHANHTOAN,
                   h.PHUONGTHUCTHANHTOAN, h.LOAIHOADON, h.TRANGTHAI,
                   k.HOTEN AS TENKHACHHANG
            FROM HOADON h
            LEFT JOIN KHACHHANG k ON h.MAKHACHHANG = k.MAKHACHHANG
            LEFT JOIN CHITIETHOADON cth ON h.MAHOADON = cth.MAHOADON
            WHERE h.NGAYLAP BETWEEN ? AND ?
                  AND h.TRANGTHAI = N'ĐÃ THANH TOÁN'
                  AND h.LOAIHOADON IN (N'MUA DỊCH VỤ', N'NẠP TIỀN')
            GROUP BY h.MAHOADON, h.MAKHACHHANG, h.MAPHIEN, h.NGAYLAP,
                     h.TONGTIENGIO, h.TONGTIENDICHVU, h.GIAMGIA, h.TONGTHANHTOAN,
                     h.PHUONGTHUCTHANHTOAN, h.LOAIHOADON, h.TRANGTHAI, k.HOTEN
            ORDER BY h.NGAYLAP DESC
        """
        return self._execute_query(query, (start_date, end_date))

    def _recharge_log_total_by_date_range(self, start_date: str, end_date: str) -> Dict[str, Any]:
        """Fallback cho dữ liệu nạp cũ đã log nhưng chưa tạo được HOADON."""
        query = """
            SELECT MANHATKY, NOIDUNG
            FROM NHATKYHETHONG
            WHERE HANHDONG = N'NẠP TIỀN'
                  AND THOIGIAN BETWEEN ? AND ?
            ORDER BY THOIGIAN DESC
        """
        rows = self._execute_query(query, (start_date, end_date))
        total = 0.0
        count = 0
        for row in rows:
            text = str(row.get("NOIDUNG") or "")
            match = re.search(r"Nạp\s+([\d.,]+)\s*(?:VNĐ|VND|đ)?", text, re.IGNORECASE)
            if not match:
                match = re.search(r"Nạp tiền:\s*([\d.,]+)\s*(?:VNĐ|VND|đ)?", text, re.IGNORECASE)
            if not match:
                continue
            try:
                total += float(match.group(1).replace(",", "").replace(".", ""))
                count += 1
            except ValueError:
                continue
        return {"SOHOADON": count, "TONGTIENNAP": total, "TONGDOANHTHU": total}

    def _with_recharge_log_fallback(
        self,
        revenue: Dict[str, Any],
        start_date: str,
        end_date: str,
    ) -> Dict[str, Any]:
        if float(revenue.get("TONGDOANHTHU") or 0) > 0 or int(revenue.get("SOHOADON") or 0) > 0:
            return revenue

        fallback = self._recharge_log_total_by_date_range(start_date, end_date)
        if fallback["TONGDOANHTHU"] <= 0:
            return revenue

        merged = dict(revenue)
        merged["SOHOADON"] = fallback["SOHOADON"]
        merged["TONGTIENNAP"] = fallback["TONGTIENNAP"]
        merged["TONGDOANHTHU"] = fallback["TONGDOANHTHU"]
        return merged
    
    def create(
        self,
        customer_id: int,
        invoice_type: str,
        session_id: int = None,
        time_charge: float = 0.0,
        service_charge: float = 0.0,
        discount: float = 0.0,
        payment_method: str = "TIỀN MẶT"
    ) -> Optional[int]:
        """
        Tạo hóa đơn mới
        Trả về ID của hóa đơn vừa tạo
        """
        total = time_charge + service_charge - discount
        
        query = """
            INSERT INTO HOADON (
                MAKHACHHANG, MAPHIEN, TONGTIENGIO, TONGTIENDICHVU, 
                GIAMGIA, TONGTHANHTOAN, PHUONGTHUCTHANHTOAN, LOAIHOADON
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            SELECT SCOPE_IDENTITY();
        """
        
        params = (
            customer_id, session_id, time_charge, service_charge,
            discount, total, payment_method, invoice_type
        )
        return self._execute_insert_with_id(query, params)
    
    def update(
        self,
        invoice_id: int,
        time_charge: float = None,
        service_charge: float = None,
        discount: float = None,
        payment_method: str = None,
        status: str = None
    ) -> bool:
        """Cập nhật hóa đơn"""
        updates = []
        params = []
        
        if time_charge is not None:
            updates.append("TONGTIENGIO = ?")
            params.append(time_charge)
        
        if service_charge is not None:
            updates.append("TONGTIENDICHVU = ?")
            params.append(service_charge)
        
        if discount is not None:
            updates.append("GIAMGIA = ?")
            params.append(discount)
        
        if payment_method is not None:
            updates.append("PHUONGTHUCTHANHTOAN = ?")
            params.append(payment_method)
        
        if status is not None:
            updates.append("TRANGTHAI = ?")
            params.append(status)
        
        if not updates:
            return False
        
        # Recalculate total
        updates.append("TONGTHANHTOAN = (TONGTIENGIO + TONGTIENDICHVU - GIAMGIA)")
        
        query = f"UPDATE HOADON SET {', '.join(updates)} WHERE MAHOADON = ?"
        params.append(invoice_id)
        
        return self._execute_non_query(query, tuple(params))
    
    def pay(self, invoice_id: int, payment_method: str = "TIỀN MẶT") -> bool:
        """Thanh toán hóa đơn"""
        return self.update(invoice_id, payment_method=payment_method, status=self.STATUS_PAID)
    
    def cancel(self, invoice_id: int) -> bool:
        """Hủy hóa đơn"""
        return self.update(invoice_id, status=self.STATUS_CANCELLED)
    
    def get_details(self, invoice_id: int) -> List[Dict[str, Any]]:
        """Lấy chi tiết hóa đơn"""
        query = """
            SELECT cth.MACHITIETHOADON, cth.MAHOADON, cth.LOAIMUC, cth.MOTA,
                   cth.SOLUONG, cth.DONGIA, cth.THANHTIEN
            FROM CHITIETHOADON cth
            WHERE cth.MAHOADON = ?
            ORDER BY cth.MACHITIETHOADON
        """
        return self._execute_query(query, (invoice_id,))
    
    def add_detail(
        self,
        invoice_id: int,
        detail_type: str,
        description: str,
        quantity: int = 1,
        unit_price: float = 0.0
    ) -> bool:
        """Thêm chi tiết hóa đơn"""
        total = quantity * unit_price
        
        query = """
            INSERT INTO CHITIETHOADON (MAHOADON, LOAIMUC, MOTA, SOLUONG, DONGIA, THANHTIEN)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        params = (invoice_id, detail_type, description, quantity, unit_price, total)
        
        if self._execute_non_query(query, params):
            # Update invoice total
            self._update_invoice_total(invoice_id)
            return True
        return False
    
    def _update_invoice_total(self, invoice_id: int) -> bool:
        """Cập nhật tổng tiền hóa đơn từ chi tiết"""
        query = """
            UPDATE HOADON
            SET TONGTHANHTOAN = (
                ISNULL((SELECT SUM(THANHTIEN) FROM CHITIETHOADON 
                        WHERE MAHOADON = ? AND LOAIMUC IN (N'TIỀN GIỜ', N'DỊCH VỤ', N'NẠP TIỀN')), 0)
                -
                ISNULL((SELECT SUM(THANHTIEN) FROM CHITIETHOADON 
                        WHERE MAHOADON = ? AND LOAIMUC = N'GIẢM GIÁ'), 0)
            )
            WHERE MAHOADON = ?
        """
        return self._execute_non_query(query, (invoice_id, invoice_id, invoice_id))
    
    def get_revenue_by_date(self, date: str) -> Dict[str, Any]:
        """Lấy doanh thu theo ngày"""
        query = self._REVENUE_TOTAL_CTE.format(
            where_clause="CAST(h.NGAYLAP AS DATE) = CAST(? AS DATE)"
        ) + """
            SELECT 
                COUNT(*) AS SOHOADON,
                SUM(CASE WHEN LOAIHOADON = N'MUA DỊCH VỤ' THEN
                    CASE WHEN DETAIL_COUNT > 0 THEN DETAIL_TIME ELSE TONGTIENGIO END
                    ELSE 0 END) AS TONGTIENGIO,
                SUM(CASE WHEN LOAIHOADON = N'MUA DỊCH VỤ' THEN
                    CASE WHEN DETAIL_COUNT > 0 THEN DETAIL_SERVICE ELSE TONGTIENDICHVU END
                    ELSE 0 END) AS TONGTIENDICHVU,
                SUM(CASE WHEN DETAIL_COUNT > 0 THEN DETAIL_DISCOUNT ELSE GIAMGIA END) AS TONGGIAMGIA,
                SUM(CASE WHEN LOAIHOADON = N'NẠP TIỀN' THEN
                    CASE WHEN DETAIL_COUNT > 0 THEN DETAIL_RECHARGE ELSE TONGTHANHTOAN END
                    ELSE 0 END) AS TONGTIENNAP,
                SUM(CASE
                    WHEN DETAIL_COUNT > 0 THEN DETAIL_TIME + DETAIL_SERVICE + DETAIL_RECHARGE - DETAIL_DISCOUNT
                    ELSE TONGTHANHTOAN
                END) AS TONGDOANHTHU
            FROM InvoiceRevenue
        """
        results = self._execute_query(query, (date,))
        if results and results[0]['TONGDOANHTHU'] is not None:
            return self._with_recharge_log_fallback(
                results[0],
                f"{date} 00:00:00" if len(str(date)) == 10 else str(date),
                f"{date} 23:59:59" if len(str(date)) == 10 else str(date),
            )
        return self._with_recharge_log_fallback({
            'SOHOADON': 0,
            'TONGTIENGIO': 0.0,
            'TONGTIENDICHVU': 0.0,
            'TONGGIAMGIA': 0.0,
            'TONGTIENNAP': 0.0,
            'TONGDOANHTHU': 0.0
        }, f"{date} 00:00:00" if len(str(date)) == 10 else str(date), f"{date} 23:59:59" if len(str(date)) == 10 else str(date))
    
    def get_revenue_by_date_range(self, start_date: str, end_date: str) -> Dict[str, Any]:
        """Lấy doanh thu trong khoảng ngày"""
        query = self._REVENUE_TOTAL_CTE.format(
            where_clause="h.NGAYLAP BETWEEN ? AND ?"
        ) + """
            SELECT 
                COUNT(*) AS SOHOADON,
                SUM(CASE WHEN LOAIHOADON = N'MUA DỊCH VỤ' THEN
                    CASE WHEN DETAIL_COUNT > 0 THEN DETAIL_TIME ELSE TONGTIENGIO END
                    ELSE 0 END) AS TONGTIENGIO,
                SUM(CASE WHEN LOAIHOADON = N'MUA DỊCH VỤ' THEN
                    CASE WHEN DETAIL_COUNT > 0 THEN DETAIL_SERVICE ELSE TONGTIENDICHVU END
                    ELSE 0 END) AS TONGTIENDICHVU,
                SUM(CASE WHEN DETAIL_COUNT > 0 THEN DETAIL_DISCOUNT ELSE GIAMGIA END) AS TONGGIAMGIA,
                SUM(CASE WHEN LOAIHOADON = N'NẠP TIỀN' THEN
                    CASE WHEN DETAIL_COUNT > 0 THEN DETAIL_RECHARGE ELSE TONGTHANHTOAN END
                    ELSE 0 END) AS TONGTIENNAP,
                SUM(CASE
                    WHEN DETAIL_COUNT > 0 THEN DETAIL_TIME + DETAIL_SERVICE + DETAIL_RECHARGE - DETAIL_DISCOUNT
                    ELSE TONGTHANHTOAN
                END) AS TONGDOANHTHU
            FROM InvoiceRevenue
        """
        results = self._execute_query(query, (start_date, end_date))
        if results and results[0]['TONGDOANHTHU'] is not None:
            return self._with_recharge_log_fallback(results[0], start_date, end_date)
        return self._with_recharge_log_fallback({
            'SOHOADON': 0,
            'TONGTIENGIO': 0.0,
            'TONGTIENDICHVU': 0.0,
            'TONGGIAMGIA': 0.0,
            'TONGTIENNAP': 0.0,
            'TONGDOANHTHU': 0.0
        }, start_date, end_date)
    
    def get_daily_revenue(self, days: int = 30) -> List[Dict[str, Any]]:
        """Lấy doanh thu theo ngày trong N ngày gần nhất"""
        query = self._REVENUE_TOTAL_CTE.format(
            where_clause="h.NGAYLAP >= DATEADD(day, -?, GETDATE())"
        ) + """
            SELECT 
                CAST(NGAYLAP AS DATE) AS NGAY,
                COUNT(*) AS SOHOADON,
                SUM(CASE
                    WHEN DETAIL_COUNT > 0 THEN DETAIL_TIME + DETAIL_SERVICE + DETAIL_RECHARGE - DETAIL_DISCOUNT
                    ELSE TONGTHANHTOAN
                END) AS DOANHTHU
            FROM InvoiceRevenue
            GROUP BY CAST(NGAYLAP AS DATE)
            ORDER BY NGAY DESC
        """
        return self._execute_query(query, (days,))
    
    def get_monthly_revenue(self, months: int = 12) -> List[Dict[str, Any]]:
        """Lấy doanh thu theo tháng trong N tháng gần nhất"""
        query = self._REVENUE_TOTAL_CTE.format(
            where_clause="h.NGAYLAP >= DATEADD(month, -?, GETDATE())"
        ) + """
            SELECT 
                YEAR(NGAYLAP) AS NAM,
                MONTH(NGAYLAP) AS THANG,
                COUNT(*) AS SOHOADON,
                SUM(CASE
                    WHEN DETAIL_COUNT > 0 THEN DETAIL_TIME + DETAIL_SERVICE + DETAIL_RECHARGE - DETAIL_DISCOUNT
                    ELSE TONGTHANHTOAN
                END) AS DOANHTHU
            FROM InvoiceRevenue
            GROUP BY YEAR(NGAYLAP), MONTH(NGAYLAP)
            ORDER BY NAM DESC, THANG DESC
        """
        return self._execute_query(query, (months,))
