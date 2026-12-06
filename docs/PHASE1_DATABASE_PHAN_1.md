# PHASE 1: THIẾT KẾ VÀ TRIỂN KHAI CƠ SỞ DỮ LIỆU
## Phần 1: Khách hàng & Máy trạm
### Người thực hiện: [TÊN NGƯỜI 2]

---

## MỤC LỤC

1. Giới thiệu Database
2. Bảng MAYTRAM (Máy trạm)
3. Bảng KHACHHANG (Khách hàng)
4. Bảng PHIENCHOI (Phiên chơi)
5. Kết nối và thao tác Database
6. Kết luận

---

## 1. GIỚI THIỆU DATABASE

### 1.1. Thông tin Database
- **Hệ quản trị**: Microsoft SQL Server
- **Tên Database**: QUANLYQUANGAME
- **Server**: localhost (cấu hình trong .env)

### 1.2. Cấu trúc kết nối

```
┌─────────────────┐
│   Application   │
│   (Python)      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   pyodbc       │
│   Driver       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ SQL Server      │
│ QUANLYQUANGAME │
└─────────────────┘
```

### 1.3. Cấu hình kết nối (.env)

```env
# Server Database
DB_SERVER=localhost
DB_NAME=QUANLYQUANGAME
DB_USERNAME=sa
DB_PASSWORD=your_password
DB_DRIVER=ODBC Driver 17 for SQL Server
```

### 1.4. File kết nối

```python
# server/database/db.py
import pyodbc
from typing import Optional
import os
from dotenv import load_dotenv

load_dotenv()

class Database:
    _instance: Optional['Database'] = None
    _connection: Optional[pyodbc.Connection] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def connect(self) -> pyodbc.Connection:
        if self._connection is None:
            self._connection = pyodbc.connect(
                f"DRIVER={os.getenv('DB_DRIVER')};"
                f"SERVER={os.getenv('DB_SERVER')};"
                f"DATABASE={os.getenv('DB_NAME')};"
                f"UID={os.getenv('DB_USERNAME')};"
                f"PWD={os.getenv('DB_PASSWORD')};"
            )
        return self._connection

    def close(self):
        if self._connection:
            self._connection.close()
            self._connection = None
```

---

## 2. BẢNG MAYTRAM (MÁY TRẠM)

### 2.1. Cấu trúc bảng

```sql
CREATE TABLE MAYTRAM (
    MAMAY INT IDENTITY(1,1) PRIMARY KEY,
    TENMAY NVARCHAR(50) NOT NULL UNIQUE,
    LOAIMAY NVARCHAR(20) NOT NULL,
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'TRỐNG',
    VITRI NVARCHAR(100),
    GHICHU NVARCHAR(255),
    NGAYTAO DATETIME NOT NULL DEFAULT GETDATE()
);
```

### 2.2. Mô tả các cột

| STT | Tên cột | Kiểu dữ liệu | Mô tả | Ràng buộc |
|-----|---------|--------------|-------|-----------|
| 1 | MAMAY | INT | Mã máy | PRIMARY KEY, IDENTITY |
| 2 | TENMAY | NVARCHAR(50) | Tên máy | NOT NULL, UNIQUE |
| 3 | LOAIMAY | NVARCHAR(20) | Loại máy | NOT NULL, THƯỜNG/VIP |
| 4 | TRANGTHAI | NVARCHAR(30) | Trạng thái | TRỐNG/ĐANG SỬ DỤNG/BẢO TRÌ/KHÓA |
| 5 | VITRI | NVARCHAR(100) | Vị trí máy | NULL |
| 6 | GHICHU | NVARCHAR(255) | Ghi chú | NULL |
| 7 | NGAYTAO | DATETIME | Ngày tạo | NOT NULL, DEFAULT GETDATE() |

### 2.3. Các ràng buộc

