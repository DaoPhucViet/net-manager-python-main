# PHASE 1: THIẾT KẾ VÀ TRIỂN KHAI CƠ SỞ DỮ LIỆU
## Phần 2: Hóa đơn, Dịch vụ, Game, Bảng giá & Khuyến mãi
### Người thực hiện: [TÊN NGƯỜI 3]

---

## MỤC LỤC

1. Giới thiệu
2. Bảng HOADON (Hóa đơn)
3. Bảng CHITIETHOADON (Chi tiết hóa đơn)
4. Bảng DICHVU (Dịch vụ)
5. Bảng DONDICHVU (Đơn dịch vụ)
6. Bảng CHITIETDONDICHVU (Chi tiết đơn dịch vụ)
7. Bảng GAME (Game)
8. Bảng MAY_GAME (Game cài trên máy)
9. Bảng BANGGIA (Bảng giá)
10. Bảng KHUYENMAI (Khuyến mãi)
11. Bảng NHATKYHETHONG (Nhật ký hệ thống)
12. Kết luận

---

## 1. GIỚI THIỆU

### 1.1. Phạm vi phần này
Phần 2 của Phase 1 tập trung vào:
- Hệ thống hóa đơn và thanh toán
- Quản lý dịch vụ (đồ ăn, nước, thẻ game)
- Quản lý game và cài đặt game trên máy
- Bảng giá và khuyến mãi
- Nhật ký hệ thống

### 1.2. Sơ đồ quan hệ tổng quan

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   HOADON    │─────│CHITIETHOADON│     │  DICHVU    │
│             │ 1,n └─────────────┘     │             │
└──────┬──────┘                        └──────┬──────┘
       │                                      │
       │ 1,n                           1,n   │
       ▼                                      ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│ DONDICHVU   │─────│CHITIETDONDV │     │   GAME     │
│             │ 1,n └─────────────┘     │             │
└──────┬──────┘                        └──────┬──────┘
       │                                      │
       │ 1,n                           1,n   │
       ▼                                      ▼
┌─────────────┐                         ┌─────────────┐
│  BANGGIA   │                         │  MAY_GAME  │
└─────────────┘                         └──────┬──────┘
       │                                      │
       │ 1,n                                 │ n,1
       ▼                                      ▼
┌─────────────┐                         ┌─────────────┐
│ KHUYENMAI   │                         │  MAYTRAM   │
└─────────────┘                         └─────────────┘
```

---

## 2. BẢNG HOADON (HÓA ĐƠN)

### 2.1. Cấu trúc bảng

```sql
CREATE TABLE HOADON (
    MAHOADON INT IDENTITY(1,1) PRIMARY KEY,
    MAKHACHHANG INT NULL,
    MAPHIEN INT NULL,
    NGAYLAP DATETIME NOT NULL DEFAULT GETDATE(),
    
    TONGTIENGIO DECIMAL(18,2) NOT NULL DEFAULT 0,
    TONGTIENDICHVU DECIMAL(18,2) NOT NULL DEFAULT 0,
    GIAMGIA DECIMAL(18,2) NOT NULL DEFAULT 0,
    TONGTHANHTOAN DECIMAL(18,2) NOT NULL DEFAULT 0,
    
    PHUONGTHUCTHANHTOAN NVARCHAR(30) NOT NULL DEFAULT N'TIỀN MẶT',
    LOAIHOADON NVARCHAR(50) NOT NULL,
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'ĐÃ THANH TOÁN'
);
```

### 2.2. Mô tả các cột

| STT | Tên cột | Kiểu dữ liệu | Mô tả | Ràng buộc |
|-----|---------|--------------|-------|-----------|
| 1 | MAHOADON | INT | Mã hóa đơn | PRIMARY KEY, IDENTITY |
| 2 | MAKHACHHANG | INT | Mã khách hàng | FK -> KHACHHANG (nullable) |
| 3 | MAPHIEN | INT | Mã phiên chơi | FK -> PHIENCHOI (nullable) |
| 4 | NGAYLAP | DATETIME | Ngày lập | NOT NULL, DEFAULT GETDATE() |
| 5 | TONGTIENGIO | DECIMAL(18,2) | Tổng tiền giờ | >= 0 |
| 6 | TONGTIENDICHVU | DECIMAL(18,2) | Tổng tiền dịch vụ | >= 0 |
| 7 | GIAMGIA | DECIMAL(18,2) | Giảm giá | >= 0 |
| 8 | TONGTHANHTOAN | DECIMAL(18,2) | Tổng thanh toán | >= 0 |
| 9 | PHUONGTHUCTT | NVARCHAR(30) | PTTT | TIỀN MẶT/CHUYỂN KHOẢN/VÍ/SDTK |
| 10 | LOAIHOADON | NVARCHAR(50) | Loại hóa đơn | THANH TOÁN PHIÊN/NẠP TIỀN/MUA DV |
| 11 | TRANGTHAI | NVARCHAR(30) | Trạng thái | CHƯA/ĐÃ THANH TOÁN/ĐÃ HỦY |

### 2.3. Các ràng buộc

```sql
-- Ràng buộc loại hóa đơn
CONSTRAINT CK_HOADON_LOAI 
    CHECK (LOAIHOADON IN (N'THANH TOÁN PHIÊN CHƠI', N'NẠP TIỀN', N'MUA DỊCH VỤ'))

-- Ràng buộc phương thức thanh toán
CONSTRAINT CK_HOADON_PHUONGTHUC 
    CHECK (PHUONGTHUCTHANHTOAN IN (N'TIỀN MẶT', N'CHUYỂN KHOẢN', N'VÍ ĐIỆN TỬ', N'SỐ DƯ TÀI KHOẢN'))

-- Ràng buộc trạng thái
CONSTRAINT CK_HOADON_TRANGTHAI 
    CHECK (TRANGTHAI IN (N'CHƯA THANH TOÁN', N'ĐÃ THANH TOÁN', N'ĐÃ HỦY'))

-- Index
CREATE INDEX IX_HOADON_NGAYLAP ON HOADON(NGAYLAP);
CREATE INDEX IX_HOADON_MAKHACHHANG ON HOADON(MAKHACHHANG);
```

### 2.4. Mô hình Python

```python
# shared/models/invoice.py
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List
from decimal import Decimal

