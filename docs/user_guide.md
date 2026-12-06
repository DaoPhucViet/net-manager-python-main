# Hướng dẫn sử dụng Game Cafe System Revamp

Tài liệu này giải thích **dự án hoạt động thế nào** và **cách dùng sau khi `docker compose up -d`** đã thành công. Nếu chưa deploy, xem [`README.md`](../README.md) ở thư mục gốc trước.

---

## 1. Mô hình tổng quan

Hệ thống gồm 3 thành phần chính:

```
┌──────────────────────┐                            ┌──────────────────────┐
│  Server Dashboard    │   Socket.IO /operator      │                      │
│  (PyQt5, headless    │◄──────────────────────────►│  RealtimeServer      │
│   trong container)   │                            │  (aiohttp+socketio)  │
│                      │                            │                      │
└──────────────────────┘                            │  ┌────────────────┐  │
                                                    │  │ AuthService    │  │
┌──────────────────────┐                            │  │ SessionManager │  │
│  Client App #1       │   Socket.IO /client        │  │ BillingEngine  │  │
│  (PyQt5 trên máy     │◄──────────────────────────►│  │ LockController │  │
│   khách Windows)     │   machine_token + login    │  │ Notification   │  │
└──────────────────────┘                            │  │ OrderService   │  │
                                                    │  │ VPNDetector    │  │
┌──────────────────────┐                            │  │ AnalyticsEngine│  │
│  Client App #N       │                            │  └────────────────┘  │
└──────────────────────┘                            │         │            │
                                                    │         ▼            │
                                                    │   SQL Server         │
                                                    │   (QUANLYQUANGAME)   │
                                                    └──────────────────────┘
```

**Nguyên tắc cốt lõi**: Server là nguồn sự thật duy nhất. Client chỉ render trạng thái Server gửi tới — không tự đếm thời gian, không tự tính tiền.

---

## 2. Luồng nghiệp vụ chính

### 2.1. Khởi động hệ thống

Sau `docker compose up -d`:

1. SQL Server lên, healthcheck pass.
2. `db-init` tạo DB `QUANLYQUANGAME`, áp `docs/QLQG.sql` (13 bảng), chạy 3 migration → exit 0.
3. `server` container start: `qasync` loop, dựng repo/service, `RealtimeServer` listen `0.0.0.0:9999`, MainWindow render headless.

### 2.2. Đăng ký một máy Client mới

1. Cài Radmin VPN trên máy Client, join network của Server, ghi nhớ VPN IP (ví dụ `26.10.20.31`).
2. Mở Client App lần đầu — chưa có token → exit code 2.
3. Operator vào Server Dashboard → Machines page → thấy dòng **pending registration** (do `VPNDetector` vừa nhận kết nối từ IP lạ) → đặt `TENMAY`, `LOAIMAY`, confirm → ghi `MAYTRAM.IPMAY = 26.10.20.31`.
4. Operator click **Issue machine token** cho máy đó → server chạy `AuthService.issue_machine_token(mamay)` → sinh 64-hex plaintext, lưu SHA-256 vào bảng `MACHINE_TOKEN`, hiển thị **một lần duy nhất**.
5. Copy plaintext token vào file trên máy Client (ví dụ `C:\GameCafe\machine_token.txt`), sửa `client/config/.env`:
   ```ini
   RT_HOST=<VPN IP của Server>
   RT_PORT=9999
   MACHINE_TOKEN_PATH=C:\GameCafe\machine_token.txt
   ```
6. Khởi động lại Client App → kết nối Socket.IO `/client` namespace với `auth={"machine_token": "..."}` → server verify hash, accept → màn hình lock screen hiện ra.

### 2.3. Khách đăng nhập và chơi

