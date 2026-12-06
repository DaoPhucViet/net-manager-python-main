# GAME CAFE MANAGER - LOGIC HỆ THỐNG HOÀN CHỈNH

> **Cập nhật:** 2026-05-17
> **Trạng thái:** Chưa triển khai - Cần implement đầy đủ

---

## MỤC LỤC

1. [Hệ thống nạp tiền](#1-hệ-thống-nạp-tiền)
2. [Đăng nhập Client / Bắt đầu phiên chơi](#2-đăng-nhập-client--bắt-đầu-phiên-chơi)
3. [Hệ thống loại máy](#3-hệ-thống-loại-máy)
4. [Cấu hình giá từ Quản trị](#4-cấu-hình-giá-từ-quản-trị)
5. [Logic Bảng giá](#5-logic-bảng-giá)
6. [Không hardcode giá](#6-không-hardcode-giá)
7. [Tính tiền theo thời gian thực](#7-tính-tiền-theo-thời-gian-thực)
8. [Cơ chế trừ tiền](#8-cơ-chế-trừ-tiền)
9. [Cảnh báo 5 phút cuối](#9-cảnh-báo-5-phút-cúối)
10. [Hết tiền](#10-hết-tiền)
11. [Đăng nhập lại](#11-đăng-nhập-lại)
12. [Kết thúc Session](#12-kết-thúc-session)
13. [Database đề xuất](#13-database-đề-xuất)
14. [Flow hoạt động tổng](#14-flow-hoạt-động-tổng)
15. [Yêu cầu quan trọng](#15-yêu-cầu-quan-trọng-cho-cursor)
16. [Giao diện Quản trị đã có](#16-giao-diện-quản-trị-đã-có)
17. [Mục tiêu hệ thống](#17-mục-tiêu-hệ-thống)

---

## 1. HỆ THỐNG NẠP TIỀN

### Nguyên tắc
- Người dùng nạp tiền vào tài khoản
- Tiền được cộng vào `balance`
- **KHÔNG** tính giờ ngay lúc nạp tiền
- **KHÔNG** tạo session khi nạp tiền

### Ví dụ
```
balance += amount
```

### API đề xuất
```python
POST /api/customers/{id}/deposit
{
    "amount": 50000
}
```

---

## 2. ĐĂNG NHẬP CLIENT / BẮT ĐẦU PHIÊN CHƠI

### Luồng xử lý

```
USER đăng nhập CLIENT
        │
        ▼
SERVER kiểm tra balance
        │
        ├──► IF balance > 0:
        │         ├── Cho phép đăng nhập
        │         ├── Tạo game session mới
        │         ├── Lưu start_time
        │         ├── Bắt đầu tính thời gian chơi
        │         └── Gắn trạng thái online
        │
        └──► IF balance <= 0:
                  ├── Không cho đăng nhập
                  └── Hiển thị yêu cầu nạp tiền
```

### API đề xuất
```python
POST /api/sessions/start
{
    "customer_id": 1,
    "computer_id": 5
}

Response:
{
    "success": true,
    "session_id": 123,
    "balance": 50000,
    "price_per_hour": 9000,
    "machine_type": "THƯỜNG"
}
```

---

## 3. HỆ THỐNG LOẠI MÁY

| Loại máy | Giá mặc định | Giá/phút |
|----------|--------------|----------|
| **THƯỜNG** | 9.000đ/giờ | 150đ/phút |
| **VIP** | 13.000đ/giờ | ~216.67đ/phút |

### Cấu trúc máy trạm
```python
MAYTRAM:
    - MAMAY: int (PK)
    - TENMAY: str
    - LOAIMAY: "THƯỜNG" | "VIP"
    - TRANGTHAI: "TRỐNG" | "ĐANG SỬ DỤNG" | "BẢO TRÌ" | "KHÓA"
    - IPMAY: str
```

---

## 4. CẤU HÌNH GIÁ TỪ QUẢN TRỊ

### Menu: QUẢN TRỊ HỆ THỐNG → BẢNG GIÁ

### Các trường cấu hình
| Trường | Mô tả |
|--------|--------|
| `MABANGGIA` | Mã bảng giá (auto) |
| `TENBANGGIA` | Tên bảng giá |
| `LOAIMAY` | THƯỜNG / VIP |
| `LOAINGAY` | TẤT CẢ / NGÀY THƯỜNG / CUỐI TUẦN |
| `GIATIEN` | Giá tiền (VNĐ/giờ) |
| `GIOBATDAU` | Giờ bắt đầu áp dụng |
| `GIOKETTHUC` | Giờ kết thúc áp dụng |
| `TRANGTHAI` | ÁP DỤNG / NGỪNG ÁP DỤNG |

---

## 5. LOGIC BẢNG GIÁ

### Hệ thống hỗ trợ
- [x] Giá máy thường
- [x] Giá máy VIP
- [ ] Giá theo khung giờ
- [ ] Giá ngày / đêm
- [ ] Giá khuyến mãi
- [ ] Giá event

### Ví dụ cấu hình

| Khung giờ | Máy THƯỜNG | Máy VIP |
|-----------|------------|---------|
| 08:00 → 18:00 | 9.000đ | 13.000đ |
| 18:00 → 06:00 | 10.000đ | 15.000đ |

---

## 6. KHÔNG HARDCODE GIÁ

### Nguyên tắc
- Giá **PHẢI** lấy từ DATABASE
- **KHÔNG** hardcode trong source code

### Query lấy giá
```sql
SELECT DONGIAGIO
FROM BANGGIA
WHERE LOAIMAY = @current_machine_type
  AND LOAINGAY = @current_day_type
  AND GIOBATDAU <= @current_time
  AND GIOKETTHUC >= @current_time
  AND TRANGTHAI = 'ÁP DỤNG'
ORDER BY LOAINGAY DESC
```

### Ví dụ hàm lấy giá
```python
def get_current_price(machine_type: str) -> float:
    current_time = datetime.now().time()
    day_type = get_day_type()  # NGÀY THƯỜNG / CUỐI TUẦN

    price = db.query("""
        SELECT DONGIAGIO FROM BANGGIA
        WHERE LOAIMAY = ?
          AND LOAINGAY IN (?, 'TẤT CẢ')
          AND GIOBATDAU <= ?
          AND GIOKETTHUC >= ?
          AND TRANGTHAI = 'ÁP DỤNG'
        ORDER BY CASE WHEN LOAINGAY = ? THEN 0 ELSE 1 END
    """, (machine_type, day_type, current_time, current_time, day_type))

    return price or get_default_price(machine_type)
```

---

## 7. TÍNH TIỀN THEO THỜI GIAN THỰC

### Nguyên tắc
- Server chạy realtime timer
- Trừ tiền theo thời gian chơi thực tế
- **KHÔNG** tính giờ phía client

### Tính giá mỗi đơn vị

```python
# Máy THƯỜNG
price_per_hour = 9000
price_per_minute = price_per_hour / 60      # = 150đ/phút
price_per_second = price_per_hour / 3600    # = 2.5đ/giây

# Máy VIP
price_per_hour = 13000
price_per_minute = price_per_hour / 60      # ≈ 216.67đ/phút
price_per_second = price_per_hour / 3600    # ≈ 3.61đ/giây
```

---

## 8. CƠ CHẾ TRỪ TIỀN

### Timer phía SERVER

```python
class SessionTimer:
    def __init__(self, session_id, balance, price_per_second):
        self.session_id = session_id
        self.balance = balance
        self.price_per_second = price_per_second
        self._running = False

    def start(self):
        self._running = True
        self._timer = threading.Timer(1.0, self._tick)
        self._timer.start()

    def _tick(self):
        if not self._running:
            return

        self.balance -= self.price_per_second

        # Check low time warning
        remaining_minutes = int(self.balance / self.price_per_minute)
        if remaining_minutes <= 5 and remaining_minutes > 0:
            self._send_warning(remaining_minutes)

        # Check if out of balance
        if self.balance <= 0:
            self._end_session()
            return

        # Continue timer
        if self._running:
            self._timer = threading.Timer(1.0, self._tick)
            self._timer.start()

    def stop(self):
        self._running = False
```

### Hoặc mỗi phút (đơn giản hơn)
```python
def deduct_minute():
    balance -= price_per_minute
    schedule(60, deduct_minute)
```

---

## 9. CẢNH BÁO 5 PHÚT CUỐI

### Luồng thông báo

```
balance còn <= 5 phút
        │
        ▼
Gửi notification mỗi phút
        │
        ▼
    ┌───┴───┐
    │       │
  5 phút  4 phút
    │       │
  3 phút  2 phút
    │       │
  1 phút  KẾT THÚC
```

### Server gửi notification
```python
socket.emit("low_time_warning", {
    "remaining_minutes": 5,
    "remaining_balance": 750
})

socket.emit("low_time_warning", {
    "remaining_minutes": 4,
    "remaining_balance": 600
})

# ... cho đến 1 phút
```

### Client nhận và hiển thị
```javascript
socket.on("low_time_warning", (data) => {
    showWarning(`Còn ${data.remaining_minutes} phút sử dụng`);
});
```

---

## 10. HẾT TIỀN

### Khi `balance <= 0`:

#### SERVER thực hiện
- [ ] Dừng phiên chơi
- [ ] End session
- [ ] Disconnect client
- [ ] Kick khỏi game
- [ ] Văng ra màn hình đăng xuất fullscreen
- [ ] Khóa sử dụng máy (TRANGTHAI = "TRỐNG")

#### CLIENT hiển thị
```
╔════════════════════════════════════════╗
║                                        ║
║   ⏰ TÀI KHOẢN ĐÃ HẾT THỜI GIAN       ║
║                                        ║
║   Vui lòng nạp thêm tiền để tiếp     ║
║   tục sử dụng dịch vụ.               ║
║                                        ║
║   ──────────────────────────────       ║
║   [  NẠP TIỀN NGAY  ]                 ║
║                                        ║
╚════════════════════════════════════════╝
```

---

## 11. ĐĂNG NHẬP LẠI

### Sau khi user nạp thêm tiền

```
User nạp thêm tiền (balance tăng)
        │
        ▼
User phải ĐĂNG XUẤT
        │
        ▼
User đăng nhập lại CLIENT
        │
        ▼
Hệ thống tạo SESSION MỚI
        │
        ▼
Bắt đầu tính giờ lại
```

### Nguyên tắc
- **KHÔNG** tiếp tục session cũ
- Mỗi lần login = session mới
- Session cũ được lưu vào lịch sử

---

## 12. KẾT THÚC SESSION

### Trigger kết thúc

| Trigger | Mô tả |
|---------|--------|
| `logout` | User tự logout |
| `disconnect` | Mất kết nối mạng |
| `shutdown` | Tắt máy client |
| `out_of_balance` | Hết tiền |
| `admin_kick` | Admin kick user |

### Server xử lý khi kết thúc

```python
def end_session(session_id):
    session = get_session(session_id)

    # Tính toán
    end_time = datetime.now()
    duration = end_time - session.start_time
    duration_minutes = duration.total_seconds() / 60
    total_cost = duration_minutes * session.price_per_hour / 60

    # Cập nhật database
    update("PHIENCHOI", {
        "THOIGIANKETTHUC": end_time,
        "TONGTHOIGIANPHUT": duration_minutes,
        "DONGIAGIO": session.price_per_hour,
        "THANHTIEN": total_cost,
        "TRANGTHAI": "ĐÃ KẾT THÚC"
    }, "MAPHIEN = ?", session_id)

    # Cập nhật máy
    update("MAYTRAM", {
        "TRANGTHAI": "TRỐNG"
    }, "MAMAY = ?", session.computer_id)

    # Trừ tiền khách hàng (nếu chưa trừ realtime)
    deduct_balance(session.customer_id, total_cost)
```

---

## 13. DATABASE ĐỀ XUẤT

### 13.1 Bảng KHACHHANG (Users)

```sql
CREATE TABLE KHACHHANG (
    MAKHACHHANG INT IDENTITY(1,1) PRIMARY KEY,
    HOTEN NVARCHAR(100) NOT NULL,
    SODIENTHOAI VARCHAR(15) UNIQUE,
    TENDANGNHAP VARCHAR(50) UNIQUE,
    MATKHAU VARCHAR(255),
    SODU DECIMAL(18,2) NOT NULL DEFAULT 0,
    LOAIKHACH NVARCHAR(30) NOT NULL DEFAULT N'THƯỜNG',
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'HOẠT ĐỘNG',
    NGAYTAO DATETIME NOT NULL DEFAULT GETDATE(),

    CONSTRAINT CK_SODU CHECK (SODU >= 0)
);
GO
```

### 13.2 Bảng MAYTRAM (Computers)

```sql
CREATE TABLE MAYTRAM (
    MAMAY INT IDENTITY(1,1) PRIMARY KEY,
    TENMAY NVARCHAR(50) NOT NULL UNIQUE,
    LOAIMAY NVARCHAR(20) NOT NULL,  -- THƯỜNG, VIP
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'TRỐNG',
    VITRI NVARCHAR(100),
    IPMAY VARCHAR(15),
    GHICHU NVARCHAR(255),
    NGAYTAO DATETIME NOT NULL DEFAULT GETDATE(),

    CONSTRAINT CK_LOAIMAY CHECK (LOAIMAY IN (N'THƯỜNG', N'VIP')),
    CONSTRAINT CK_TRANGTHAI CHECK (TRANGTHAI IN (N'TRỐNG', N'ĐANG SỬ DỤNG', N'BẢO TRÌ', N'KHÓA'))
);
GO
```

### 13.3 Bảng BANGGIA (Pricing)

```sql
CREATE TABLE BANGGIA (
    MABANGGIA INT IDENTITY(1,1) PRIMARY KEY,
    TENBANGGIA NVARCHAR(100) NOT NULL,
    LOAIMAY NVARCHAR(20) NOT NULL,
    LOAINGAY NVARCHAR(30) NOT NULL DEFAULT N'TẤT CẢ',
    GIOBATDAU TIME NOT NULL DEFAULT '00:00:00',
    GIOKETTHUC TIME NOT NULL DEFAULT '23:59:59',
    DONGIAGIO DECIMAL(18,2) NOT NULL,
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'ÁP DỤNG',

    CONSTRAINT CK_BANGGIA_LOAIMAY CHECK (LOAIMAY IN (N'THƯỜNG', N'VIP')),
    CONSTRAINT CK_BANGGIA_LOAINGAY CHECK (LOAINGAY IN (N'TẤT CẢ', N'NGÀY THƯỜNG', N'CUỐI TUẦN')),
    CONSTRAINT CK_BANGGIA_DONGIA CHECK (DONGIAGIO >= 0)
);
GO

-- Dữ liệu mặc định
INSERT INTO BANGGIA (TENBANGGIA, LOAIMAY, LOAINGAY, DONGIAGIO) VALUES
    (N'Máy thường - Tiêu chuẩn', N'THƯỜNG', N'TẤT CẢ', 9000),
    (N'Máy VIP - Tiêu chuẩn', N'VIP', N'TẤT CẢ', 13000);
GO
```

### 13.4 Bảng PHIENCHOI (Sessions)

```sql
CREATE TABLE PHIENCHOI (
    MAPHIEN INT IDENTITY(1,1) PRIMARY KEY,
    MAKHACHHANG INT NULL,
    MAMAY INT NOT NULL,
    LOAIMAY NVARCHAR(20) NOT NULL,
    THOIGIANBATDAU DATETIME NOT NULL DEFAULT GETDATE(),
    THOIGIANKETTHUC DATETIME NULL,
    TONGTHOIGIANPHUT INT NOT NULL DEFAULT 0,
    DONGIAGIO DECIMAL(18,2) NOT NULL,
    THANHTIEN DECIMAL(18,2) NOT NULL DEFAULT 0,
    TRANGTHAI NVARCHAR(30) NOT NULL DEFAULT N'ĐANG CHƠI',

    CONSTRAINT FK_PHIENCHOI_KHACHHANG FOREIGN KEY (MAKHACHHANG) REFERENCES KHACHHANG(MAKHACHHANG),
    CONSTRAINT FK_PHIENCHOI_MAYTRAM FOREIGN KEY (MAMAY) REFERENCES MAYTRAM(MAMAY),
    CONSTRAINT CK_PHIENCHOI_TRANGTHAI CHECK (TRANGTHAI IN (N'ĐANG CHƠI', N'ĐÃ KẾT THÚC', N'ĐÃ HỦY'))
);
GO

CREATE INDEX IX_PHIENCHOI_MAMAY_TRANGTHAI ON PHIENCHOI(MAMAY, TRANGTHAI);
CREATE INDEX IX_PHIENCHOI_MAKHACHHANG ON PHIENCHOI(MAKHACHHANG);
GO
```

### 13.5 Bảng NHATKYHETHONG (System Logs)

```sql
CREATE TABLE NHATKYHETHONG (
    MANHATKY INT IDENTITY(1,1) PRIMARY KEY,
    HANHDONG NVARCHAR(100) NOT NULL,
    DOITUONG NVARCHAR(100),
    MADOITUONG INT NULL,
    THOIGIAN DATETIME NOT NULL DEFAULT GETDATE(),
    NOIDUNG NVARCHAR(500)
);
GO
```

---

## 14. FLOW HOẠT ĐỘNG TỔNG

```
┌─────────────────────────────────────────────────────────────────────┐
│                           ADMIN                                      │
│                                                                      │
│  Tạo bảng giá (BANGGIA)                                             │
│         │                                                             │
│         ▼                                                             │
│  ┌─────────────┐                                                      │
│  │ BANGGIA DB  │                                                      │
│  └─────────────┘                                                      │
└─────────────────────────────────────────────────────────────────────┘
         │
         │ nạp tiền
         ▼
┌─────────────────────────────────────────────────────────────────────┐
│                          USER                                        │
│                                                                      │
│  ┌───────────┐     balance += 50.000đ                               │
│  │ NẠP TIỀN  │──────────┐                                           │
│  └───────────┘          │                                            │
│                        ▼                                            │
│                 ┌─────────────┐                                      │
│                 │   SODU > 0   │                                     │
│                 └─────────────┘                                      │
│                        │                                            │
│                        ▼                                            │
│                 ┌─────────────┐                                      │
│                 │ ĐĂNG NHẬP   │                                     │
│                 │   CLIENT     │                                     │
│                 └─────────────┘                                      │
│                        │                                            │
│                        ▼                                            │
│  ┌───────────────────────────────────────────────────────────────┐   │
│  │                    SERVER                                      │   │
│  │                                                                │   │
│  │  1. Kiểm tra balance                                          │   │
│  │  2. Lấy giá từ BANGGIA theo loại máy                         │   │
│  │  3. Tạo PHIENCHOI mới                                         │   │
│  │  4. Cập nhật MAYTRAM = ĐANG SỬ DỤNG                          │   │
│  │  5. Bật timer trừ tiền                                        │   │
│  │                                                                │   │
│  │       ┌──────────────────────────────────┐                     │   │
│  │       │        REALTIME TIMER            │                     │   │
│  │       │                                  │                     │   │
│  │       │  balance -= price_per_second     │                     │   │
│  │       │  balance -= 2.5đ/giây (THƯỜNG)  │                     │   │
│  │       │  balance -= 3.61đ/giây (VIP)     │                     │   │
│  │       │                                  │                     │   │
│  │       │  IF balance <= 5 phút:           │                     │   │
│  │       │     Gửi cảnh báo mỗi phút        │                     │   │
│  │       │                                  │                     │   │
│  │       │  IF balance <= 0:                │                     │   │
│  │       │     END SESSION                  │                     │   │
│  │       │     KICK CLIENT                  │                     │   │
│  │       └──────────────────────────────────┘                     │   │
│  └───────────────────────────────────────────────────────────────┘   │
│                        │                                            │
│                        ▼                                            │
│  ┌───────────────────────────────────────────────────────────────┐   │
│  │                    CLIENT                                      │   │
│  │                                                                │   │
│  │  [ Playing Game... ]                                          │   │
│  │       │                                                      │   │
│  │       ▼                                                      │   │
│  │  ⏰ Còn 5 phút ──► Cảnh báo mỗi phút                         │   │
│  │       │                                                      │   │
│  │       ▼                                                      │   │
│  │  💸 HẾT TIỀN ──► KICK ra màn hình logout                     │   │
│  │                                                                │   │
│  └───────────────────────────────────────────────────────────────┘   │
│                        │                                            │
│                        │ nạp thêm tiền + login lại
│                        ▼                                            │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 15. YÊU CẦU QUAN TRỌNG CHO CURSOR

### 15.1 Kiến trúc tách biệt

```
┌─────────────┐     ┌─────────────┐
│   CLIENT    │────▶│   SERVER    │
│  (Game UI)  │◀────│  (Backend)  │
└─────────────┘     └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
              ▼            ▼            ▼
      ┌───────────┐ ┌───────────┐ ┌───────────┐
      │ Billing    │ │ Session   │ │ Database  │
      │ Service    │ │ Manager   │ │ Repository│
      └───────────┘ └───────────┘ └───────────┘
```

### 15.2 Realtime

- [ ] Sử dụng **WebSocket** hoặc **Socket.IO**
- [ ] Timer chạy **SERVER SIDE**
- [ ] Client chỉ nhận dữ liệu realtime

### 15.3 Bảo mật

- [ ] **KHÔNG** tính giờ phía client
- [ ] **KHÔNG** gửi giá cho client (chỉ server biết)
- [ ] Client chỉ nhận `remaining_balance` để hiển thị

### 15.4 Session

- [ ] Lưu lịch sử đầy đủ
- [ ] Khi đổi giá → session cũ **vẫn giữ giá cũ**
- [ ] Balance <= 0 → kick **ngay lập tức**

### 15.5 Kết nối

- [ ] Mất kết nối → **auto end session**
- [ ] Reconnect → tạo session mới

### 15.6 Mở rộng (Roadmap)

- [ ] Giá ngày / đêm
- [ ] Combo giờ (mua 3 giờ tặng 1 giờ)
- [ ] Happy hour
- [ ] VIP member discount
- [ ] Giảm giá event

---

## 16. GIAO DIỆN QUẢN TRỊ ĐÃ CÓ

### Menu hiện tại

```
🏠 Trang chủ
├── 📊 Quản lý máy
├── 👥 Quản lý khách hàng
├── 🎮 Phiên chơi
├── 🍔 Dịch vụ & gọi món
├── 🎯 Quản lý game
├── 🧾 Quản lý hóa đơn
├── ⚙️ Quản trị hệ thống
│   ├── 👤 Tài khoản
│   ├── ⏰ Cấu hình giờ
│   ├── 💰 Bảng giá        ← CẦN HOÀN THIỆN
│   ├── 🔧 Cấu hình hệ thống
│   └── 📋 Nhật ký hệ thống
├── 📈 Báo cáo thống kê
├── 🎁 Khuyến mãi
└── 📜 Lịch sử giao dịch
```

### Tính năng trong BẢNG GIÁ (đã implement)

- [x] Thêm bảng giá
- [x] Sửa bảng giá
- [x] Xóa bảng giá
- [x] Cấu hình giá theo loại máy
- [ ] Cấu hình giá theo khung giờ
- [ ] Bật/tắt bảng giá
- [x] Hiển thị danh sách bảng giá

---

## 17. MỤC TIÊU HỆ THỐNG

### Tính năng cốt lõi
- ✅ Tính tiền chính xác realtime
- ✅ Không gian lận client
- ✅ Quản lý phòng máy internet/game cafe

### Mở rộng
- [ ] Hỗ trợ mở rộng lớn (combo, khuyến mãi, event)
- [ ] Hệ thống ổn định như cyber thực tế

### So sánh với hệ thống thực tế

| Tính năng | Cyber thực tế | Hệ thống này |
|-----------|---------------|--------------|
| Nạp tiền trước | ✅ | ✅ |
| Trừ tiền realtime | ✅ | ✅ |
| Cảnh báo 5 phút | ✅ | ✅ |
| Kick khi hết tiền | ✅ | ✅ |
| Đăng nhập lại | ✅ | ✅ |
| Không hardcode giá | ❌ | ✅ |

---

## CHECKLIST TRIỂN KHAI

### Phase 1: Database & Config (✅ Hoàn thành)
- [x] Cập nhật BANGGIA thêm TENBANGGIA
- [x] Thêm dữ liệu mặc định 9k/13k
- [x] Fix template và repository
- [x] Tạo script UPDATE_BANGGIA.sql

### Phase 2: Nạp tiền (Chưa implement - sẽ làm sau)
- [ ] API nạp tiền cập nhật SODU
- [ ] Giao diện nạp tiền
- [ ] Log nạp tiền

### Phase 3: Session Management - Phiên chơi (✅ Hoàn thành)
- [x] SessionRepository - get_active_sessions với tính realtime
- [x] SessionRepository - get_ended_sessions cho lịch sử
- [x] SessionPageController - thêm method get_active_sessions, get_session_history
- [x] PricePageController - thêm method get_current_price
- [x] Giao diện page_playtime.ui - thêm panel chi tiết realtime
- [x] page_logic.py - _setup_playtime_page, _refresh_session_tables
- [x] page_logic.py - _on_start_session, _on_save_start_session, _on_end_session
- [x] Database - Thêm cột LOAIMAY vào PHIENCHOI
- [x] SessionService.start_session - kiểm tra balance, lấy giá từ BANGGIA
- [x] Server auto tạo phiên khi client login
- [x] Server auto kết thúc phiên khi client logout
- [x] Client nhận thông tin phiên chơi từ Server

### Phase 4: Realtime Billing (Chưa implement)
- [ ] Timer trừ tiền server-side
- [ ] Gửi cảnh báo 5 phút cuối
- [ ] Kick client khi hết tiền

### Phase 5: Client Integration (Đang triển khai)
- [x] Client nhận session info khi login
- [ ] Client hiển thị thông tin phiên chơi
- [ ] Client tính tiền realtime (hoặc nhận từ server)
- [ ] Client hiển thị cảnh báo 5 phút

---

## FILES CẦN TẠO MỚI

```
BTL_PY/
├── server/
│   └── app/
│       ├── services/
│       │   ├── session_service.py      # Quản lý phiên chơi
│       │   └── billing_service.py      # Tính tiền realtime
│       ├── repositories/
│       │   └── session_repository.py    # CRUD phiên chơi
│       └── sockets/
│           └── game_socket.py           # WebSocket handler
├── client/
│   └── app/
│       ├── services/
│       │   └── socket_service.py       # Kết nối server
│       └── screens/
│           └── play_screen.py           # Màn hình chơi game
└── docs/
    └── LOGIC_SPEC.md                    # File này
```

---

## LIÊN HỆ & HỖ TRỢ

Nếu có thắc mắc về logic hệ thống, refer file này.