```sql
-- Ràng buộc loại máy
CONSTRAINT CK_MAYTRAM_LOAIMAY 
    CHECK (LOAIMAY IN (N'THƯỜNG', N'VIP'))

-- Ràng buộc trạng thái
CONSTRAINT CK_MAYTRAM_TRANGTHAI 
    CHECK (TRANGTHAI IN (N'TRỐNG', N'ĐANG SỬ DỤNG', N'BẢO TRÌ', N'KHÓA'))
```

### 2.4. Mô hình Python

```python
# shared/models/computer.py
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

@dataclass
class Computer:
    mamay: int
    tenmay: str
    loaimay: str
    trangthai: str
    vitri: Optional[str] = None
    ghichu: Optional[str] = None
    ngaytao: datetime = None
    
    # Properties
    @property
    def is_available(self) -> bool:
        return self.trangthai == 'TRỐNG'
    
    @property
    def is_vip(self) -> bool:
        return self.loaimay == 'VIP'
    
    # Constants
    class Status:
        TRONG = 'TRỐNG'
        DANG_SU_DUNG = 'ĐANG SỬ DỤNG'
        BAO_TRI = 'BẢO TRÌ'
        KHOA = 'KHÓA'
    
    class Type:
        THUONG = 'THƯỜNG'
        VIP = 'VIP'
```

### 2.5. Repository

```python
# server/app/repositories/computer_repository.py
from typing import List, Optional
from server.database.db import Database
from shared.models.computer import Computer

class ComputerRepository:
    def __init__(self):
        self.db = Database()
    
    def get_all(self) -> List[Computer]:
        query = """
            SELECT MAMAY, TENMAY, LOAIMAY, TRANGTHAI, 
                   VITRI, GHICHU, NGAYTAO
            FROM MAYTRAM
            ORDER BY TENMAY
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        
        computers = []
        for row in cursor.fetchall():
            computers.append(Computer(
                mamay=row.MAMAY,
                tenmay=row.TENMAY,
                loaimay=row.LOAIMAY,
                trangthai=row.TRANGTHAI,
                vitri=row.VITRI,
                ghichu=row.GHICHU,
                ngaytao=row.NGAYTAO
            ))
        return computers
    
    def get_by_id(self, mamay: int) -> Optional[Computer]:
        query = """
            SELECT MAMAY, TENMAY, LOAIMAY, TRANGTHAI, 
                   VITRI, GHICHU, NGAYTAO
            FROM MAYTRAM
            WHERE MAMAY = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (mamay,))
        row = cursor.fetchone()
        
        if row:
            return Computer(
                mamay=row.MAMAY,
                tenmay=row.TENMAY,
                loaimay=row.LOAIMAY,
                trangthai=row.TRANGTHAI,
                vitri=row.VITRI,
                ghichu=row.GHICHU,
                ngaytao=row.NGAYTAO
            )
        return None
    
    def get_available(self) -> List[Computer]:
        query = """
            SELECT MAMAY, TENMAY, LOAIMAY, TRANGTHAI, 
                   VITRI, GHICHU, NGAYTAO
            FROM MAYTRAM
            WHERE TRANGTHAI = N'TRỐNG'
            ORDER BY TENMAY
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        
        computers = []
        for row in cursor.fetchall():
            computers.append(Computer(
                mamay=row.MAMAY,
                tenmay=row.TENMAY,
                loaimay=row.LOAIMAY,
                trangthai=row.TRANGTHAI,
                vitri=row.VITRI,
                ghichu=row.GHICHU,
                ngaytao=row.NGAYTAO
            ))
        return computers
    
    def update_status(self, mamay: int, trangthai: str) -> bool:
        query = """
            UPDATE MAYTRAM
            SET TRANGTHAI = ?
            WHERE MAMAY = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (trangthai, mamay))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def create(self, computer: Computer) -> int:
        query = """
            INSERT INTO MAYTRAM (TENMAY, LOAIMAY, TRANGTHAI, VITRI, GHICHU)
            VALUES (?, ?, ?, ?, ?)
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (
            computer.tenmay,
            computer.loaimay,
            computer.trangthai,
            computer.vitri,
            computer.ghichu
        ))
        self.db.connect().commit()
        
        cursor.execute("SELECT @@IDENTITY")
        return cursor.fetchone()[0]
```