1. Operator tạo tài khoản khách: Customers page → Add → nhập tên, SDT, username, password → ghi vào `KHACHHANG` với `MATKHAU` đã bcrypt(rounds=12).
2. Nạp tiền: chọn khách → Recharge → nhập số tiền → cộng vào `KHACHHANG.SODU`.
3. Khách trên máy Client: bấm Login trên lock screen → nhập username/password → server `AuthService.verify_customer` → nếu OK:
   - `SessionManager.start_session(makhachhang, mamay)` tạo dòng `PHIENCHOI` mới với `TRANGTHAI='ĐANG CHƠI'`, **đóng băng** `DONGIAGIO` từ `BANGGIA` (giá vào thời điểm bắt đầu phiên).
   - `BillingEngine` start một coroutine timer: mỗi giây trừ `DONGIAGIO/3600` từ `SODU` của khách, push `playtime_update` (elapsed, remaining_balance) về Client.
   - Lock screen tắt, in-session panel hiện: số dư, thời gian đã chơi, nút **Order**, **Support**, **Logout**.

### 2.4. Tính năng trong phiên

- **Order F&B**: Client gửi `order_request` → `OrderService` ghi `DONDICHVU` + `CHITIETDONDICHVU` → trừ tiền (nếu thanh toán bằng số dư) → ack `order_response` → operator thấy ngay trên Services page.
- **Support**: Client gửi `support_request` → `SupportService` log → operator thấy badge thông báo.
- **Low time warning**: Khi `SODU` còn dưới ngưỡng (5 phút chơi), `BillingEngine` push `low_time_warning`.
- **Hết tiền**: `SODU = 0` → `BillingEngine` gọi `SessionManager.end_session(force=True)` → ghi `HOADON` + `CHITIETHOADON`, bắn `force_logout` về Client → Client clear context, về lock screen.

### 2.5. Operator điều khiển từ xa

Trên Machines page, click vào card máy → detail panel → các nút:

- **Lock**: gửi `lock` → Client hiện lock screen, chặn Alt+Tab/Win/Esc.
- **Unlock**: ngược lại.
- **Force logout**: kết phiên ngay, ghi `HOADON`.
- **Force fullscreen**: ép Client kéo cửa sổ về fullscreen (chống thoát).
- **Send notification**: nhập tiêu đề + nội dung → toast hiện trên Client ≥ 5s.

Mọi lệnh đi qua `/operator` namespace, có `command_id` và chờ `command_ack` từ Client trong 5s; quá thời gian → log `COMMAND_TIMEOUT` vào `NHATKYHETHONG`.

### 2.6. Khách logout bình thường

Bấm Logout → Client gửi `logout_request` → `SessionManager.end_session(makhachhang)` → tính tổng tiền chính xác từ `start_time` đến `end_time` × `DONGIAGIO`, **finalise** vào `HOADON`/`CHITIETHOADON` → ack về Client → về lock screen.

---

## 3. Hướng dẫn sử dụng cụ thể sau khi deploy

### 3.1. Truy cập Server Dashboard

Vì Server chạy headless trong container (Xvfb + offscreen), hiện không có GUI hiển thị ra ngoài. Có 2 cách dùng dashboard:

**Cách A — Chạy dashboard từ host máy operator (khuyến nghị)**

Server container chỉ giữ vai trò realtime backend. Trên máy operator (Windows) cài Python 3.11 + `pip install -r server/requirements.txt`, sau đó chạy:

```powershell
$env:DB_DSN = "DRIVER={ODBC Driver 18 for SQL Server};SERVER=<host_IP>,1433;DATABASE=QUANLYQUANGAME;UID=sa;PWD=<password>;Encrypt=yes;TrustServerCertificate=yes;"
$env:RT_HOST = "0.0.0.0"
$env:RT_PORT = "9999"
python run_server.py
```

Lúc này dashboard PyQt5 mở native trên Windows, kết nối cùng SQL Server và phục vụ realtime cho client. **Tắt service `server` trong compose** để tránh hai server bind cùng port:

```bash
docker compose stop server
```

**Cách B — Dùng VNC/RDP vào container** (phức tạp, không khuyến nghị)

Đổi `Dockerfile` cài thêm `x11vnc`, `xvfb`, expose port VNC. Bỏ qua nếu không cần.