@dataclass
class Invoice:
    mahoadon: int
    makhachhang: Optional[int]
    maphien: Optional[int]
    ngaylap: datetime
    tongtiengio: float
    tongtiendichvu: float
    giamgia: float
    tongthanhtoan: float
    phuongthucthanhtoan: str
    loaihoadon: str
    trangthai: str
    
    @property
    def total(self) -> float:
        return self.tongtiengio + self.tongtiendichvu - self.giamgia
    
    @property
    def is_paid(self) -> bool:
        return self.trangthai == 'ĐÃ THANH TOÁN'
    
    @property
    def is_session_bill(self) -> bool:
        return self.loaihoadon == 'THANH TOÁN PHIÊN CHƠI'
    
    class InvoiceType:
        SESSION = 'THANH TOÁN PHIÊN CHƠI'
        RECHARGE = 'NẠP TIỀN'
        SERVICE = 'MUA DỊCH VỤ'
    
    class PaymentMethod:
        CASH = 'TIỀN MẶT'
        BANK = 'CHUYỂN KHOẢN'
        E_WALLET = 'VÍ ĐIỆN TỬ'
        BALANCE = 'SỐ DƯ TÀI KHOẢN'
    
    class Status:
        UNPAID = 'CHƯA THANH TOÁN'
        PAID = 'ĐÃ THANH TOÁN'
        CANCELLED = 'ĐÃ HỦY'
```

### 2.5. Repository

```python
# server/app/repositories/invoice_repository.py
from typing import List, Optional
from datetime import datetime
from server.database.db import Database
from shared.models.invoice import Invoice

class InvoiceRepository:
    def __init__(self):
        self.db = Database()
    
    def get_all(self) -> List[Invoice]:
        query = """
            SELECT MAHOADON, MAKHACHHANG, MAPHIEN, NGAYLAP,
                   TONGTIENGIO, TONGTIENDICHVU, GIAMGIA, TONGTHANHTOAN,
                   PHUONGTHUCTHANHTOAN, LOAIHOADON, TRANGTHAI
            FROM HOADON
            ORDER BY NGAYLAP DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return self._map_rows_to_invoices(cursor.fetchall())
    
    def get_by_id(self, mahoadon: int) -> Optional[Invoice]:
        query = """
            SELECT MAHOADON, MAKHACHHANG, MAPHIEN, NGAYLAP,
                   TONGTIENGIO, TONGTIENDICHVU, GIAMGIA, TONGTHANHTOAN,
                   PHUONGTHUCTHANHTOAN, LOAIHOADON, TRANGTHAI
            FROM HOADON
            WHERE MAHOADON = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (mahoadon,))
        row = cursor.fetchone()
        if row:
            return self._map_row_to_invoice(row)
        return None
    
    def get_by_customer(self, makhachhang: int) -> List[Invoice]:
        query = """
            SELECT MAHOADON, MAKHACHHANG, MAPHIEN, NGAYLAP,
                   TONGTIENGIO, TONGTIENDICHVU, GIAMGIA, TONGTHANHTOAN,
                   PHUONGTHUCTHANHTOAN, LOAIHOADON, TRANGTHAI
            FROM HOADON
            WHERE MAKHACHHANG = ?
            ORDER BY NGAYLAP DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (makhachhang,))
        return self._map_rows_to_invoices(cursor.fetchall())
    
    def get_unpaid(self) -> List[Invoice]:
        query = """
            SELECT MAHOADON, MAKHACHHANG, MAPHIEN, NGAYLAP,
                   TONGTIENGIO, TONGTIENDICHVU, GIAMGIA, TONGTHANHTOAN,
                   PHUONGTHUCTHANHTOAN, LOAIHOADON, TRANGTHAI
            FROM HOADON
            WHERE TRANGTHAI = N'CHƯA THANH TOÁN'
            ORDER BY NGAYLAP ASC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return self._map_rows_to_invoices(cursor.fetchall())
    
    def get_by_date_range(self, start_date: datetime, end_date: datetime) -> List[Invoice]:
        query = """
            SELECT MAHOADON, MAKHACHHANG, MAPHIEN, NGAYLAP,
                   TONGTIENGIO, TONGTIENDICHVU, GIAMGIA, TONGTHANHTOAN,
                   PHUONGTHUCTHANHTOAN, LOAIHOADON, TRANGTHAI
            FROM HOADON
            WHERE NGAYLAP BETWEEN ? AND ?
            ORDER BY NGAYLAP DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (start_date, end_date))
        return self._map_rows_to_invoices(cursor.fetchall())
    
    def create(self, invoice: Invoice) -> int:
        query = """
            INSERT INTO HOADON 
            (MAKHACHHANG, MAPHIEN, NGAYLAP, TONGTIENGIO, TONGTIENDICHVU,
             GIAMGIA, TONGTHANHTOAN, PHUONGTHUCTHANHTOAN, LOAIHOADON, TRANGTHAI)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (
            invoice.makhachhang,
            invoice.maphien,
            invoice.ngaylap,
            invoice.tongtiengio,
            invoice.tongtiendichvu,
            invoice.giamgia,
            invoice.tongthanhtoan,
            invoice.phuongthucthanhtoan,
            invoice.loaihoadon,
            invoice.trangthai
        ))
        self.db.connect().commit()
        
        cursor.execute("SELECT @@IDENTITY")
        return cursor.fetchone()[0]
    
    def pay(self, mahoadon: int, phuongthucthanhtoan: str) -> bool:
        query = """
            UPDATE HOADON
            SET TRANGTHAI = N'ĐÃ THANH TOÁN',
                PHUONGTHUCTHANHTOAN = ?
            WHERE MAHOADON = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (phuongthucthanhtoan, mahoadon))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def cancel(self, mahoadon: int) -> bool:
        query = """
            UPDATE HOADON
            SET TRANGTHAI = N'ĐÃ HỦY'
            WHERE MAHOADON = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (mahoadon,))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def get_daily_revenue(self, date: datetime) -> float:
        query = """
            SELECT ISNULL(SUM(TONGTHANHTOAN), 0)
            FROM HOADON
            WHERE CAST(NGAYLAP AS DATE) = CAST(? AS DATE)
            AND TRANGTHAI = N'ĐÃ THANH TOÁN'
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (date,))
        return float(cursor.fetchone()[0])
    
    def get_monthly_revenue(self, year: int, month: int) -> float:
        query = """
            SELECT ISNULL(SUM(TONGTHANHTOAN), 0)
            FROM HOADON
            WHERE YEAR(NGAYLAP) = ? AND MONTH(NGAYLAP) = ?
            AND TRANGTHAI = N'ĐÃ THANH TOÁN'
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (year, month))
        return float(cursor.fetchone()[0])
    
    def _map_rows_to_invoices(self, rows) -> List[Invoice]:
        return [self._map_row_to_invoice(row) for row in rows]
    
    def _map_row_to_invoice(self, row) -> Invoice:
        return Invoice(
            mahoadon=row.MAHOADON,
            makhachhang=row.MAKHACHHANG,
            maphien=row.MAPHIEN,
            ngaylap=row.NGAYLAP,
            tongtiengio=float(row.TONGTIENGIO),
            tongtiendichvu=float(row.TONGTIENDICHVU),
            giamgia=float(row.GIAMGIA),
            tongthanhtoan=float(row.TONGTHANHTOAN),
            phuongthucthanhtoan=row.PHUONGTHUCTHANHTOAN,
            loaihoadon=row.LOAIHOADON,
            trangthai=row.TRANGTHAI
        )
