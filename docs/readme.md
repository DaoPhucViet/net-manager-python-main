# 📚 QUẢN LÝ QUÁN GAME — TÀI LIỆU DỰ ÁN (Revamp)

Tài liệu này mô tả phiên bản **Game Cafe System Revamp**: một bộ Server Dashboard và Client App viết bằng Python 3.11+, PyQt5, kết nối qua Socket.IO trên nền Radmin VPN. Toàn bộ logic nghiệp vụ, tính tiền và quản trị được tập trung trên Server; Client chỉ render trạng thái nhận từ Server.

> **Tài liệu đặc tả:**
> - Yêu cầu chi tiết: [`.kiro/specs/game-cafe-system-revamp/requirements.md`](../.kiro/specs/game-cafe-system-revamp/requirements.md)
> - Thiết kế kỹ thuật: [`.kiro/specs/game-cafe-system-revamp/design.md`](../.kiro/specs/game-cafe-system-revamp/design.md)
> - Kế hoạch triển khai: [`.kiro/specs/game-cafe-system-revamp/tasks.md`](../.kiro/specs/game-cafe-system-revamp/tasks.md)
> - Ghi chú di trú DB: [`docs/migration_notes.md`](./migration_notes.md)
> - Schema gốc: [`docs/QLQG.sql`](./QLQG.sql)

---

## 🧭 1. Tổng quan kiến trúc

```
BTL_PY/
├── server/                    # Server Dashboard + Socket.IO server (mới, revamp)
│   ├── main.py                # Entry point — qasync + RealtimeServer + MainWindow
│   ├── config/
│   │   ├── settings.py        # ServerConfig (đọc .env)
│   │   └── .env.example
│   ├── app/
│   │   ├── controllers/       # Controllers cho từng page của dashboard
│   │   ├── views/             # PyQt5 views, theme.qss, MainWindow, MachineCard...
│   │   ├── services/          # AuthService, SessionManager, BillingEngine,
│   │   │                      # LockController, NotificationService, OrderService,
│   │   │                      # SupportService, VPNDetector, MachineRegistry,
│   │   │                      # PresenceTracker, AnalyticsEngine, LogService
│   │   ├── repositories/      # Một repo cho mỗi bảng (pyodbc, parameterised SQL)
│   │   └── socket/            # RealtimeServer + /client và /operator namespaces
│   ├── database/
│   │   └── db.py              # Connection pool (pyodbc)
│   └── requirements.txt
│
├── client/                    # Client App (refactor từ bản cũ)
│   ├── main.py                # Entry point — validate machine token rồi start
│   ├── config/
│   │   ├── settings.py        # ClientConfig
│   │   └── .env.example
│   └── app/
│       ├── controllers/       # AppController — cầu nối Socket signals ↔ View slots
│       ├── models/
│       │   └── client_state.py    # ClientState — chỉ mutate bởi message Server
│       ├── views/             # LockScreenView, LoginDialog, InSessionPanelView,
│       │                      # KeyBlocker (Win32 LL keyboard hook), theme.qss
│       └── socket/
│           ├── client.py      # SocketClient (python-socketio AsyncClient + Qt signals)
│           └── protocol.py    # Re-export shared.protocol
│
├── shared/                    # Code dùng chung Server ↔ Client
│   ├── constants/
│   │   └── message_types.py   # Liệt kê toàn bộ message type
│   ├── protocol/
│   │   ├── messages.py        # Dataclass `Message(type, data, timestamp)`
│   │   ├── codec.py           # encode/decode + jsonschema validation
│   │   ├── errors.py          # ProtocolError
│   │   └── schemas/           # Một file JSON Schema cho mỗi message type
│   └── auto_discovery.py      # Helper UDP discovery (giai đoạn cũ, optional)
│
├── migrations/                # Script di trú schema
│   ├── 001_machine_token.sql
│   ├── 002_bcrypt_passwords.py
│   └── 003_maytram_ipmay.sql
│
├── tests/                     # pytest + hypothesis
│   ├── unit/
│   ├── property/
│   ├── integration/
│   ├── smoke/
│   └── conftest.py
│
├── docs/                      # Tài liệu (file này)
├── Giaodien/                  # File .ui Qt Designer (giai đoạn thiết kế UI gốc)
├── pytest.ini
├── run_server.py              # Wrapper gọi server/main.py
├── run_client.py              # Wrapper gọi client/main.py
└── requirements.txt
```