### 2.6. Ví dụ dữ liệu

| MAMAY | TENMAY | LOAIMAY | TRANGTHAI | VITRI |
|-------|--------|---------|-----------|-------|
| 1 | PC-01 | THƯỜNG | TRỐNG | Khu A - Hàng 1 |
| 2 | PC-02 | THƯỜNG | ĐANG SỬ DỤNG | Khu A - Hàng 1 |
| 3 | PC-03 | VIP | TRỐNG | Khu VIP |
| 4 | PC-04 | THƯỜNG | BẢO TRÌ | Khu A - Hàng 2 |
| 5 | PC-05 | VIP | KHÓA | Khu VIP |

---

## 3. BẢNG KHACHHANG (KHÁCH HÀNG)

### 3.1. Cấu trúc bảng

```sql
CREATE TABLE KHACHHANG (
    MAKHACHHANG INT IDENTITY(1,1) PRIMARY KEY,
    HOTEN NVARCHAR(100) NOT NULL,
    SODIENTHOAI VARCHAR(15),
    TENDANGNHAP VARCHAR(50) UNIQUE,
    MATKHAU VARCHAR(255),
    SODU DECIMAL(18,2) NOT NULL DEFAULT 0,
    LOAIKHACH NVARCHAR(30) NOT NULL DEFAULT N'THƯỜNG',
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'HOẠT ĐỘNG',
    NGAYTAO DATETIME NOT NULL DEFAULT GETDATE()
);
```

### 3.2. Mô tả các cột

| STT | Tên cột | Kiểu dữ liệu | Mô tả | Ràng buộc |
|-----|---------|--------------|-------|-----------|
| 1 | MAKHACHHANG | INT | Mã khách hàng | PRIMARY KEY, IDENTITY |
| 2 | HOTEN | NVARCHAR(100) | Họ tên | NOT NULL |
| 3 | SODIENTHOAI | VARCHAR(15) | Số điện thoại | UNIQUE (nullable) |
| 4 | TENDANGNHAP | VARCHAR(50) | Tên đăng nhập | UNIQUE |
| 5 | MATKHAU | VARCHAR(255) | Mật khẩu (hash) | NULL |
| 6 | SODU | DECIMAL(18,2) | Số dư tài khoản | >= 0 |
| 7 | LOAIKHACH | NVARCHAR(30) | Loại khách | THƯỜNG/THÀNH VIÊN/VIP |
| 8 | TRANGTHAI | NVARCHAR(30) | Trạng thái | HOẠT ĐỘNG/KHÓA |
| 9 | NGAYTAO | DATETIME | Ngày tạo | NOT NULL, DEFAULT GETDATE() |

### 3.3. Các ràng buộc

```sql
-- Ràng buộc số dư
CONSTRAINT CK_KHACHHANG_SODU CHECK (SODU >= 0)

-- Ràng buộc loại khách
CONSTRAINT CK_KHACHHANG_LOAIKHACH 
    CHECK (LOAIKHACH IN (N'THƯỜNG', N'THÀNH VIÊN', N'VIP'))

-- Ràng buộc trạng thái
CONSTRAINT CK_KHACHHANG_TRANGTHAI 
    CHECK (TRANGTHAI IN (N'HOẠT ĐỘNG', N'KHÓA'))

-- Index cho số điện thoại
CREATE UNIQUE INDEX UQ_KHACHHANG_SODIENTHOAI
ON KHACHHANG(SODIENTHOAI)
WHERE SODIENTHOAI IS NOT NULL;
```

### 3.4. Mô hình Python