```

---

## 3. BẢNG CHITIETHOADON (CHI TIẾT HÓA ĐƠN)

### 3.1. Cấu trúc bảng

```sql
CREATE TABLE CHITIETHOADON (
    MACHITIETHOADON INT IDENTITY(1,1) PRIMARY KEY,
    MAHOADON INT NOT NULL,
    LOAIMUC NVARCHAR(50) NOT NULL,
    MOTA NVARCHAR(255),
    SOLUONG INT NOT NULL DEFAULT 1,
    DONGIA DECIMAL(18,2) NOT NULL DEFAULT 0,
    THANHTIEN DECIMAL(18,2) NOT NULL DEFAULT 0,

    CONSTRAINT FK_CHITIETHOADON_HOADON 
        FOREIGN KEY (MAHOADON) REFERENCES HOADON(MAHOADON),

    CONSTRAINT CK_CHITIETHOADON_LOAIMUC 
        CHECK (LOAIMUC IN (N'TIỀN GIỜ', N'DỊCH VỤ', N'GIẢM GIÁ', N'NẠP TIỀN', N'PHỤ THU')),

    CONSTRAINT CK_CHITIETHOADON_TIEN 
        CHECK (SOLUONG > 0 AND DONGIA >= 0 AND THANHTIEN >= 0)
);
```

### 3.2. Mô tả các cột

| STT | Tên cột | Kiểu dữ liệu | Mô tả | Ràng buộc |
|-----|---------|--------------|-------|-----------|
| 1 | MACHITIETHOADON | INT | Mã chi tiết | PRIMARY KEY, IDENTITY |
| 2 | MAHOADON | INT | Mã hóa đơn | FK -> HOADON |
| 3 | LOAIMUC | NVARCHAR(50) | Loại mục | TIỀN GIỜ/DỊCH VỤ/GIẢM GIÁ/NẠP TIỀN/PHỤ THU |
| 4 | MOTA | NVARCHAR(255) | Mô tả | NULL |
| 5 | SOLUONG | INT | Số lượng | > 0 |
| 6 | DONGIA | DECIMAL(18,2) | Đơn giá | >= 0 |
| 7 | THANHTIEN | DECIMAL(18,2) | Thành tiền | >= 0 |

---

## 4. BẢNG DICHVU (DỊCH VỤ)

### 4.1. Cấu trúc bảng

```sql
CREATE TABLE DICHVU (
    MADICHVU INT IDENTITY(1,1) PRIMARY KEY,
    TENDICHVU NVARCHAR(100) NOT NULL,
    LOAIDICHVU NVARCHAR(50) NOT NULL,
    DONGIA DECIMAL(18,2) NOT NULL,
    SOLUONGTON INT NOT NULL DEFAULT 0,
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'ĐANG BÁN',

    CONSTRAINT CK_DICHVU_LOAI 
        CHECK (LOAIDICHVU IN (N'ĐỒ ĂN', N'NƯỚC UỐNG', N'THẺ GAME', N'KHÁC')),

    CONSTRAINT CK_DICHVU_TRANGTHAI 
        CHECK (TRANGTHAI IN (N'ĐANG BÁN', N'NGỪNG BÁN')),

    CONSTRAINT CK_DICHVU_TIENTON 
        CHECK (DONGIA >= 0 AND SOLUONGTON >= 0)
);
```

### 4.2. Mô tả các cột

| STT | Tên cột | Kiểu dữ liệu | Mô tả | Ràng buộc |
|-----|---------|--------------|-------|-----------|
| 1 | MADICHVU | INT | Mã dịch vụ | PRIMARY KEY, IDENTITY |
| 2 | TENDICHVU | NVARCHAR(100) | Tên dịch vụ | NOT NULL |
| 3 | LOAIDICHVU | NVARCHAR(50) | Loại dịch vụ | ĐỒ ĂN/NƯỚC UỐNG/THẺ GAME/KHÁC |
| 4 | DONGIA | DECIMAL(18,2) | Đơn giá | >= 0 |
| 5 | SOLUONGTON | INT | Số lượng tồn | >= 0 |
| 6 | TRANGTHAI | NVARCHAR(30) | Trạng thái | ĐANG BÁN/NGỪNG BÁN |

### 4.3. Mô hình Python

```python
# shared/models/service.py
from dataclasses import dataclass
from typing import Optional

@dataclass
class Service:
    madichvu: int
    tendichvu: str
    loaidichvu: str
    dongia: float
    soluongton: int
    trangthai: str
    
    @property
    def is_available(self) -> bool:
        return self.trangthai == 'ĐANG BÁN' and self.soluongton > 0
    
    @property
    def is_food(self) -> bool:
        return self.loaidichvu == 'ĐỒ ĂN'
    
    @property
    def is_drink(self) -> bool:
        return self.loaidichvu == 'NƯỚC UỐNG'
    
    @property
    def is_game_card(self) -> bool:
        return self.loaidichvu == 'THẺ GAME'
    
    class ServiceType:
        FOOD = 'ĐỒ ĂN'
        DRINK = 'NƯỚC UỐNG'
        GAME_CARD = 'THẺ GAME'
        OTHER = 'KHÁC'
    
    class Status:
        AVAILABLE = 'ĐANG BÁN'
        UNAVAILABLE = 'NGỪNG BÁN'
