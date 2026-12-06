# Ghi chú migration cho `Game Cafe System Revamp`

> Tài liệu này mô tả cách các script trong thư mục `BTL_PY/migrations/` mở rộng schema gốc trong [`docs/QLQG.sql`](./QLQG.sql) để hỗ trợ các tính năng mới của bản revamp.
>
> Validates: Requirement 15.2.

Schema gốc (`docs/QLQG.sql`) gồm 13 bảng và **không** bao gồm bảng `MACHINE_TOKEN`. Bản revamp bổ sung đúng ba thay đổi schema; mỗi thay đổi được đóng gói trong một script idempotent dưới `BTL_PY/migrations/`:

| Script | Mục đích | Liên kết yêu cầu |
|---|---|---|
| `001_machine_token.sql` | Tạo bảng `MACHINE_TOKEN` mới (FK tới `MAYTRAM`, unique index trên `TOKEN_HASH`) | Req 4.7, 8.4, 13.1 |
| `002_bcrypt_passwords.py` | Tái băm `KHACHHANG.MATKHAU` bằng bcrypt cost ≥ 12 | Req 13.1 |
| `003_maytram_ipmay.sql` | Bảo đảm cột `MAYTRAM.IPMAY` tồn tại + filtered unique index | Req 8.1, 8.2, 8.4, 15.2 |

Cả ba script đều **idempotent**: chạy lại nhiều lần là an toàn (không lỗi, không ghi đè dữ liệu hợp lệ). Xem [`BTL_PY/migrations/README.md`](../migrations/README.md) cho lệnh chạy chi tiết với `sqlcmd` và `python`.

---

## 1. Migration `MACHINE_TOKEN`

### Bối cảnh

`docs/QLQG.sql` không có bảng nào lưu credential xác thực cho từng máy trạm. Bản revamp yêu cầu mọi kết nối `Realtime_Channel` từ `Client_App` phải mang theo một machine token hợp lệ (Requirement 4.7, 13.1). Đây là cơ chế "provisioning per-machine token": mỗi `MAYTRAM` được cấp một token riêng, lưu ở client dưới dạng plaintext (file token đường dẫn cấu hình qua `.env`), còn server **chỉ lưu hash** SHA-256 của token đó.

### Bảng được thêm

Script `001_machine_token.sql` tạo bảng `MACHINE_TOKEN` với cấu trúc sau:

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| `MATOKEN` | `INT IDENTITY(1,1) PRIMARY KEY` | Khóa chính |
| `MAMAY` | `INT NOT NULL` | FK tới `MAYTRAM(MAMAY)` |
| `TOKEN_HASH` | `VARCHAR(64) NOT NULL` | SHA-256 hex (đúng 64 ký tự) của token plaintext |
| `TRANGTHAI` | `NVARCHAR(20) NOT NULL DEFAULT N'ÁP DỤNG'` | `ÁP DỤNG` hoặc `THU HỒI` |
| `NGAYTAO` | `DATETIME NOT NULL DEFAULT GETUTCDATE()` | Thời điểm cấp token |
| `NGAYTHUHOI` | `DATETIME NULL` | Thời điểm thu hồi (nếu có) |

Script đồng thời tạo:

- `FK_MACHINE_TOKEN_MAYTRAM` — ràng buộc khóa ngoại tới `MAYTRAM(MAMAY)`.
- `CK_MACHINE_TOKEN_TRANGTHAI` — chỉ chấp nhận hai trạng thái `ÁP DỤNG` / `THU HỒI` (đồng bộ vocabulary với `BANGGIA`).
- `CK_MACHINE_TOKEN_HASH_LEN` — bắt buộc `LEN(TOKEN_HASH) = 64`.
- `CK_MACHINE_TOKEN_NGAYTHUHOI` — `NGAYTHUHOI` phải `NULL` hoặc `>= NGAYTAO`.
- `UX_MACHINE_TOKEN_HASH` — unique index trên `TOKEN_HASH`.
- `IX_MACHINE_TOKEN_MAMAY_TRANGTHAI` — index hỗ trợ truy vấn `verify_machine_token`.

### Provisioning per-machine token

Token được cấp và quản lý qua `AuthService` (file `BTL_PY/server/app/services/auth_service.py`):

1. `issue_machine_token(mamay)` sinh `TOKEN_BYTES = 32` bytes ngẫu nhiên (`secrets.token_hex(32)` → 64 hex chars), tính `sha256` rồi `INSERT` vào `MACHINE_TOKEN` với `TRANGTHAI = 'ÁP DỤNG'`. Hàm trả về **plaintext** token cho người vận hành chép xuống máy client một lần duy nhất.
2. Plaintext token được ghi vào file đường dẫn bởi `ClientConfig.machine_token_path` (cấu hình trong `.env` của client). Client refuse to start nếu file thiếu (`validate_token_file` trả về exit code 2 — Requirement 12.2).
3. Khi client mở Socket.IO, client gửi `auth={"machine_token": "<plaintext>"}`; server gọi `verify_machine_token(token)` tính SHA-256 và tra trong `MACHINE_TOKEN`, chỉ chấp nhận nếu `TRANGTHAI = 'ÁP DỤNG'`. Nếu sai/thiếu, server log `CONNECTION_REJECTED` (Requirement 10.3) và đóng kết nối.
4. `revoke_machine_token(mamay)` chuyển trạng thái sang `THU HỒI` và stamp `NGAYTHUHOI = GETUTCDATE()`. Token bị thu hồi sẽ trượt `verify_machine_token` ở lần kết nối kế tiếp.