### Nguyên tắc thiết kế

| Nguyên tắc | Hệ quả thực tế |
|---|---|
| Server là nguồn sự thật | `BillingEngine` chạy trên Server theo từng coroutine; Client không tự đếm thời gian. |
| Một transport duy nhất | Mọi message realtime đi qua một Socket.IO connection; không có kênh phụ. |
| Protocol có schema | `shared/protocol/codec.py` validate mọi payload bằng JSON Schema. |
| Không tin Client | Mỗi connection xác thực bằng `machine_token`; mọi lệnh chỉ-operator chỉ chấp nhận trên namespace `/operator`. |
| Giá nằm trong DB | `BANGGIA` quyết định mọi giá; rate được "đóng băng" vào `PHIENCHOI.DONGIAGIO` khi mở phiên. |

---

## 🌐 2. Cài đặt Radmin VPN

Hệ thống bắt buộc chạy trên một mạng phẳng giữa máy Server và mọi máy Client. Radmin VPN tạo ra một mạng riêng ảo `26.x.x.x` mà Server và Client coi như cùng LAN.

### 2.1. Cài Radmin VPN trên máy Server

1. Tải Radmin VPN từ trang chính thức: <https://www.radmin-vpn.com/> và cài đặt với quyền admin.
2. Mở Radmin VPN → **Network → Create new network**.
   - **Network name**: ví dụ `gamecafe-prod`
   - **Password**: đặt mật khẩu mạnh, lưu vào nơi an toàn
3. Sau khi tạo, bấm chọn network mới → ghi lại **Network ID** và **Password** (sẽ phát cho từng máy Client).
4. Trên giao diện chính, ghi lại **VPN IP** của máy Server (ví dụ `26.10.20.30`). Đây là `RT_HOST` mà Client dùng để kết nối.

### 2.2. Mở firewall cho cổng Socket.IO

Mặc định Server lắng nghe ở port `9999` (tùy chỉnh trong `server/config/.env` qua `RT_PORT`). Trên Windows Server:

```powershell
# Mở inbound TCP 9999 cho Radmin VPN adapter
New-NetFirewallRule -DisplayName "GameCafe Realtime" `
    -Direction Inbound -Protocol TCP -LocalPort 9999 -Action Allow