```

### 4.4. Repository

```python
# server/app/repositories/service_repository.py
from typing import List, Optional
from server.database.db import Database
from shared.models.service import Service

class ServiceRepository:
    def __init__(self):
        self.db = Database()
    
    def get_all(self) -> List[Service]:
        query = """
            SELECT MADICHVU, TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON, TRANGTHAI
            FROM DICHVU
            ORDER BY LOAIDICHVU, TENDICHVU
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return self._map_rows_to_services(cursor.fetchall())
    
    def get_available(self) -> List[Service]:
        query = """
            SELECT MADICHVU, TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON, TRANGTHAI
            FROM DICHVU
            WHERE TRANGTHAI = N'ĐANG BÁN' AND SOLUONGTON > 0
            ORDER BY LOAIDICHVU, TENDICHVU
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return self._map_rows_to_services(cursor.fetchall())
    
    def get_by_type(self, loaidichvu: str) -> List[Service]:
        query = """
            SELECT MADICHVU, TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON, TRANGTHAI
            FROM DICHVU
            WHERE LOAIDICHVU = ?
            ORDER BY TENDICHVU
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (loaidichvu,))
        return self._map_rows_to_services(cursor.fetchall())
    
    def get_by_id(self, madichvu: int) -> Optional[Service]:
        query = """
            SELECT MADICHVU, TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON, TRANGTHAI
            FROM DICHVU
            WHERE MADICHVU = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (madichvu,))
        row = cursor.fetchone()
        if row:
            return self._map_row_to_service(row)
        return None
    
    def create(self, service: Service) -> int:
        query = """
            INSERT INTO DICHVU (TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON, TRANGTHAI)
            VALUES (?, ?, ?, ?, ?)
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (
            service.tendichvu,
            service.loaidichvu,
            service.dongia,
            service.soluongton,
            service.trangthai
        ))
        self.db.connect().commit()
        
        cursor.execute("SELECT @@IDENTITY")
        return cursor.fetchone()[0]
    
    def update_stock(self, madichvu: int, soluong: int) -> bool:
        query = """
            UPDATE DICHVU
            SET SOLUONGTON = SOLUONGTON + ?
            WHERE MADICHVU = ? AND SOLUONGTON + ? >= 0
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (soluong, madichvu, soluong))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def set_available(self, madichvu: int) -> bool:
        query = "UPDATE DICHVU SET TRANGTHAI = N'ĐANG BÁN' WHERE MADICHVU = ?"
        cursor = self.db.connect().cursor()
        cursor.execute(query, (madichvu,))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def set_unavailable(self, madichvu: int) -> bool:
        query = "UPDATE DICHVU SET TRANGTHAI = N'NGỪNG BÁN' WHERE MADICHVU = ?"
        cursor = self.db.connect().cursor()
        cursor.execute(query, (madichvu,))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def _map_rows_to_services(self, rows) -> List[Service]:
        return [self._map_row_to_service(row) for row in rows]
    
    def _map_row_to_service(self, row) -> Service:
        return Service(
            madichvu=row.MADICHVU,
            tendichvu=row.TENDICHVU,
            loaidichvu=row.LOAIDICHVU,
            dongia=float(row.DONGIA),
            soluongton=row.SOLUONGTON,
            trangthai=row.TRANGTHAI
        )
```

### 4.5. Ví dụ dữ liệu

| MADV | TENDICHVU | LOAI | DONGIA | TON | TRANGTHAI |
|------|-----------|------|--------|-----|-----------|
| 1 | Mì tôm | ĐỒ ĂN | 15000 | 50 | ĐANG BÁN |
| 2 | Coca Cola | NƯỚC UỐNG | 10000 | 100 | ĐANG BÁN |
| 3 | Thẻ Garena 50K | THẺ GAME | 50000 | 20 | ĐANG BÁN |
| 4 | Pepsi | NƯỚC UỐNG | 8000 | 0 | NGỪNG BÁN |

---

## 5. BẢNG DONDICHVU (ĐƠN DỊCH VỤ)

### 5.1. Cấu trúc bảng

```sql
CREATE TABLE DONDICHVU (
    MADONDICHVU INT IDENTITY(1,1) PRIMARY KEY,
    MAKHACHHANG INT NULL,
    MAPHIEN INT NULL,
    MAMAY INT NULL,
    THOIGIANGOI DATETIME NOT NULL DEFAULT GETDATE(),
    TONGTIEN DECIMAL(18,2) NOT NULL DEFAULT 0,
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'ĐÃ GỌI',

    CONSTRAINT FK_DONDICHVU_KHACHHANG 
        FOREIGN KEY (MAKHACHHANG) REFERENCES KHACHHANG(MAKHACHHANG),

    CONSTRAINT FK_DONDICHVU_PHIENCHOI 
        FOREIGN KEY (MAPHIEN) REFERENCES PHIENCHOI(MAPHIEN),

    CONSTRAINT FK_DONDICHVU_MAYTRAM 
        FOREIGN KEY (MAMAY) REFERENCES MAYTRAM(MAMAY),

    CONSTRAINT CK_DONDICHVU_TRANGTHAI 
        CHECK (TRANGTHAI IN (N'ĐÃ GỌI', N'ĐÃ GIAO', N'ĐÃ THANH TOÁN', N'ĐÃ HỦY')),

    CONSTRAINT CK_DONDICHVU_TONGTIEN 
        CHECK (TONGTIEN >= 0)
);
```

### 5.2. Mô tả các cột

| STT | Tên cột | Kiểu dữ liệu | Mô tả | Ràng buộc |
|-----|---------|--------------|-------|-----------|
| 1 | MADONDICHVU | INT | Mã đơn | PRIMARY KEY, IDENTITY |
| 2 | MAKHACHHANG | INT | Mã khách | FK -> KHACHHANG (nullable) |
| 3 | MAPHIEN | INT | Mã phiên | FK -> PHIENCHOI (nullable) |
| 4 | MAMAY | INT | Mã máy | FK -> MAYTRAM (nullable) |
| 5 | THOIGIANGOI | DATETIME | Thời gian gọi | NOT NULL |
| 6 | TONGTIEN | DECIMAL(18,2) | Tổng tiền | >= 0 |
| 7 | TRANGTHAI | NVARCHAR(30) | Trạng thái | ĐÃ GỌI/ĐÃ GIAO/ĐÃ THANH TOÁN/ĐÃ HỦY |

### 5.3. Repository

```python
# server/app/repositories/service_order_repository.py
from typing import List, Optional
from datetime import datetime
from server.database.db import Database