```python
# shared/models/customer.py
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
import hashlib

@dataclass
class Customer:
    makhachhang: int
    hoten: str
    sodienthoai: Optional[str]
    tendangnhap: str
    matkhau: str
    sodu: float
    loaikhach: str
    trangthai: str
    ngaytao: datetime = None
    
    @property
    def is_active(self) -> bool:
        return self.trangthai == 'HOẠT ĐỘNG'
    
    @property
    def has_balance(self) -> bool:
        return self.sodu > 0
    
    @staticmethod
    def hash_password(password: str) -> str:
        return hashlib.sha256(password.encode()).hexdigest()
    
    def verify_password(self, password: str) -> bool:
        return self.matkhau == self.hash_password(password)
    
    class Status:
        HOAT_DONG = 'HOẠT ĐỘNG'
        KHOA = 'KHÓA'
    
    class CustomerType:
        THUONG = 'THƯỜNG'
        THANH_VIEN = 'THÀNH VIÊN'
        VIP = 'VIP'
```

### 3.5. Repository

```python
# server/app/repositories/customer_repository.py
from typing import List, Optional
from server.database.db import Database
from shared.models.customer import Customer

class CustomerRepository:
    def __init__(self):
        self.db = Database()
    
    def get_all(self) -> List[Customer]:
        query = """
            SELECT MAKHACHHANG, HOTEN, SODIENTHOAI, TENDANGNHAP,
                   MATKHAU, SODU, LOAIKHACH, TRANGTHAI, NGAYTAO
            FROM KHACHHANG
            ORDER BY HOTEN
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        
        customers = []
        for row in cursor.fetchall():
            customers.append(Customer(
                makhachhang=row.MAKHACHHANG,
                hoten=row.HOTEN,
                sodienthoai=row.SODIENTHOAI,
                tendangnhap=row.TENDANGNHAP,
                matkhau=row.MATKHAU,
                sodu=float(row.SODU),
                loaikhach=row.LOAIKHACH,
                trangthai=row.TRANGTHAI,
                ngaytao=row.NGAYTAO
            ))
        return customers
    
    def get_by_id(self, makhachhang: int) -> Optional[Customer]:
        query = """
            SELECT MAKHACHHANG, HOTEN, SODIENTHOAI, TENDANGNHAP,
                   MATKHAU, SODU, LOAIKHACH, TRANGTHAI, NGAYTAO
            FROM KHACHHANG
            WHERE MAKHACHHANG = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (makhachhang,))
        row = cursor.fetchone()
        
        if row:
            return Customer(
                makhachhang=row.MAKHACHHANG,
                hoten=row.HOTEN,
                sodienthoai=row.SODIENTHOAI,
                tendangnhap=row.TENDANGNHAP,
                matkhau=row.MATKHAU,
                sodu=float(row.SODU),
                loaikhach=row.LOAIKHACH,
                trangthai=row.TRANGTHAI,
                ngaytao=row.NGAYTAO
            )
        return None
    
    def get_by_username(self, tendangnhap: str) -> Optional[Customer]:
        query = """
            SELECT MAKHACHHANG, HOTEN, SODIENTHOAI, TENDANGNHAP,
                   MATKHAU, SODU, LOAIKHACH, TRANGTHAI, NGAYTAO
            FROM KHACHHANG
            WHERE TENDANGNHAP = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (tendangnhap,))
        row = cursor.fetchone()
        
        if row:
            return Customer(
                makhachhang=row.MAKHACHHANG,
                hoten=row.HOTEN,
                sodienthoai=row.SODIENTHOAI,
                tendangnhap=row.TENDANGNHAP,
                matkhau=row.MATKHAU,
                sodu=float(row.SODU),
                loaikhach=row.LOAIKHACH,
                trangthai=row.TRANGTHAI,
                ngaytao=row.NGAYTAO
            )
        return None
    
    def authenticate(self, tendangnhap: str, matkhau: str) -> Optional[Customer]:
        customer = self.get_by_username(tendangnhap)
        if customer and customer.verify_password(matkhau):
            return customer
        return None
    
    def create(self, customer: Customer) -> int:
        query = """
            INSERT INTO KHACHHANG 
            (HOTEN, SODIENTHOAI, TENDANGNHAP, MATKHAU, SODU, LOAIKHACH, TRANGTHAI)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (
            customer.hoten,
            customer.sodienthoai,
            customer.tendangnhap,
            customer.matkhau,
            customer.sodu,
            customer.loaikhach,
            customer.trangthai
        ))
        self.db.connect().commit()
        
        cursor.execute("SELECT @@IDENTITY")
        return cursor.fetchone()[0]
    
    def update_balance(self, makhachhang: int, sodu: float) -> bool:
        query = """
            UPDATE KHACHHANG
            SET SODU = ?
            WHERE MAKHACHHANG = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (sodu, makhachhang))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def add_balance(self, makhachhang: int, amount: float) -> bool:
        query = """
            UPDATE KHACHHANG
            SET SODU = SODU + ?
            WHERE MAKHACHHANG = ? AND SODU + ? >= 0
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (amount, makhachhang, amount))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def deduct_balance(self, makhachhang: int, amount: float) -> bool:
        return self.add_balance(makhachhang, -amount)
```