### Cách áp dụng

```powershell
sqlcmd -S localhost -d QUANLYQUANGAME -E -i BTL_PY/migrations/001_machine_token.sql
```

Sau khi chạy script SQL, dùng `Server_Dashboard` (hoặc một REPL gọi `AuthService.issue_machine_token(mamay)`) để cấp token cho từng máy đã có trong `MAYTRAM`, rồi chép plaintext token vào file của client.

---

## 2. Migration tái băm bcrypt cho `KHACHHANG.MATKHAU`

### Bối cảnh

`docs/QLQG.sql` định nghĩa `KHACHHANG.MATKHAU VARCHAR(255)` nhưng không bắt buộc nội dung là hash. Trên các database hiện có, cột này có thể chứa plaintext hoặc hash yếu. Requirement 13.1 yêu cầu mọi mật khẩu phải được lưu dưới dạng bcrypt với **cost factor ≥ 12**.

### Việc cần thực hiện

Script `002_bcrypt_passwords.py` chạy một lần, lặp qua mọi dòng `KHACHHANG` có `MATKHAU IS NOT NULL`:

- Bỏ qua dòng đã có hash bcrypt hợp lệ (prefix `$2a$`, `$2b$`, `$2y$`) — đảm bảo idempotency.
- Với các dòng còn lại, gọi `bcrypt.hashpw(plain, bcrypt.gensalt(rounds=12))` rồi `UPDATE KHACHHANG SET MATKHAU = ? WHERE MAKHACHHANG = ?` qua tham số hóa (`pyodbc`, không string-format SQL — Requirement 13.2).
- In tổng số dòng đã cập nhật khi kết thúc.

Cấu trúc cột `MATKHAU VARCHAR(255)` **không thay đổi**: 255 ký tự dư sức chứa hash bcrypt (60 ký tự).

### Cách lưu mật khẩu mới sau khi migration

- Kể từ thời điểm script chạy xong, mọi `set_password(makhachhang, plain)` đều ghi `bcrypt.hashpw(plain, gensalt(rounds=12))` (xem `BCRYPT_ROUNDS = 12` trong `auth_service.py`).
- `verify_customer(username, password)` đọc `KHACHHANG.MATKHAU`, kiểm tra prefix bcrypt qua `_looks_like_bcrypt`, rồi gọi `bcrypt.checkpw(plain, stored)`.

### Hành vi với mật khẩu legacy chưa được rehash

`AuthService.verify_customer` **không tự upgrade-on-login**. Khi gặp một dòng `MATKHAU` không khớp prefix bcrypt, hàm trả về `CustomerAuthResult(False, ..., reason="INVALID_PASSWORD")` chứ không cố băm tại chỗ. Lý do: thiết kế giữ trách nhiệm rehash tập trung ở migration script duy nhất, tránh side-effect ghi DB trong đường dẫn xác thực và tránh nguy cơ chấp nhận một plaintext không bao giờ nên tồn tại trên server production.

> **Hệ quả vận hành:** phải chạy `python BTL_PY/migrations/002_bcrypt_passwords.py` **trước khi** mở `Realtime_Channel` cho khách. Bỏ qua bước này sẽ làm mọi tài khoản legacy không thể đăng nhập, kể cả khi mật khẩu đúng. Sau đó người vận hành có thể dùng `set_password` để đặt lại mật khẩu cho từng khách nếu cần.

### Cách chạy

```powershell
python BTL_PY/migrations/002_bcrypt_passwords.py
```

Script sử dụng `server.database.db.get_connection()`, vì vậy `.env` của server (DSN, credentials) phải được cấu hình đúng trước khi chạy. Idempotent: chạy lại lần 2 không update dòng nào (mọi hash đã ở dạng bcrypt).

---

## 3. Migration cột `MAYTRAM.IPMAY`

### Bối cảnh

`docs/QLQG.sql` định nghĩa bảng `MAYTRAM` với các cột `MAMAY, TENMAY, LOAIMAY, TRANGTHAI, VITRI, GHICHU, NGAYTAO` — **không** có cột `IPMAY`. Tuy nhiên `LOGIC_SPEC.md §13.2` và `requirements.md` (Req 8.1, 8.2, 8.7, 8.8) yêu cầu mỗi máy trạm phải có IP Radmin VPN để `VPN_Detector.resolve_ip` ánh xạ IP nguồn của kết nối Socket.IO sang `MAMAY`.

### Thay đổi schema

Script `003_maytram_ipmay.sql` áp dụng các thay đổi sau lên bảng `MAYTRAM` một cách idempotent:

- Nếu cột `IPMAY` chưa tồn tại (`sys.columns` trả empty cho `dbo.MAYTRAM.IPMAY`):
  ```sql
  ALTER TABLE MAYTRAM ADD IPMAY VARCHAR(45) NULL;
  ```
  Kiểu `VARCHAR(45)` đủ chứa cả IPv4 (`xxx.xxx.xxx.xxx`) và IPv6 đầy đủ. Cho phép `NULL` để các máy *pending registration* (chưa được operator confirm) vẫn tồn tại trong `MAYTRAM` mà không vi phạm constraint.
- Nếu chưa có index `UX_MAYTRAM_IPMAY`, tạo **filtered unique index**:
  ```sql
  CREATE UNIQUE INDEX UX_MAYTRAM_IPMAY ON MAYTRAM(IPMAY) WHERE IPMAY IS NOT NULL;
  ```
  Filtered (`WHERE IPMAY IS NOT NULL`) cho phép nhiều dòng có `IPMAY = NULL` (pending) cùng tồn tại, nhưng đảm bảo mọi IP non-NULL là duy nhất — điều kiện cần để `VPN_Detector.resolve_ip(ip)` luôn trả về tối đa một `MAMAY`.

### Cách backfill IP cho các máy đang có

Sau khi chạy script, mọi dòng `MAYTRAM` cũ có `IPMAY = NULL`. Có hai cách để backfill:

1. **Backfill thủ công, một lần (khuyến nghị cho cafe đã vận hành)**
   Cập nhật trực tiếp qua SQL với IP Radmin VPN đã biết của từng máy:
   ```sql
   UPDATE MAYTRAM SET IPMAY = '26.10.0.11' WHERE TENMAY = N'PC-01';
   UPDATE MAYTRAM SET IPMAY = '26.10.0.12' WHERE TENMAY = N'PC-02';
   -- ... lặp cho từng máy
   ```
   Hoặc qua màn hình **Machines** trong `Server_Dashboard` (Requirement 8.7): chọn máy, mở detail panel, chỉnh field `VPN IP`, lưu — sẽ gọi `MachineRegistry.update_ip(mamay, ip)`.

2. **Backfill tự động qua pending registration (khuyến nghị cho deploy mới)**
   Để `IPMAY` ở `NULL`, sau đó khởi động `Client_App` ở từng máy trạm:
   - `VPN_Detector` đọc IP nguồn từ kết nối Socket.IO (`environ['REMOTE_ADDR']`).
   - Nếu không tìm được dòng `MAYTRAM` nào có `IPMAY = ip`, `vpn_detector.upsert_pending(ip, default_name)` tạo dòng *pending* và phát đúng một sự kiện `pending_registration` lên `/operator` namespace (Requirement 8.3).
   - Operator confirm trong `Server_Dashboard` → `MachineRegistry.confirm_pending(ip, tenmay, loaimay)` lưu mapping IP → MAMAY vào `MAYTRAM.IPMAY` (Requirement 8.4).

Trong cả hai cách, filtered unique index `UX_MAYTRAM_IPMAY` ngăn việc gán cùng một IP cho hai máy khác nhau.

### Hiển thị sau migration

`MachinesPage` (`Server_Dashboard`) luôn render cột **IPMAY** cho mọi dòng, kể cả khi registry rỗng — placeholder rỗng được hiển thị thay vì ẩn cột (Requirement 8.7, 8.8 / Property 19).

### Cách áp dụng

```powershell
sqlcmd -S localhost -d QUANLYQUANGAME -E -i BTL_PY/migrations/003_maytram_ipmay.sql
```

Idempotent: chạy lại không tạo trùng cột, không tạo trùng index.

---

## Thứ tự chạy được khuyến nghị

```powershell
# 1. Schema cho machine tokens và cột IP
sqlcmd -S localhost -d QUANLYQUANGAME -E -i BTL_PY/migrations/001_machine_token.sql
sqlcmd -S localhost -d QUANLYQUANGAME -E -i BTL_PY/migrations/003_maytram_ipmay.sql

# 2. Tái băm mật khẩu khách hàng (sau khi đã cài bcrypt từ server/requirements.txt)
python BTL_PY/migrations/002_bcrypt_passwords.py

# 3. Cấp machine token cho từng máy trong MAYTRAM, sau đó backfill IPMAY
#    (qua Server_Dashboard hoặc UPDATE thủ công).
```

Sau khi cả ba script đã chạy thành công và mỗi máy trạm đã có `IPMAY` + machine token, `Realtime_Channel` có thể được mở cho khách hàng. Nếu bỏ sót bất kỳ bước nào:

| Bỏ sót | Hệ quả |
|---|---|
| `001_machine_token.sql` | `verify_machine_token` luôn lỗi → mọi client bị `CONNECTION_REJECTED`. |
| `002_bcrypt_passwords.py` | Khách hàng legacy không thể login (`INVALID_PASSWORD`). |
| `003_maytram_ipmay.sql` | `VPN_Detector.resolve_ip` không hoạt động → mọi kết nối rơi vào nhánh pending. |