class ServiceOrderRepository:
    def __init__(self):
        self.db = Database()
    
    def get_all(self) -> List:
        query = """
            SELECT MADONDICHVU, MAKHACHHANG, MAPHIEN, MAMAY,
                   THOIGIANGOI, TONGTIEN, TRANGTHAI
            FROM DONDICHVU
            ORDER BY THOIGIANGOI DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return cursor.fetchall()
    
    def get_by_session(self, maphien: int) -> List:
        query = """
            SELECT MADONDICHVU, MAKHACHHANG, MAPHIEN, MAMAY,
                   THOIGIANGOI, TONGTIEN, TRANGTHAI
            FROM DONDICHVU
            WHERE MAPHIEN = ?
            ORDER BY THOIGIANGOI DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (maphien,))
        return cursor.fetchall()
    
    def get_pending(self) -> List:
        query = """
            SELECT MADONDICHVU, MAKHACHHANG, MAPHIEN, MAMAY,
                   THOIGIANGOI, TONGTIEN, TRANGTHAI
            FROM DONDICHVU
            WHERE TRANGTHAI IN (N'ĐÃ GỌI', N'ĐÃ GIAO')
            ORDER BY THOIGIANGOI ASC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return cursor.fetchall()
    
    def create(self, makhachhang: int, maphien: int, mamay: int) -> int:
        query = """
            INSERT INTO DONDICHVU (MAKHACHHANG, MAPHIEN, MAMAY, THOIGIANGOI, TRANGTHAI)
            VALUES (?, ?, ?, ?, N'ĐÃ GỌI')
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (makhachhang, maphien, mamay, datetime.now()))
        self.db.connect().commit()
        
        cursor.execute("SELECT @@IDENTITY")
        return cursor.fetchone()[0]
    
    def update_status(self, madondichvu: int, trangthai: str) -> bool:
        query = "UPDATE DONDICHVU SET TRANGTHAI = ? WHERE MADONDICHVU = ?"
        cursor = self.db.connect().cursor()
        cursor.execute(query, (trangthai, madondichvu))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def mark_delivered(self, madondichvu: int) -> bool:
        return self.update_status(madondichvu, 'ĐÃ GIAO')
    
    def mark_paid(self, madondichvu: int) -> bool:
        return self.update_status(madondichvu, 'ĐÃ THANH TOÁN')
    
    def cancel(self, madondichvu: int) -> bool:
        return self.update_status(madondichvu, 'ĐÃ HỦY')
```

---

## 6. BẢNG CHITIETDONDICHVU (CHI TIẾT ĐƠN DỊCH VỤ)

### 6.1. Cấu trúc bảng

```sql
CREATE TABLE CHITIETDONDICHVU (
    MACHITIETDONDICHVU INT IDENTITY(1,1) PRIMARY KEY,
    MADONDICHVU INT NOT NULL,
    MADICHVU INT NOT NULL,
    SOLUONG INT NOT NULL,
    DONGIA DECIMAL(18,2) NOT NULL,
    THANHTIEN DECIMAL(18,2) NOT NULL,

    CONSTRAINT FK_CHITIETDONDICHVU_DONDICHVU 
        FOREIGN KEY (MADONDICHVU) REFERENCES DONDICHVU(MADONDICHVU),

    CONSTRAINT FK_CHITIETDONDICHVU_DICHVU 
        FOREIGN KEY (MADICHVU) REFERENCES DICHVU(MADICHVU),

    CONSTRAINT CK_CHITIETDONDICHVU_TIEN 
        CHECK (SOLUONG > 0 AND DONGIA >= 0 AND THANHTIEN >= 0)
);
```

---

## 7. BẢNG GAME (GAME)

### 7.1. Cấu trúc bảng

```sql
CREATE TABLE GAME (
    MAGAME INT IDENTITY(1,1) PRIMARY KEY,
    TENGAME NVARCHAR(100) NOT NULL,
    THELOAI NVARCHAR(50),
    NHAPHATHANH NVARCHAR(100),
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'HOẠT ĐỘNG',

    CONSTRAINT CK_GAME_TRANGTHAI 
        CHECK (TRANGTHAI IN (N'HOẠT ĐỘNG', N'NGỪNG SỬ DỤNG'))
);
```

### 7.2. Mô hình Python

```python
# shared/models/game.py
from dataclasses import dataclass
from typing import Optional, List

@dataclass
class Game:
    magame: int
    tengame: str
    theloai: Optional[str]
    nhaphathanh: Optional[str]
    trangthai: str
    
    @property
    def is_active(self) -> bool:
        return self.trangthai == 'HOẠT ĐỘNG'
    
    class Status:
        ACTIVE = 'HOẠT ĐỘNG'
        INACTIVE = 'NGỪNG SỬ DỤNG'
```

### 7.3. Repository

```python
# server/app/repositories/game_repository.py
from typing import List, Optional
from server.database.db import Database
from shared.models.game import Game