```

### 2.3. Cài Radmin VPN trên từng máy Client

1. Cài Radmin VPN trên máy Client.
2. Vào **Network → Join existing network**, nhập **Network ID** và **Password** đã lập ở bước 2.1.
3. Sau khi join, Client phải nhìn thấy IP của Server (ví dụ `26.10.20.30`) trong danh sách network. Thử `ping 26.10.20.30` để xác nhận.
4. Ghi lại **VPN IP** của Client (ví dụ `26.10.20.31`). VPN_Detector trên Server sẽ tự động map IP này sang một dòng trong bảng `MAYTRAM` (qua cột `IPMAY`).

### 2.4. Đăng ký máy lần đầu (auto registration)

Khi Client kết nối lần đầu với một IP chưa có trong `MAYTRAM.IPMAY`:

1. `VPNDetector.upsert_pending` tạo một dòng "pending registration" và phát event `pending_registration` lên namespace `/operator`.
2. Operator vào **Server Dashboard → Machines page**, chọn máy pending → đặt `TENMAY`, `LOAIMAY`, xác nhận.
3. Sau khi xác nhận, `MachineRegistry` ghi `MAYTRAM.IPMAY = <vpn_ip>`. Lần kết nối kế tiếp Client được nhận diện tự động.

### 2.5. Cấp `machine_token` cho Client

Mỗi Client phải có một `machine_token` hợp lệ trước khi kết nối. Quy trình issue:

1. Trên Server Dashboard chạy thao tác **Issue machine token** cho máy `MAMAY` tương ứng.
2. `AuthService.issue_machine_token(mamay)` sinh 32 byte ngẫu nhiên (hex 64 ký tự), lưu **SHA-256 hash** vào bảng `MACHINE_TOKEN` (xem `migrations/001_machine_token.sql`).
3. Plaintext token chỉ hiển thị một lần — copy vào file token của Client, ví dụ `C:\GameCafe\machine_token.txt`.
4. Sửa `client/config/.env` của máy đó:
   ```ini
   RT_HOST=26.10.20.30
   RT_PORT=9999
   MACHINE_TOKEN_PATH=C:\GameCafe\machine_token.txt
   ```
5. Khởi động Client. Nếu file token thiếu hoặc không đọc được, Client sẽ in lỗi và thoát với exit code `2`.

### 2.6. Mất kết nối và tự reconnect

Client sử dụng exponential backoff `delay(n) = clamp(2 * 2^(n-1), 2, 30)` giây (Yêu cầu 4.6). Chỉ cần Radmin VPN trên hai phía vẫn online, Client sẽ tự reconnect và Server không cần can thiệp.

---

## 🔌 3. Realtime Channel

### 3.1. Hai namespace

- `/client`: dành cho `Client_App`. Mỗi connection bắt buộc gửi `auth={"machine_token": "..."}`. Server reject mọi connection không token và ghi `CONNECTION_REJECTED` vào `NHATKYHETHONG`.
- `/operator`: dành cho controller của Server Dashboard chạy cùng tiến trình Server. Mọi lệnh "chỉ operator" (`lock`, `unlock`, `force_logout`, `force_fullscreen`, `notification`) chỉ được dispatch từ namespace này.

### 3.2. Catalogue message

Định nghĩa đầy đủ ở `shared/constants/message_types.py` và schema ở `shared/protocol/schemas/`. Một số message tiêu biểu:

| Type | Hướng | Trường `data` chính |
|---|---|---|
| `register` | C→S | `machine_token`, `client_version` |
| `connected_ack` | S→C | `mamay`, `tenmay`, `pending` |
| `login_request` | C→S | `username`, `password` |
| `login_response` | S→C | `ok`, `reason?`, `maphien?`, `dongiagio?`, `sodu?`, `hoten?` |
| `playtime_update` | S→C | `maphien`, `elapsed_minutes`, `remaining_balance` |
| `low_time_warning` | S→C | `remaining_minutes`, `remaining_balance` |
| `lock` / `unlock` | S→C | `reason?`, `message?` |
| `force_logout` | S→C | `reason` |
| `force_fullscreen` | S→C | (rỗng) |
| `command_ack` | C→S | `command_id`, `status` |
| `order_request` | C→S | `items: [{madichvu, soluong}]` |
| `order_response` | S→C | `madondichvu`, `total`, `status` |
| `support_request` | C→S | `body` |
| `support_ack` | S→C | `ticket_id` |
| `pending_registration` | S→Op | `ip`, `default_name` |
| `machine_status` | S→Op | `mamay`, `status` |

Mỗi message được wrap trong envelope `Message(type, data, timestamp)` với `timestamp` là ISO-8601 UTC.

---

## 🗄️ 4. Database

Schema gốc nằm trong [`docs/QLQG.sql`](./QLQG.sql) (13 bảng SQL Server). Bản revamp giữ nguyên 12 bảng và thêm:

- `MACHINE_TOKEN` (mới) — lưu SHA-256 hash của token cấp cho mỗi máy. Xem `migrations/001_machine_token.sql`.
- `MAYTRAM.IPMAY` — đảm bảo cột tồn tại (idempotent). Xem `migrations/003_maytram_ipmay.sql`.
- `KHACHHANG.MATKHAU` — re-hash bằng `bcrypt(rounds=12)`. Xem `migrations/002_bcrypt_passwords.py`.

Chi tiết quy trình di trú: [`docs/migration_notes.md`](./migration_notes.md).

---

## 🚀 5. Cách chạy

### 5.1. Chuẩn bị

```bash
# Tạo và kích hoạt virtualenv
python -m venv .venv
.\.venv\Scripts\activate