### 3.6. Ví dụ dữ liệu

| MAKH | HOTEN | SDT | TENDANGNHAP | SODU | LOAIKHACH | TRANGTHAI |
|------|-------|-----|-------------|------|-----------|-----------|
| 1 | Nguyễn Văn A | 0912345678 | nva | 100000 | THÀNH VIÊN | HOẠT ĐỘNG |
| 2 | Trần Văn B | 0923456789 | tvb | 50000 | THƯỜNG | HOẠT ĐỘNG |
| 3 | Lê Thị C | 0934567890 | ltc | 200000 | VIP | HOẠT ĐỘNG |
| 4 | Phạm Văn D | 0945678901 | pvd | 0 | THƯỜNG | KHÓA |

---

## 4. BẢNG PHIENCHOI (PHIÊN CHƠI)

### 4.1. Cấu trúc bảng

```sql
CREATE TABLE PHIENCHOI (
    MAPHIEN INT IDENTITY(1,1) PRIMARY KEY,
    MAKHACHHANG INT NULL,
    MAMAY INT NOT NULL,
    THOIGIANBATDAU DATETIME NOT NULL DEFAULT GETDATE(),
    THOIGIANKETTHUC DATETIME NULL,
    TONGTHOIGIANPHUT INT NOT NULL DEFAULT 0,
    DONGIAGIO DECIMAL(18,2) NOT NULL DEFAULT 0,
    THANHTIEN DECIMAL(18,2) NOT NULL DEFAULT 0,
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'ĐANG CHƠI',

    CONSTRAINT FK_PHIENCHOI_KHACHHANG 
        FOREIGN KEY (MAKHACHHANG) REFERENCES KHACHHANG(MAKHACHHANG),

    CONSTRAINT FK_PHIENCHOI_MAYTRAM 
        FOREIGN KEY (MAMAY) REFERENCES MAYTRAM(MAMAY),

    CONSTRAINT CK_PHIENCHOI_TRANGTHAI 
        CHECK (TRANGTHAI IN (N'ĐANG CHƠI', N'ĐÃ KẾT THÚC', N'ĐÃ HỦY'))
);
```

### 4.2. Mô tả các cột

| STT | Tên cột | Kiểu dữ liệu | Mô tả | Ràng buộc |
|-----|---------|--------------|-------|-----------|
| 1 | MAPHIEN | INT | Mã phiên | PRIMARY KEY, IDENTITY |
| 2 | MAKHACHHANG | INT | Mã khách hàng | FK -> KHACHHANG |
| 3 | MAMAY | INT | Mã máy | FK -> MAYTRAM |
| 4 | THOIGIANBATDAU | DATETIME | Thời gian bắt đầu | NOT NULL |
| 5 | THOIGIANKETTHUC | DATETIME | Thời gian kết thúc | NULL |
| 6 | TONGTHOIGIANPHUT | INT | Tổng thời gian (phút) | >= 0 |
| 7 | DONGIAGIO | DECIMAL(18,2) | Đơn giá/giờ | >= 0 |
| 8 | THANHTIEN | DECIMAL(18,2) | Thành tiền | >= 0 |
| 9 | TRANGTHAI | NVARCHAR(30) | Trạng thái | ĐANG CHƠI/ĐÃ KẾT THÚC/ĐÃ HỦY |