class GameRepository:
    def __init__(self):
        self.db = Database()
    
    def get_all(self) -> List[Game]:
        query = """
            SELECT MAGAME, TENGAME, THELOAI, NHAPHATHANH, TRANGTHAI
            FROM GAME
            ORDER BY TENGAME
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return self._map_rows_to_games(cursor.fetchall())
    
    def get_active(self) -> List[Game]:
        query = """
            SELECT MAGAME, TENGAME, THELOAI, NHAPHATHANH, TRANGTHAI
            FROM GAME
            WHERE TRANGTHAI = N'HOẠT ĐỘNG'
            ORDER BY TENGAME
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return self._map_rows_to_games(cursor.fetchall())
    
    def get_by_id(self, magame: int) -> Optional[Game]:
        query = """
            SELECT MAGAME, TENGAME, THELOAI, NHAPHATHANH, TRANGTHAI
            FROM GAME
            WHERE MAGAME = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (magame,))
        row = cursor.fetchone()
        if row:
            return self._map_row_to_game(row)
        return None
    
    def create(self, game: Game) -> int:
        query = """
            INSERT INTO GAME (TENGAME, THELOAI, NHAPHATHANH, TRANGTHAI)
            VALUES (?, ?, ?, ?)
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (
            game.tengame,
            game.theloai,
            game.nhaphathanh,
            game.trangthai
        ))
        self.db.connect().commit()
        
        cursor.execute("SELECT @@IDENTITY")
        return cursor.fetchone()[0]
    
    def activate(self, magame: int) -> bool:
        query = "UPDATE GAME SET TRANGTHAI = N'HOẠT ĐỘNG' WHERE MAGAME = ?"
        cursor = self.db.connect().cursor()
        cursor.execute(query, (magame,))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def deactivate(self, magame: int) -> bool:
        query = "UPDATE GAME SET TRANGTHAI = N'NGỪNG SỬ DỤNG' WHERE MAGAME = ?"
        cursor = self.db.connect().cursor()
        cursor.execute(query, (magame,))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def _map_rows_to_games(self, rows) -> List[Game]:
        return [self._map_row_to_game(row) for row in rows]
    
    def _map_row_to_game(self, row) -> Game:
        return Game(
            magame=row.MAGAME,
            tengame=row.TENGAME,
            theloai=row.THELOAI,
            nhaphathanh=row.NHAPHATHANH,
            trangthai=row.TRANGTHAI
        )
```

---

## 8. BẢNG MAY_GAME (GAME CÀI TRÊN MÁY)

### 8.1. Cấu trúc bảng

```sql
CREATE TABLE MAY_GAME (
    MAMAY INT NOT NULL,
    MAGAME INT NOT NULL,
    TRANGTHAICAIDAT NVARCHAR(30) NOT NULL DEFAULT N'ĐÃ CÀI',
    NGAYCAIDAT DATETIME NOT NULL DEFAULT GETDATE(),
    GHICHU NVARCHAR(255),

    CONSTRAINT PK_MAY_GAME PRIMARY KEY (MAMAY, MAGAME),

    CONSTRAINT FK_MAYGAME_MAYTRAM 
        FOREIGN KEY (MAMAY) REFERENCES MAYTRAM(MAMAY),

    CONSTRAINT FK_MAYGAME_GAME 
        FOREIGN KEY (MAGAME) REFERENCES GAME(MAGAME),

    CONSTRAINT CK_MAYGAME_TRANGTHAI 
        CHECK (TRANGTHAICAIDAT IN (N'ĐÃ CÀI', N'LỖI', N'ĐANG CẬP NHẬT', N'ĐÃ GỠ'))
);
```

---

## 9. BẢNG BANGGIA (BẢNG GIÁ)

### 9.1. Cấu trúc bảng

```sql
CREATE TABLE BANGGIA (
    MABANGGIA INT IDENTITY(1,1) PRIMARY KEY,
    LOAIMAY NVARCHAR(20) NOT NULL,
    LOAINGAY NVARCHAR(30) NOT NULL DEFAULT N'TẤT CẢ',
    GIOBATDAU TIME NOT NULL,
    GIOKETTHUC TIME NOT NULL,
    DONGIAGIO DECIMAL(18,2) NOT NULL,
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'ÁP DỤNG',

    CONSTRAINT CK_BANGGIA_LOAIMAY 
        CHECK (LOAIMAY IN (N'THƯỜNG', N'VIP')),

    CONSTRAINT CK_BANGGIA_LOAINGAY 
        CHECK (LOAINGAY IN (N'TẤT CẢ', N'NGÀY THƯỜNG', N'CUỐI TUẦN')),

    CONSTRAINT CK_BANGGIA_TRANGTHAI 
        CHECK (TRANGTHAI IN (N'ÁP DỤNG', N'NGỪNG ÁP DỤNG')),

    CONSTRAINT CK_BANGGIA_DONGIA 
        CHECK (DONGIAGIO >= 0)
);
```

### 9.2. Mô hình Python

```python
# shared/models/price.py
from dataclasses import dataclass
from datetime import time, datetime
from typing import Optional

@dataclass
class Price:
    mabanggia: int
    loaimay: str
    loainguay: str
   giobatdau: time
    gioketthuc: time
    dongiagio: float
    trangthai: str
    
    @property
    def is_active(self) -> bool:
        return self.trangthai == 'ÁP DỤNG'
    
    def is_valid_at(self, check_time: time) -> bool:
        return self.giobatdau <= check_time <= self.gioketthuc
    
    class ComputerType:
        THUONG = 'THƯỜNG'
        VIP = 'VIP'
    
    class DayType:
        ALL = 'TẤT CẢ'
        WEEKDAY = 'NGÀY THƯỜNG'
        WEEKEND = 'CUỐI TUẦN'
    
    class Status:
        ACTIVE = 'ÁP DỤNG'
        INACTIVE = 'NGỪNG ÁP DỤNG'
```

### 9.3. Repository

```python
# server/app/repositories/price_repository.py
from typing import List, Optional
from datetime import time
from server.database.db import Database
from shared.models.price import Price