> Ghi chú: Hiện tại setup container thiên về production-style nơi server chạy headless 24/7 và chỉ phục vụ realtime; operator dùng dashboard từ máy riêng. Nếu muốn dashboard hiển thị trên màn hình server, bỏ Docker và chạy `python run_server.py` trực tiếp.

### 3.2. Tạo dữ liệu seed lần đầu

Sau khi `db-init` xong, DB rỗng. Cần tạo:

```bash
# Vào shell SQL Server (hoặc dùng sqlcmd từ host)
docker compose exec sqlserver /opt/mssql-tools18/bin/sqlcmd \
    -S localhost -U sa -P "$MSSQL_SA_PASSWORD" -C -d QUANLYQUANGAME
```

```sql
-- Bảng giá: 5000đ/giờ thường, 8000đ/giờ VIP, áp dụng 24/7
INSERT INTO BANGGIA (LOAIMAY, GIOBATDAU, GIOKETTHUC, DONGIAGIO, TRANGTHAI)
VALUES (N'THƯỜNG', '00:00', '23:59', 5000, N'ÁP DỤNG'),
       (N'VIP',     '00:00', '23:59', 8000, N'ÁP DỤNG');

-- Một vài máy mẫu
INSERT INTO MAYTRAM (TENMAY, LOAIMAY, TRANGTHAI, VITRI)
VALUES (N'PC-01', N'THƯỜNG', N'TRỐNG', N'Khu A'),
       (N'PC-02', N'THƯỜNG', N'TRỐNG', N'Khu A'),
       (N'VIP-01', N'VIP',   N'TRỐNG', N'Khu B');

-- Một dịch vụ F&B
INSERT INTO DICHVU (TENDICHVU, LOAI, DONGIA, TRANGTHAI)
VALUES (N'Cafe đen', N'NƯỚC', 15000, N'ÁP DỤNG'),
       (N'Mì xào',   N'ĐỒ ĂN', 25000, N'ÁP DỤNG');
```

### 3.3. Cấp tài khoản khách đầu tiên

Cách dễ nhất là dùng Customers page trên dashboard (chạy theo cách A ở 3.1). Nếu cần script tự động:

```bash
docker compose exec server python -c "
import asyncio
from server.app.repositories import KhachhangRepo, MachineTokenRepo
from server.app.services.auth_service import AuthService
from server.database.db import Database

async def main():
    db = Database()
    auth = AuthService(KhachhangRepo(db), MachineTokenRepo(db))
    # Insert khách qua repo (xem KhachhangRepo.insert)
    # rồi auth.set_password(makhachhang, 'plaintext')
    pass

asyncio.run(main())
"
```

### 3.4. Quy trình vận hành hàng ngày

| Việc | Thao tác |
|---|---|
| Khách vào quán | Operator dẫn ra máy trống, hoặc khách tự đăng nhập nếu đã có account |
| Nạp tiền | Customers page → Recharge |
| Xem máy nào đang dùng | Machines page (card đổi màu theo `TRANGTHAI`) |
| Xem doanh thu hôm nay/tháng này | Revenue page |
| Xem ai đang chơi, mất bao tiền | Sessions page (refresh ≤5s) |
| Khoá máy bảo trì | Click card → Lock |
| Đuổi khách phá quy định | Click card → Force logout |
| Gửi thông báo "10 phút nữa đóng cửa" | Notifications → broadcast all |
| Xem thống kê khách hàng VIP | Analytics page → top depositors |
| Xem lịch sử thao tác hệ thống | Activity History page |

### 3.5. Theo dõi & debug

```bash
# Realtime log
docker compose logs -f server

# Backup DB cuối ngày
docker compose exec sqlserver /opt/mssql-tools18/bin/sqlcmd \
    -S localhost -U sa -P "$MSSQL_SA_PASSWORD" -C \
    -Q "BACKUP DATABASE QUANLYQUANGAME TO DISK = '/var/opt/mssql/backup/$(date +%Y%m%d).bak'"
docker cp gamecafe-sqlserver:/var/opt/mssql/backup ./backups
```