### 4.3. Các ràng buộc

```sql
-- Ràng buộc thời gian
CONSTRAINT CK_PHIENCHOI_THOIGIAN 
    CHECK (THOIGIANKETTHUC IS NULL OR THOIGIANKETTHUC >= THOIGIANBATDAU)

-- Ràng buộc tiền
CONSTRAINT CK_PHIENCHOI_TIEN 
    CHECK (TONGTHOIGIANPHUT >= 0 AND DONGIAGIO >= 0 AND THANHTIEN >= 0)

-- Index cho tối ưu truy vấn
CREATE INDEX IX_PHIENCHOI_MAMAY_TRANGTHAI ON PHIENCHOI(MAMAY, TRANGTHAI);
CREATE INDEX IX_PHIENCHOI_MAKHACHHANG ON PHIENCHOI(MAKHACHHANG);
```

### 4.4. Mô hình Python

```python
# shared/models/session.py
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

@dataclass
class Session:
    maphien: int
    makhachhang: Optional[int]
    mamay: int
    thoigianbatdau: datetime
    thoigianketthuc: Optional[datetime]
    tongthoigianphut: int
    dongiagio: float
    thanhtien: float
    trangthai: str
    
    @property
    def is_active(self) -> bool:
        return self.trangthai == 'ĐANG CHƠI'
    
    @property
    def elapsed_minutes(self) -> int:
        if self.thoigianketthuc:
            delta = self.thoigianketthuc - self.thoigianbatdau
        else:
            delta = datetime.now() - self.thoigianbatdau
        return int(delta.total_seconds() / 60)
    
    @property
    def current_cost(self) -> float:
        hours = self.elapsed_minutes / 60
        return round(hours * self.dongiagio, 2)
    
    class Status:
        DANG_CHOI = 'ĐANG CHƠI'
        DA_KET_THUC = 'ĐÃ KẾT THÚC'
        DA_HUY = 'ĐÃ HỦY'
```

### 4.5. Repository