class PriceRepository:
    def __init__(self):
        self.db = Database()
    
    def get_all(self) -> List[Price]:
        query = """
            SELECT MABANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC, DONGIAGIO, TRANGTHAI
            FROM BANGGIA
            ORDER BY LOAIMAY, LOAINGAY, GIOBATDAU
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return self._map_rows_to_prices(cursor.fetchall())
    
    def get_active(self) -> List[Price]:
        query = """
            SELECT MABANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC, DONGIAGIO, TRANGTHAI
            FROM BANGGIA
            WHERE TRANGTHAI = N'ÁP DỤNG'
            ORDER BY LOAIMAY, LOAINGAY, GIOBATDAU
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return self._map_rows_to_prices(cursor.fetchall())
    
    def get_current_price(self, loaimay: str) -> Optional[Price]:
        query = """
            SELECT MABANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC, DONGIAGIO, TRANGTHAI
            FROM BANGGIA
            WHERE LOAIMAY = ?
            AND TRANGTHAI = N'ÁP DỤNG'
            AND GIOBATDAU <= CONVERT(TIME, GETDATE())
            AND GIOKETTHUC >= CONVERT(TIME, GETDATE())
            ORDER BY 
                CASE WHEN LOAINGAY = 'TẤT CẢ' THEN 1 ELSE 0 END,
                CASE WHEN LOAINGAY = 'NGÀY THƯỜNG' AND DATEPART(WEEKDAY, GETDATE()) NOT IN (1,7) THEN 1
                     WHEN LOAINGAY = 'CUỐI TUẦN' AND DATEPART(WEEKDAY, GETDATE()) IN (1,7) THEN 1
                     ELSE 0 END
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (loaimay,))
        row = cursor.fetchone()
        if row:
            return self._map_row_to_price(row)
        return None
    
    def _map_rows_to_prices(self, rows) -> List[Price]:
        return [self._map_row_to_price(row) for row in rows]
    
    def _map_row_to_price(self, row) -> Price:
        return Price(
            mabanggia=row.MABANGGIA,
            loaimay=row.LOAIMAY,
            loainguay=row.LOAINGAY,
            giobatdau=row.GIOBATDAU,
            gioketthuc=row.GIOKETTHUC,
            dongiagio=float(row.DONGIAGIO),
            trangthai=row.TRANGTHAI
        )
```

---

## 10. BẢNG KHUYENMAI (KHUYẾN MÃI)

### 10.1. Cấu trúc bảng

```sql
CREATE TABLE KHUYENMAI (
    MAKHUYENMAI INT IDENTITY(1,1) PRIMARY KEY,
    TENKHUYENMAI NVARCHAR(100) NOT NULL,
    LOAIKHUYENMAI NVARCHAR(30) NOT NULL,
    GIATRIGIAM DECIMAL(18,2) NOT NULL,
    NGAYBATDAU DATETIME NOT NULL,
    NGAYKETTHUC DATETIME NOT NULL,
    DIEUKIENAPDUNG NVARCHAR(255),
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'ÁP DỤNG',

    CONSTRAINT CK_KHUYENMAI_LOAI 
        CHECK (LOAIKHUYENMAI IN (N'PHẦN TRĂM', N'SỐ TIỀN')),

    CONSTRAINT CK_KHUYENMAI_TRANGTHAI 
        CHECK (TRANGTHAI IN (N'ÁP DỤNG', N'HẾT HẠN', N'NGỪNG ÁP DỤNG')),

    CONSTRAINT CK_KHUYENMAI_NGAY 
        CHECK (NGAYKETTHUC >= NGAYBATDAU),

    CONSTRAINT CK_KHUYENMAI_GIATRI 
        CHECK (GIATRIGIAM >= 0)
);
```

### 10.2. Mô hình Python

```python
# shared/models/promotion.py
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

@dataclass
class Promotion:
    makhuyenmai: int
    tenkhuyenmai: str
    loaikhuyenmai: str
    giatrigiam: float
    ngaybatdau: datetime
    ngayketthuc: datetime
    dieukienapdung: Optional[str]
    trangthai: str
    
    @property
    def is_active(self) -> bool:
        now = datetime.now()
        return self.trangthai == 'ÁP DỤNG' and self.ngaybatdau <= now <= self.ngayketthuc
    
    @property
    def is_percentage(self) -> bool:
        return self.loaikhuyenmai == 'PHẦN TRĂM'
    
    @property
    def is_fixed_amount(self) -> bool:
        return self.loaikhuyenmai == 'SỐ TIỀN'
    
    def calculate_discount(self, amount: float) -> float:
        if self.is_percentage:
            return round(amount * self.giatrigiam / 100, 2)
        else:
            return min(self.giatrigiam, amount)
    
    class PromotionType:
        PERCENTAGE = 'PHẦN TRĂM'
        FIXED = 'SỐ TIỀN'
    
    class Status:
        ACTIVE = 'ÁP DỤNG'
        EXPIRED = 'HẾT HẠN'
        INACTIVE = 'NGỪNG ÁP DỤNG'
```

### 10.3. Repository

```python
# server/app/repositories/promotion_repository.py
from typing import List, Optional
from datetime import datetime
from server.database.db import Database
from shared.models.promotion import Promotion

class PromotionRepository:
    def __init__(self):
        self.db = Database()
    
    def get_all(self) -> List[Promotion]:
        query = """
            SELECT MAKHUYENMAI, TENKHUYENMAI, LOAIKHUYENMAI, GIATRIGIAM,
                   NGAYBATDAU, NGAYKETTHUC, DIEUKIENAPDUNG, TRANGTHAI
            FROM KHUYENMAI
            ORDER BY NGAYBATDAU DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return self._map_rows_to_promotions(cursor.fetchall())
    
    def get_valid(self) -> List[Promotion]:
        query = """
            SELECT MAKHUYENMAI, TENKHUYENMAI, LOAIKHUYENMAI, GIATRIGIAM,
                   NGAYBATDAU, NGAYKETTHUC, DIEUKIENAPDUNG, TRANGTHAI
            FROM KHUYENMAI
            WHERE TRANGTHAI = N'ÁP DỤNG'
            AND NGAYBATDAU <= GETDATE()
            AND NGAYKETTHUC >= GETDATE()
            ORDER BY GIATRIGIAM DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return self._map_rows_to_promotions(cursor.fetchall())
    
    def get_best_promotion(self, amount: float) -> Optional[Promotion]:
        valid_promotions = self.get_valid()
        if not valid_promotions:
            return None
        
        best = None
        best_discount = 0
        
        for promo in valid_promotions:
            discount = promo.calculate_discount(amount)
            if discount > best_discount:
                best_discount = discount
                best = promo
        
        return best
    
    def update_expired_status(self) -> int:
        query = """
            UPDATE KHUYENMAI
            SET TRANGTHAI = N'HẾT HẠN'
            WHERE TRANGTHAI = N'ÁP DỤNG'
            AND NGAYKETTHUC < GETDATE()
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        self.db.connect().commit()
        return cursor.rowcount
    
    def _map_rows_to_promotions(self, rows) -> List[Promotion]:
        return [self._map_row_to_promotion(row) for row in rows]
    
    def _map_row_to_promotion(self, row) -> Promotion:
        return Promotion(
            makhuyenmai=row.MAKHUYENMAI,
            tenkhuyenmai=row.TENKHUYENMAI,
            loaikhuyenmai=row.LOAIKHUYENMAI,
            giatrigiam=float(row.GIATRIGIAM),
            ngaybatdau=row.NGAYBATDAU,
            ngayketthuc=row.NGAYKETTHUC,
            dieukienapdung=row.DIEUKIENAPDUNG,
            trangthai=row.TRANGTHAI
        )