# Cài dependencies (cả Server và Client)
pip install -r BTL_PY/requirements.txt
```

### 5.2. Cấu hình `.env`

- Server: copy `BTL_PY/server/config/.env.example` → `BTL_PY/server/config/.env`, điền `DB_DSN`, `RT_HOST` (VPN IP của Server), `RT_PORT`, `OPENAI_API_KEY` (nếu bật `AI_SUMMARY_ENABLED`).
- Client: copy `BTL_PY/client/config/.env.example` → `BTL_PY/client/config/.env`, điền `RT_HOST`, `RT_PORT`, `MACHINE_TOKEN_PATH`.

### 5.3. Chạy migrations

```powershell
# Trên máy Server, chạy theo thứ tự
sqlcmd -S <server> -d QLQG -i BTL_PY\migrations\001_machine_token.sql
python BTL_PY\migrations\002_bcrypt_passwords.py
sqlcmd -S <server> -d QLQG -i BTL_PY\migrations\003_maytram_ipmay.sql
```

### 5.4. Chạy Server

```powershell
cd BTL_PY
python run_server.py
```

`run_server.py` gọi `server/main.py`, nó khởi tạo `qasync.QEventLoop`, `Database`, mọi repository/service, `RealtimeServer` và `MainWindow`, sau đó `RealtimeServer.start()` rồi vào main loop của Qt.

### 5.5. Chạy Client

```powershell
cd BTL_PY
python run_client.py
```

Client validate file token (từ `MACHINE_TOKEN_PATH`), exit code `2` nếu thiếu/không đọc được. Khi kết nối thành công, Client luôn mở `LockScreenView` ở chế độ fullscreen.

---

## ✅ 6. Kiểm thử

```powershell
# Smoke (rất nhanh)
pytest -m "smoke"

# Unit tests
pytest -m "unit and not slow"

# Property-based tests (deterministic seed)
pytest -m "property" --hypothesis-seed=0

# Integration
pytest -m "integration"
```

42 universal correctness properties được nêu trong `design.md`. Mỗi property test nằm cạnh module mà nó kiểm chứng và được đánh dấu marker `property` trong `pytest.ini`.

---

## 📎 7. Liên kết nhanh

- Server entry: [`server/main.py`](../server/main.py)
- Client entry: [`client/main.py`](../client/main.py)
- Realtime server: [`server/app/socket/server.py`](../server/app/socket/server.py)
- Billing engine: [`server/app/services/billing_engine.py`](../server/app/services/billing_engine.py)
- Session manager: [`server/app/services/session_manager.py`](../server/app/services/session_manager.py)
- VPN detector: [`server/app/services/vpn_detector.py`](../server/app/services/vpn_detector.py)
- Analytics engine: [`server/app/services/analytics_engine.py`](../server/app/services/analytics_engine.py)
- Lock screen: [`client/app/views/lock_screen.py`](../client/app/views/lock_screen.py)
- Socket client: [`client/app/socket/client.py`](../client/app/socket/client.py)
- Protocol codec: [`shared/protocol/codec.py`](../shared/protocol/codec.py)

---

## 🛠️ 8. Khắc phục sự cố

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Client báo "missing machine token" và exit code 2 | File ở `MACHINE_TOKEN_PATH` không tồn tại / không đọc được | Cấp lại token từ Server Dashboard, ghi lại file |
| Server log `CONNECTION_REJECTED invalid token` | Token đã bị `THU HỒI` hoặc Client dùng token máy khác | Issue token mới cho đúng `MAMAY` và cập nhật Client |
| Server log `BILLING_PRICE_MISSING` | Không tìm thấy dòng `BANGGIA` hợp lệ cho session | Kiểm tra `BANGGIA.TRANGTHAI = 'ÁP DỤNG'`, đúng `LOAIMAY`, đúng khoảng giờ |
| Client không tự reconnect | Radmin VPN trên một trong hai phía bị disconnect | Kiểm tra Radmin VPN UI; reconnect network |
| Operator thấy máy ở trạng thái `OFFLINE` dù máy đang bật | Firewall chặn TCP `RT_PORT` trên Server | Thêm rule firewall ở mục 2.2 |
| Dashboard không hiển thị AI summary | `AI_SUMMARY_ENABLED=false` hoặc thiếu `OPENAI_API_KEY` | Đặt cờ và key trong `server/config/.env`; nếu lỗi network sẽ hiện "AI summary unavailable" còn các panel số vẫn render |

---

*Cập nhật: tài liệu này tham chiếu spec `game-cafe-system-revamp` (`requirements.md`, `design.md`, `tasks.md`).*