```python
# server/app/repositories/session_repository.py
from typing import List, Optional
from datetime import datetime
from server.database.db import Database
from shared.models.session import Session

class SessionRepository:
    def __init__(self):
        self.db = Database()
    
    def get_all(self) -> List[Session]:
        query = """
            SELECT MAPHIEN, MAKHACHHANG, MAMAY, THOIGIANBATDAU,
                   THOIGIANKETTHUC, TONGTHOIGIANPHUT, DONGIAGIO,
                   THANHTIEN, TRANGTHAI
            FROM PHIENCHOI
            ORDER BY THOIGIANBATDAU DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        
        sessions = []
        for row in cursor.fetchall():
            sessions.append(Session(
                maphien=row.MAPHIEN,
                makhachhang=row.MAKHACHHANG,
                mamay=row.MAMAY,
                thoigianbatdau=row.THOIGIANBATDAU,
                thoigianketthuc=row.THOIGIANKETTHUC,
                tongthoigianphut=row.TONGTHOIGIANPHUT,
                dongiagio=float(row.DONGIAGIO),
                thanhtien=float(row.THANHTIEN),
                trangthai=row.TRANGTHAI
            ))
        return sessions
    
    def get_active_sessions(self) -> List[Session]:
        query = """
            SELECT MAPHIEN, MAKHACHHANG, MAMAY, THOIGIANBATDAU,
                   THOIGIANKETTHUC, TONGTHOIGIANPHUT, DONGIAGIO,
                   THANHTIEN, TRANGTHAI
            FROM PHIENCHOI
            WHERE TRANGTHAI = N'ĐANG CHƠI'
            ORDER BY THOIGIANBATDAU DESC
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        
        sessions = []
        for row in cursor.fetchall():
            sessions.append(Session(
                maphien=row.MAPHIEN,
                makhachhang=row.MAKHACHHANG,
                mamay=row.MAMAY,
                thoigianbatdau=row.THOIGIANBATDAU,
                thoigianketthuc=row.THOIGIANKETTHUC,
                tongthoigianphut=row.TONGTHOIGIANPHUT,
                dongiagio=float(row.DONGIAGIO),
                thanhtien=float(row.THANHTIEN),
                trangthai=row.TRANGTHAI
            ))
        return sessions
    
    def get_active_by_computer(self, mamay: int) -> Optional[Session]:
        query = """
            SELECT MAPHIEN, MAKHACHHANG, MAMAY, THOIGIANBATDAU,
                   THOIGIANKETTHUC, TONGTHOIGIANPHUT, DONGIAGIO,
                   THANHTIEN, TRANGTHAI
            FROM PHIENCHOI
            WHERE MAMAY = ? AND TRANGTHAI = N'ĐANG CHƠI'
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (mamay,))
        row = cursor.fetchone()
        
        if row:
            return Session(
                maphien=row.MAPHIEN,
                makhachhang=row.MAKHACHHANG,
                mamay=row.MAMAY,
                thoigianbatdau=row.THOIGIANBATDAU,
                thoigianketthuc=row.THOIGIANKETTHUC,
                tongthoigianphut=row.TONGTHOIGIANPHUT,
                dongiagio=float(row.DONGIAGIO),
                thanhtien=float(row.THANHTIEN),
                trangthai=row.TRANGTHAI
            )
        return None
    
    def start_session(self, makhachhang: int, mamay: int, dongiagio: float) -> int:
        query = """
            INSERT INTO PHIENCHOI 
            (MAKHACHHANG, MAMAY, THOIGIANBATDAU, DONGIAGIO, TRANGTHAI)
            VALUES (?, ?, ?, ?, N'ĐANG CHƠI')
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (makhachhang, mamay, datetime.now(), dongiagio))
        self.db.connect().commit()
        
        cursor.execute("SELECT @@IDENTITY")
        return cursor.fetchone()[0]
    
    def end_session(self, maphien: int) -> bool:
        query = """
            UPDATE PHIENCHOI
            SET THOIGIANKETTHUC = ?,
                TONGTHOIGIANPHUT = DATEDIFF(MINUTE, THOIGIANBATDAU, GETDATE()),
                THANHTIEN = DATEDIFF(MINUTE, THOIGIANBATDAU, GETDATE()) / 60.0 * DONGIAGIO,
                TRANGTHAI = N'ĐÃ KẾT THÚC'
            WHERE MAPHIEN = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (datetime.now(), maphien))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def cancel_session(self, maphien: int) -> bool:
        query = """
            UPDATE PHIENCHOI
            SET THOIGIANKETTHUC = GETDATE(),
                TRANGTHAI = N'ĐÃ HỦY'
            WHERE MAPHIEN = ?
        """
        cursor = self.db.connect().cursor()
        cursor.execute(query, (maphien,))
        self.db.connect().commit()
        return cursor.rowcount > 0
    
    def count_active(self) -> int:
        query = "SELECT COUNT(*) FROM PHIENCHOI WHERE TRANGTHAI = N'ĐANG CHƠI'"
        cursor = self.db.connect().cursor()
        cursor.execute(query)
        return cursor.fetchone()[0]
```

### 4.6. Ví dụ dữ liệu

| MAPHIEN | MAKH | MAMAY | THOIGIANBD | THOIGIANKT | SỐ PHÚT | ĐƠN GIÁ | THANH TIỀN | TRẠNG THÁI |
|---------|------|-------|-------------|------------|---------|---------|-----------|-------------|
| 1 | 1 | 2 | 2024-01-15 08:00 | 2024-01-15 10:30 | 150 | 5000 | 12500 | ĐÃ KẾT THÚC |
| 2 | 2 | 4 | 2024-01-15 09:00 | NULL | - | 4000 | ĐANG CHƠI |
| 3 | 3 | 3 | 2024-01-15 09:30 | 2024-01-15 11:00 | 90 | 8000 | 12000 | ĐÃ KẾT THÚC |