```

---

## 11. BẢNG NHATKYHETHONG (NHẬT KÝ HỆ THỐNG)

### 11.1. Cấu trúc bảng

```sql
CREATE TABLE NHATKYHETHONG (
    MANHATKY INT IDENTITY(1,1) PRIMARY KEY,
    HANHDONG NVARCHAR(100) NOT NULL,
    DOITUONG NVARCHAR(100),
    MADOITUONG INT NULL,
    THOIGIAN DATETIME NOT NULL DEFAULT GETDATE(),
    NOIDUNG NVARCHAR(500)
);
```

### 11.2. Mô hình Python

```python
# shared/models/log.py
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List

@dataclass
class Log:
    manhatky: int
    hanhdong: str
    doituong: Optional[str]
    madoituong: Optional[int]
    thoigian: datetime
    noidung: Optional[str]
    
    class Action:
        LOGIN = 'ĐĂNG NHẬP'
        LOGOUT = 'ĐĂNG XUẤT'
        START_SESSION = 'BẮT ĐẦU PHIÊN'
        END_SESSION = 'KẾT THÚC PHIÊN'
        CREATE_INVOICE = 'TẠO HÓA ĐƠN'
        PAY_INVOICE = 'THANH TOÁN'
        RECHARGE = 'NẠP TIỀN'
        CREATE_ORDER = 'TẠO ĐƠN DỊCH VỤ'
        UPDATE_COMPUTER = 'CẬP NHẬT MÁY'
```

### 11.3. Repository

```python
# server/app/repositories/log_repository.py
from typing import List
from datetime import datetime
from server.database.db import Database
from shared.models.log import Log

class LogRepository:
    def __init__(self):
        self.db = Database()
    
    def get_all(self, limit: int = 100) -> List[Log]:
        query = f"""
            SELECT TOP {limit} MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG
            FROM NHATKYHETHONG
            ORDER BY THOIGIAN DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return self._map_rows_to_logs(cursor.fetchall())
    
    def get_by_action(self, hanhdong: str, limit: int = 100) -> List[Log]:
        query = f"""
            SELECT TOP {limit} MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG
            FROM NHATKYHETHONG
            WHERE HANHDONG = ?
            ORDER BY THOIGIAN DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (hanhdong,))
        return self._map_rows_to_logs(cursor.fetchall())
    
    def get_recent(self, minutes: int = 60) -> List[Log]:
        query = """
            SELECT MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG
            FROM NHATKYHETHONG
            WHERE THOIGIAN >= DATEADD(MINUTE, ?, GETDATE())
            ORDER BY THOIGIAN DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (-minutes,))
        return self._map_rows_to_logs(cursor.fetchall())
    
    def create(self, log: Log) -> int:
        query = """
            INSERT INTO NHATKYHETHONG (HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG)
            VALUES (?, ?, ?, ?, ?)
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (
            log.hanhdong,
            log.doituong,
            log.madoituong,
            log.thoigian,
            log.noidung
        ))
        self.db.connect().commit()
        
        cursor.execute("SELECT @@IDENTITY")
        return cursor.fetchone()[0]
    
    def log_login(self, username: str):
        log = Log(
            manhatky=0,
            hanhdong=Log.Action.LOGIN,
            doituong='KHACHHANG',
            madoituong=None,
            thoigian=datetime.now(),
            noidung=f'Đăng nhập: {username}'
        )
        self.create(log)
    
    def log_start_session(self, makhachhang: int, mamay: int):
        log = Log(
            manhatky=0,
            hanhdong=Log.Action.START_SESSION,
            doituong='PHIENCHOI',
            madoituong=makhachhang,
            thoigian=datetime.now(),
            noidung=f'Khách {makhachhang} bắt đầu phiên trên máy {mamay}'
        )
        self.create(log)
    
    def _map_rows_to_logs(self, rows) -> List[Log]:
        return [self._map_row_to_log(row) for row in rows]
    
    def _map_row_to_log(self, row) -> Log:
        return Log(
            manhatky=row.MANHATKY,
            hanhdong=row.HANHDONG,
            doituong=row.DOITUONG,
            madoituong=row.MADOITUONG,
            thoigian=row.THOIGIAN,
            noidung=row.NOIDUNG
        )
```

---

## 12. KẾT LUẬN

### 12.1. Tổng kết
Phần 2 của Phase 1 đã hoàn thành:
- 10 bảng bổ sung: HOADON, CHITIETHOADON, DICHVU, DONDICHVU, CHITIETDONDICHVU, GAME, MAY_GAME, BANGGIA, KHUYENMAI, NHATKYHETHONG
- Repository cho từng bảng
- Các ràng buộc và index được thiết lập

### 12.2. Tổng số bảng trong Database

| STT | Tên bảng | Mô tả | Phase |
|-----|----------|-------|-------|
| 1 | MAYTRAM | Máy trạm | Phần 1 |
| 2 | KHACHHANG | Khách hàng | Phần 1 |
| 3 | PHIENCHOI | Phiên chơi | Phần 1 |
| 4 | HOADON | Hóa đơn | Phần 2 |
| 5 | CHITIETHOADON | Chi tiết hóa đơn | Phần 2 |
| 6 | DICHVU | Dịch vụ | Phần 2 |
| 7 | DONDICHVU | Đơn dịch vụ | Phần 2 |
| 8 | CHITIETDONDICHVU | Chi tiết đơn dịch vụ | Phần 2 |
| 9 | GAME | Game | Phần 2 |
| 10 | MAY_GAME | Game cài trên máy | Phần 2 |
| 11 | BANGGIA | Bảng giá | Phần 2 |
| 12 | KHUYENMAI | Khuyến mãi | Phần 2 |
| 13 | NHATKYHETHONG | Nhật ký hệ thống | Phần 2 |

### 12.3. Các file đã triển khai

```
server/app/repositories/
├── base_repository.py        # Lớp cơ sở
├── invoice_repository.py     # HOADON, CHITIETHOADON
├── service_repository.py     # DICHVU
├── service_order_repository.py # DONDICHVU, CHITIETDONDICHVU
├── game_repository.py        # GAME, MAY_GAME
├── price_repository.py       # BANGGIA
├── promotion_repository.py   # KHUYENMAI
└── log_repository.py         # NHATKYHETHONG
```

---

**Người thực hiện**: [Tên người 3]
**Ngày**: [Ngày làm báo cáo]