### 3.6. Các tình huống thường gặp

| Tình huống | Cách xử lý |
|---|---|
| Mất điện server | `docker compose up -d` lại; `db-init` no-op vì schema còn nguyên trên volume `mssql-data`; client tự reconnect (backoff 2-30s) |
| Client mất kết nối tạm thời | Client tự reconnect; `BillingEngine` server-side **không pause** vì timer chạy độc lập; khi reconnect, client nhận `playtime_update` mới với số liệu chính xác |
| Khách quên password | Operator vào Customers page → Reset password → nhập password mới → server gọi `AuthService.set_password` → bcrypt hash mới |
| Một máy bị treo | Operator click card → Force logout (kết phiên + ghi hoá đơn) → đến reset máy thủ công |
| Token bị lộ | Operator click máy → Revoke token + Issue new token → cập nhật file token mới trên Client |
| Đổi giá giờ vàng | Insert thêm dòng `BANGGIA` mới với `GIOBATDAU`/`GIOKETTHUC` cụ thể, `TRANGTHAI='ÁP DỤNG'`. Phiên đang chơi vẫn dùng giá đã đóng băng; phiên mới sẽ đọc giá mới |

---

## 4. Giới hạn cần biết

- **Client KHÔNG containerised** — phải cài PyQt5 trực tiếp trên máy Windows của khách.
- **Server Dashboard headless trong container** — để có UI cho operator, chạy `python run_server.py` trên máy operator (xem 3.1 cách A).
- **Radmin VPN không thay được**: Server và Client phải cùng mạng phẳng; nếu không có VPN, có thể dùng LAN thật nhưng phải mở firewall port 9999.
- **Thời gian server phải chính xác**: vì `BillingEngine` dùng `time.monotonic()` và `datetime.utcnow()`, máy chạy server cần đồng bộ NTP. Trong container Linux thường OK, trên Windows dev cần kiểm tra.
- **Bcrypt cost 12** ≈ 250ms/login trên CPU thường, không vấn đề ở quy mô vài chục máy.

---

## 5. Sơ đồ tóm tắt một phiên hoàn chỉnh

```
Client                    Server                    DB
  │ socket.connect(auth)    │                        │
  │ ──────────────────────► │ verify_machine_token   │
  │                         │ ─────────────────────► │ SELECT MACHINE_TOKEN
  │ connected_ack           │ ◄───────────────────── │
  │ ◄───────────────────────│                        │
  │                         │                        │
  │ login_request           │                        │
  │ ──────────────────────► │ verify_customer        │
  │                         │ + start_session        │
  │                         │ ─────────────────────► │ INSERT PHIENCHOI
  │ login_response(OK)      │                        │
  │ ◄───────────────────────│ start BillingTimer     │
  │                         │                        │
  │ playtime_update (mỗi 1s)│                        │
  │ ◄───────────────────────│ ─────────────────────► │ UPDATE KHACHHANG.SODU
  │                         │                        │
  │ ... (chơi) ...                                   │
  │                         │                        │
  │ logout_request          │                        │
  │ ──────────────────────► │ end_session            │
  │                         │ ─────────────────────► │ UPDATE PHIENCHOI
  │                         │                        │ INSERT HOADON
  │ logout_ack              │                        │
  │ ◄───────────────────────│                        │
  │ socket.disconnect()     │                        │
```

---

## 6. Liên kết

- Deploy / redeploy: [`README.md`](../README.md)
- Kiến trúc tổng thể, Radmin VPN, message catalogue: [`docs/readme.md`](./readme.md)
- Chi tiết migrations: [`docs/migration_notes.md`](./migration_notes.md)
- Spec yêu cầu: [`.kiro/specs/game-cafe-system-revamp/requirements.md`](../.kiro/specs/game-cafe-system-revamp/requirements.md)
- Spec thiết kế: [`.kiro/specs/game-cafe-system-revamp/design.md`](../.kiro/specs/game-cafe-system-revamp/design.md)