---

## 5. KẾT NỐI VÀ THAO TÁC DATABASE

### 5.1. Base Repository (Lớp cơ sở)

```python
# server/app/repositories/base_repository.py
import pyodbc
from typing import List, Dict, Any, Optional
from server.database.db import Database

class BaseRepository:
    def __init__(self):
        self.db = Database()
    
    def _execute_query(self, query: str, params: tuple = ()) -> List[pyodbc.Row]:
        cursor = self.db.connect().cursor()
        cursor.execute(query, params)
        return cursor.fetchall()
    
    def _execute_non_query(self, query: str, params: tuple = ()) -> int:
        cursor = self.db.connect().cursor()
        cursor.execute(query, params)
        self.db.connect().commit()
        return cursor.rowcount
    
    def _execute_scalar(self, query: str, params: tuple = ()) -> Any:
        cursor = self.db.connect().cursor()
        cursor.execute(query, params)
        result = cursor.fetchone()
        return result[0] if result else None
    
    def _execute_insert_with_id(self, query: str, params: tuple = ()) -> int:
        cursor = self.db.connect().cursor()
        cursor.execute(query, params)
        self.db.connect().commit()
        cursor.execute("SELECT @@IDENTITY")
        return cursor.fetchone()[0]
    
    def exists(self, table: str, column: str, value: Any) -> bool:
        query = f"SELECT COUNT(*) FROM {table} WHERE {column} = ?"
        return self._execute_scalar(query, (value,)) > 0
    
    def count(self, table: str, where: str = "", params: tuple = ()) -> int:
        query = f"SELECT COUNT(*) FROM {table}"
        if where:
            query += f" WHERE {where}"
        return self._execute_scalar(query, params) or 0
    
    def delete(self, table: str, column: str, value: Any) -> bool:
        query = f"DELETE FROM {table} WHERE {column} = ?"
        return self._execute_non_query(query, (value,)) > 0
```

### 5.2. Ví dụ sử dụng

```python
# Ví dụ sử dụng trong Service Layer
from server.app.repositories.computer_repository import ComputerRepository
from server.app.repositories.customer_repository import CustomerRepository
from server.app.repositories.session_repository import SessionRepository

# Khởi tạo repositories
computer_repo = ComputerRepository()
customer_repo = CustomerRepository()
session_repo = SessionRepository()

# Lấy danh sách máy trống
available_computers = computer_repo.get_available()
for computer in available_computers:
    print(f"{computer.tenmay} - {computer.loaimay}")

# Xác thực khách hàng
customer = customer_repo.authenticate("nva", "password123")
if customer:
    print(f"Xin chào {customer.hoten}!")

# Bắt đầu phiên chơi
maphien = session_repo.start_session(
    makhachhang=customer.makhachhang,
    mamay=1,
    dongiagio=5000
)
```

---

## 6. KẾT LUẬN

### 6.1. Tổng kết
Phần 1 của Phase 1 đã hoàn thành:
- Tạo 3 bảng chính: MAYTRAM, KHACHHANG, PHIENCHOI
- Triển khai Repository cho từng bảng
- Xây dựng BaseRepository cho code reuse
- Các ràng buộc và index được thiết lập

### 6.2. Mối quan hệ

```
KHACHHANG ─────┬───── PHIENCHOI ─────┬───── MAYTRAM
   (1,n)       │       (1,n)         │       (1,n)
               │                     │
    Đăng nhập  │   Sử dụng máy      │   Chứa game
    Nạp tiền   │   Tính tiền        │   
```

### 6.3. Bước tiếp theo
- Phần 2: HOADON, DICHVU, DONDICHVU, GAME, BANGGIA, KHUYENMAI

---

**Người thực hiện**: [Tên người 2]
**Ngày**: [Ngày làm báo cáo]
