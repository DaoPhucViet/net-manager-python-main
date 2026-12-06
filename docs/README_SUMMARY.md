# BTL_PY - Hệ Thống Quản Lý Quán Game

## Mục lục
1. [Giới thiệu](#giới-thiệu)
2. [Cấu trúc dự án](#cấu-trúc-dự-án)
3. [Đã hoàn thành](#đã-hoàn-thành)
4. [Cách chạy](#cách-chạy)
5. [Kiến trúc hệ thống](#kiến-trúc-hệ-thống)
6. [Database](#database)
7. [Testing](#testing)
8. [Các phase phát triển](#các-phase-phát-triển)

---

## Giới thiệu

**BTL_PY** là hệ thống quản lý quán game/internet cafe được xây dựng bằng Python, sử dụng kiến trúc MVC kết hợp Repository-Service pattern.

### Tính năng chính
- Quản lý máy trạm (khóa/mở khóa, bảo trì)
- Quản lý khách hàng (đăng ký, nạp tiền, VIP)
- Quản lý phiên chơi (bắt đầu, kết thúc, tính tiền)
- Đặt dịch vụ (đồ ăn, nước uống, thẻ game)
- Khuyến mãi (giảm giá theo %, theo số tiền)
- Thống kê & báo cáo (doanh thu, top khách, usage)

---

## Cấu trúc dự án

```
BTL_PY/
├── server/                          # Máy quản lý (Server)
│   ├── app/
│   │   ├── services/                # Tầng business logic
│   │   │   ├── base_service.py
│   │   │   ├── auth_service.py
│   │   │   ├── computer_service.py
│   │   │   ├── customer_service.py
│   │   │   ├── session_service.py
│   │   │   ├── billing_service.py
│   │   │   ├── service_order_service.py
│   │   │   ├── promotion_service.py
│   │   │   └── statistics_service.py
│   │   ├── repositories/            # Tầng truy cập database
│   │   │   ├── base_repository.py
│   │   │   ├── customer_repository.py
│   │   │   ├── computer_repository.py
│   │   │   ├── session_repository.py
│   │   │   ├── invoice_repository.py
│   │   │   ├── service_repository.py
│   │   │   ├── game_repository.py
│   │   │   ├── price_repository.py
│   │   │   ├── promotion_repository.py
│   │   │   └── log_repository.py
│   │   ├── socket/                  # TCP Server (Phase 4)
│   │   │   ├── server.py
│   │   │   ├── client_handler.py
│   │   │   ├── protocol.py
│   │   │   └── events.py
│   │   ├── controllers/             # Controllers (Phase 4)
│   │   │   ├── base_controller.py
│   │   │   ├── auth_controller.py
│   │   │   ├── session_controller.py
│   │   │   ├── computer_controller.py
│   │   │   └── service_controller.py
│   │   └── views/                   # PyQt6 Views (Phase 4)
│   │       ├── main_window.py       # Dashboard chính
│   │       ├── dashboard_view.py
│   │       ├── computer_management_view.py
│   │       ├── customer_management_view.py
│   │       ├── invoice_management_view.py
│   │       ├── service_management_view.py
│   │       ├── promotion_management_view.py
│   │       ├── statistics_view.py
│   │       └── components/
│   ├── config/
│   │   └── settings.py
│   └── database/
│       └── db.py
│
├── client/                          # Máy trạm (Client)
│   └── app/
│       ├── socket/                  # TCP Client (Phase 4)
│       │   ├── client.py
│       │   ├── protocol.py
│       │   └── connection.py
│       ├── services/                # Client services (Phase 4)
│       │   ├── auth_service.py
│       │   ├── session_service.py
│       │   └── order_service.py
│       ├── controllers/             # Client controller (Phase 4)
│       │   └── app_controller.py
│       ├── views/                  # PyQt6 Views (Phase 4)
│       │   ├── lock_screen.py      # Màn hình khóa
│       │   ├── login_screen.py     # Đăng nhập
│       │   ├── main_screen.py      # Màn hình chơi
│       │   └── service_menu_screen.py
│       └── models/
│           └── client_state.py
│
├── shared/                          # Code dùng chung
│   ├── models/                     # Data classes
│   │   ├── base_model.py
│   │   ├── customer.py
│   │   ├── computer.py
│   │   ├── session.py
│   │   ├── invoice.py
│   │   ├── service.py
│   │   ├── game.py
│   │   ├── promotion.py
│   │   ├── price.py
│   │   └── log.py
│   ├── constants/                  # Constants/enums
│   │   └── message_types.py
│   ├── protocol/                   # Socket protocol
│   │   └── message.py
│   └── utils/                      # Helpers
│       └── helpers.py
│
├── tests/                          # Unit tests
├── docs/                           # Tài liệu
├── run_server.py                   # Chạy server
└── run_client.py                   # Chạy client
```

---

## Đã hoàn thành

### ✅ Phase 1: Database & Models ✅
- [x] Database schema (SQL Server)
- [x] Shared models (Customer, Computer, Session, Invoice, Service, Game, Promotion, Price, Log)

### ✅ Phase 2: Repository Layer ✅
- [x] Base Repository (CRUD operations)
- [x] Customer Repository
- [x] Computer Repository
- [x] Session Repository
- [x] Invoice Repository
- [x] Service Repository
- [x] Game Repository
- [x] Price Repository
- [x] Promotion Repository
- [x] Log Repository

### ✅ Phase 3: Service Layer ✅
- [x] Auth Service - Đăng nhập, xác thực, đăng xuất
- [x] Computer Service - Quản lý máy trạm
- [x] Customer Service - Quản lý khách hàng
- [x] Session Service - Quản lý phiên chơi
- [x] Billing Service - Tính tiền, hóa đơn
- [x] Service Order Service - Đặt dịch vụ
- [x] Promotion Service - Khuyến mãi
- [x] Statistics Service - Thống kê, báo cáo

### ⏳ Phase 4: Socket & PyQt6 UI (4 thành viên)

#### Issue #1 - Thành viên 1: Server Socket & Controllers
- [ ] TCP Server (port 9999)
- [ ] Client Handler
- [ ] Event Handlers
- [ ] Server Controllers (Auth, Session, Computer, Service)

#### Issue #2 - Thành viên 2: Client Socket & Services
- [ ] TCP Client
- [ ] Connection Manager
- [ ] Client Services (Auth, Session, Order)
- [ ] Client State Management
- [ ] App Controller

#### Issue #3 - Thành viên 3: Client PyQt6 Views
- [ ] Lock Screen (màn hình khóa máy)
- [ ] Login Screen (đăng nhập)
- [ ] Main Screen (màn hình chơi)
- [ ] Service Menu Screen (gọi dịch vụ)

#### Issue #4 - Thành viên 1/3: Server PyQt6 Views
- [ ] Main Window (Dashboard với tabs)
- [ ] Dashboard View (tổng quan)
- [ ] Computer Management View (quản lý máy)
- [ ] Customer Management View (quản lý khách)
- [ ] Invoice Management View (quản lý hóa đơn)
- [ ] Service Management View (quản lý dịch vụ)
- [ ] Promotion Management View (quản lý khuyến mãi)
- [ ] Statistics View (thống kê)

---

## Cách chạy

### Yêu cầu
- Python 3.11+
- SQL Server
- Các thư viện trong `requirements.txt`

### Cài đặt
```bash
cd BTL_PY
pip install -r requirements.txt
```

### Cài đặt PyQt6 (nếu chưa có)
```bash
pip install PyQt6>=6.4.0
```

### Cấu hình Database
Chỉnh sửa file `server/config/settings.py`:
```python
DB_SERVER = "localhost"
DB_NAME = "QLQG"
DB_USER = "sa"
DB_PASSWORD = "your_password"
```

### Chạy Server
```bash
python run_server.py
```

### Chạy Client
```bash
python run_client.py
```

### Chạy Tests
```bash
cd BTL_PY
python tests/run_all_tests.py
```

---

## Kiến trúc hệ thống

### 1. Kiến trúc tổng quan

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         HỆ THỐNG QUẢN LÝ QUÁN GAME                       │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                    SERVER (Máy quản lý)                         │   │
│  │                                                                 │   │
│  │   ┌─────────────────────────────────────────────────────────┐ │   │
│  │   │              PyQt6 Server Dashboard (Admin UI)            │ │   │
│  │   │   Dashboard | Máy trạm | Khách hàng | Hóa đơn | Dịch vụ │ │   │
│  │   └──────────────────────────┬────────────────────────────────┘ │   │
│  │                              │ Direct Call                         │
│  │   ┌──────────────────────────▼────────────────────────────────┐ │   │
│  │   │              Server Controllers Layer                      │ │   │
│  │   │  ServerController | AuthController | SessionController    │ │   │
│  │   └──────────────────────────┬────────────────────────────────┘ │   │
│  │                              │                                    │   │
│  │   ┌──────────────────────────▼────────────────────────────────┐ │   │
│  │   │              TCP Server Socket (Port 9999)                │ │   │
│  │   │              ↕ Kết nối với máy trạm                       │ │   │
│  │   └──────────────────────────┬────────────────────────────────┘ │   │
│  │                              │                                    │   │
│  │   ┌──────────────────────────▼────────────────────────────────┐ │   │
│  │   │              Services Layer                                │ │   │
│  │   │  AuthService | SessionService | BillingService | ...     │ │   │
│  │   └──────────────────────────┬────────────────────────────────┘ │   │
│  │                              │                                    │   │
│  │   ┌──────────────────────────▼────────────────────────────────┐ │   │
│  │   │              Repositories Layer                            │ │   │
│  │   │  CustomerRepo | ComputerRepo | SessionRepo | ...         │ │   │
│  │   └──────────────────────────┬────────────────────────────────┘ │   │
│  │                              │                                    │   │
│  └──────────────────────────────┼────────────────────────────────────┘   │
│                                 │                                         │
│                                 ▼                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                    DATABASE (SQL Server)                         │   │
│  │         KHACHHANG | MAYTINH | PHIEUCHOI | HOADON | DICHVU       │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                         CLIENT (Máy trạm)                                │
│                                                                         │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │              PyQt6 Client UI                                     │   │
│   │   Lock Screen | Login Screen | Main Screen | Service Menu      │   │
│   └──────────────────────────┬────────────────────────────────────────┘   │
│                              │ Direct Call                               │
│   ┌──────────────────────────▼────────────────────────────────────────┐   │
│   │              App Controller (Client)                               │   │
│   └──────────────────────────┬────────────────────────────────────────┘   │
│                              │                                            │
│   ┌──────────────────────────▼────────────────────────────────────────┐   │
│   │              TCP Client Socket                                    │   │
│   └──────────────────────────┬────────────────────────────────────────┘   │
└──────────────────────────────┼────────────────────────────────────────────┘
                               │ TCP Socket (JSON)
                               ▼
```

### 2. Hai luồng dữ liệu

#### Luồng 1: Client ↔ Server (Qua Socket TCP)
```
┌─────────┐                    ┌─────────┐                    ┌──────────┐
│  Client │                    │  Server │                    │   DB     │
└────┬────┘                    └────┬────┘                    └────┬─────┘
     │                              │                              │
     │  TCP Socket (JSON)           │                              │
     │ ───────────────────────────► │                              │
     │                              │                              │
     │                             ▼                              │
     │                    ┌────────────────┐                      │
     │                    │ TCP Server     │                      │
     │                    │ (Port 9999)    │                      │
     │                    └────────┬───────┘                      │
     │                             │                              │
     │                             ▼                              │
     │                    ┌────────────────┐                      │
     │                    │ Client Handler │                      │
     │                    └────────┬───────┘                      │
     │                             │                              │
     │                             ▼                              │
     │                    ┌────────────────┐                      │
     │                    │ Event Handler  │                      │
     │                    └────────┬───────┘                      │
     │                             │                              │
     │                             ▼                              │
     │                    ┌────────────────┐                      │
     │                    │ Service Layer  │                      │
     │                    └────────┬───────┘                      │
     │                             │                              │
     │                             ▼                              │
     │                    ┌────────────────┐                      │
     │                    │Repository Layer│ ──────────────────► │
     │                    └────────────────┘ ◄──────────────────── │
     │                             │                              │
     │                             ▼                              │
     │  TCP Socket (JSON)          │                              │
     │ ◄ ───────────────────────── │                              │
     │                              │                              │
```

#### Luồng 2: Server UI ↔ Controllers (Direct Call)
```
┌─────────────────────┐         ┌─────────────────────┐         ┌──────────┐
│   Server Dashboard  │         │   Server Controller │         │   DB     │
└──────────┬──────────┘         └──────────┬──────────┘         └────┬─────┘
           │                              │                              │
           │  Direct Method Call          │                              │
           │ ───────────────────────────► │                              │
           │                              │                              │
           │                              ▼                              │
           │                     ┌─────────────────┐                    │
           │                     │ Service Layer   │                    │
           │                     └────────┬────────┘                    │
           │                              │                              │
           │                              ▼                              │
           │                     ┌─────────────────┐                    │
           │                     │Repository Layer │ ────────────────► │
           │                     └─────────────────┘ ◄─────────────── │
           │                              │                              │
           │  UI Update                  │                              │
           │ ◄ ───────────────────────── │                              │
           │                              │                              │
```

### 3. So sánh 2 luồng

| Đặc điểm | Luồng 1 (Socket) | Luồng 2 (Direct) |
|-----------|------------------|------------------|
| Mục đích | Giao tiếp Client ↔ Server | Server UI gọi Controllers |
| Giao thức | TCP Socket (JSON) | Python method call |
| Tốc độ | Chậm hơn (network) | Nhanh hơn (in-process) |
| Xử lý request | ClientHandler → EventHandler | ServerController.method() |
| Ví dụ | Client login, order service | Admin thêm KH, nạp tiền |

### 4. Message Protocol (Socket - Luồng 1)

```python
# Request (Client → Server)
{
    "type": "REQUEST",
    "action": "LOGIN",
    "id": "uuid-string",
    "timestamp": "2026-05-05T10:00:00",
    "data": {
        "username": "user1",
        "password": "pass123"
    },
    "computer_id": 1
}

# Response (Server → Client)
{
    "type": "RESPONSE",
    "status": "success",
    "action": "LOGIN",
    "id": "uuid-string",
    "data": {
        "customer_id": 1,
        "name": "Nguyễn Văn A",
        "balance": 50000
    },
    "message": "Đăng nhập thành công"
}
```

### 5. Actions (Socket Protocol)

| Action | Mô tả | Luồng |
|--------|--------|-------|
| LOGIN | Đăng nhập bằng username/password | Socket |
| QUICK_LOGIN | Đăng nhập nhanh bằng mã thẻ | Socket |
| LOGOUT | Đăng xuất | Socket |
| START_SESSION | Bắt đầu phiên chơi | Socket |
| END_SESSION | Kết thúc phiên chơi | Socket |
| GET_SESSION_INFO | Lấy thông tin phiên | Socket |
| ORDER_SERVICE | Đặt dịch vụ | Socket |
| GET_COMPUTER_STATUS | Lấy trạng thái máy | Socket |
| HEARTBEAT | Kiểm tra kết nối | Socket |
| UPDATE_COMPUTER_STATUS | Cập nhật trạng thái máy | Server UI |
| ADD_CUSTOMER | Thêm khách hàng | Server UI |
| RECHARGE | Nạp tiền | Server UI |
| PAY_INVOICE | Thanh toán hóa đơn | Server UI |
| MARK_DELIVERED | Đánh dấu đã giao | Server UI |

### 6. Server Dashboard - Real-time Updates

Vì Server Dashboard và TCP Server chạy trên cùng một máy, có 2 cách để Dashboard nhận cập nhật real-time:

#### Cách 1: Shared Controller (Khuyến nghị)
```
┌────────────────────────────────────────────────────────────┐
│                    SERVER MAIN PROCESS                     │
│                                                            │
│   ┌────────────────────────────────────────────────────┐  │
│   │              ServerController (Singleton)              │  │
│   │   - get_all_computers()                            │  │
│   │   - get_active_sessions()                          │  │
│   │   - get_pending_orders()                           │  │
│   │   - get_dashboard()                                │  │
│   └───────────────┬────────────────────────────────────┘  │
│                   │                                        │
│         ┌─────────┴─────────┐                            │
│         ▼                   ▼                              │
│   ┌───────────┐      ┌───────────┐                       │
│   │ TCPServer │      │Dashboard  │                       │
│   │(Socket)   │      │(PyQt6 UI) │                       │
│   └───────────┘      └───────────┘                       │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

#### Cách 2: Event/Callback Pattern
```python
class TCPServer:
    def __init__(self):
        self.on_client_connected = None   # Callback khi client kết nối
        self.on_client_disconnected = None # Callback khi client ngắt
        self.on_session_started = None    # Callback khi bắt đầu phiên
        self.on_session_ended = None      # Callback khi kết thúc phiên

class ServerDashboard:
    def setup_callbacks(self):
        self.server.on_session_started = self.on_session_started
        self.server.on_session_ended = self.on_session_ended

    def on_session_started(self, session_data):
        # Cập nhật UI
        self.refresh_computers()
        self.refresh_sessions()
```

### 7. Luồng hoạt động đầy đủ

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           KHÁCH HÀNG SỬ DỤNG MÁY TRẠM                      │
└─────────────────────────────────┬─────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                         CLIENT (Máy trạm)                                 │
│                                                                          │
│   1. Khách hàng nhìn thấy Lock Screen                                   │
│   2. Nhấn "Đăng nhập nhanh" hoặc "Đăng nhập"                          │
│   3. Client gửi LOGIN request qua Socket                                 │
│                                                                          │
└─────────────────────────────────┬─────────────────────────────────────────┘
                                  │
                                  │ TCP Socket (JSON)
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                         SERVER (Máy quản lý)                              │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                    TCPServer nhận request                         │   │
│   │   - Parse message                                                 │   │
│   │   - Gọi EventHandler.handle_login()                              │   │
│   │   - EventHandler gọi AuthService.login()                         │   │
│   │   - AuthService gọi CustomerRepository                           │   │
│   │   - Trả response về Client                                       │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                    Server Dashboard (Admin)                       │   │
│   │   - Tự động refresh mỗi 30 giây                                 │   │
│   │   - Hoặc nhận callback từ TCPServer                              │   │
│   │   - Hiển thị máy "ĐANG SỬ DỤNG"                                │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 8. Ví dụ: Thêm khách hàng từ Server Dashboard

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      SERVER DASHBOARD (Admin)                            │
│                                                                          │
│   Admin nhấn "Thêm khách hàng"                                          │
│   ↓                                                                      │
│   Mở AddCustomerDialog                                                  │
│   ↓                                                                      │
│   Nhập thông tin: Họ tên, SĐT, Username, Password                      │
│   ↓                                                                      │
│   Gọi: server_controller.add_customer(data)                             │
│   ↓                                                                      │
│   ServerController gọi CustomerService.register()                       │
│   ↓                                                                      │
│   CustomerService gọi CustomerRepository.create()                       │
│   ↓                                                                      │
│   Database INSERT                                                        │
│   ↓                                                                      │
│   Trả về Customer object                                                │
│   ↓                                                                      │
│   Dashboard hiển thị "Thêm thành công"                                 │
│   ↓                                                                      │
│   Refresh danh sách khách hàng                                          │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 9. Ví dụ: Đặt dịch vụ từ Client

```
┌─────────────┐                    ┌─────────────┐                    ┌──────────┐
│   Client    │                    │ TCPServer   │                    │  Admin   │
│ (Máy trạm) │                    │ (Server)    │                    │Dashboard │
└──────┬──────┘                    └──────┬──────┘                    └────┬─────┘
       │                                 │                                │
       │ ORDER_SERVICE request           │                                │
       │ ─────────────────────────────► │                                │
       │                                 │                                │
       │                                ▼                                │
       │                    ┌────────────────────┐                       │
       │                    │ EventHandler       │                       │
       │                    │ handle_order()     │                       │
       │                    └─────────┬──────────┘                       │
       │                                │                                │
       │                                ▼                                │
       │                    ┌────────────────────┐                       │
       │                    │ ServiceOrderService│                       │
       │                    │ create_order()     │                       │
       │                    └─────────┬──────────┘                       │
       │                                │                                │
       │                                ▼                                │
       │                    ┌────────────────────┐                       │
       │                    │ Database INSERT    │                       │
       │                    └─────────┬──────────┘                       │
       │                                │                                │
       │                                │ Trả response                  │
       │ ORDER_SERVICE response         │                                │
       │ ◄ ─────────────────────────── │                                │
       │                                 │                                │
       │                                │ Broadcast/Callback            │
       │                                │ ───────────────────────────► │
       │                                │                                │
       │                                │              Refresh đơn hàng  │
       │                                │                                │
       │                                │                                ▼
       │                                │                    ┌────────────────────┐
       │                                │                    │ Hiển thị đơn mới  │
       │                                │                    └────────────────────┘
       │                                │                                │
```

---

## Database

### Các bảng chính

| Bảng | Mô tả |
|------|--------|
| KHACHHANG | Thông tin khách hàng |
| MAYTINH | Thông tin máy trạm |
| PHIEUCHOI | Phiên chơi của khách |
| HOADON | Hóa đơn thanh toán |
| CHITIETHOADON | Chi tiết hóa đơn |
| DICHVU | Dịch vụ (đồ ăn, nước uống) |
| PHIEUdichvu | Đơn dịch vụ |
| CHITIETPHIEUDV | Chi tiết đơn dịch vụ |
| GAME | Thông tin game |
| MAYTINH_GAME | Game cài đặt trên máy |
| BANGGIA | Bảng giá theo loại máy |
| KHUYENMAI | Khuyến mãi |
| HATKY | Nhật ký hệ thống |

### Chi tiết trong file
- Database schema: `docs/QLQG.sql`

---

## Testing

### Chạy tất cả tests
```bash
python tests/run_all_tests.py
```

### Chạy tests riêng lẻ
```bash
python tests/test_auth_service.py
python tests/test_computer_service.py
python tests/test_customer_service.py
python tests/test_session_service.py
python tests/test_billing_service.py
python tests/test_service_order_service.py
python tests/test_promotion_service.py
python tests/test_statistics_service.py
python tests/test_base_repository.py
python tests/test_customer_repository.py
python tests/test_computer_repository.py
python tests/test_session_repository.py
python tests/test_invoice_repository.py
python tests/test_models.py
```

### Kết quả test
Tất cả tests đều **PASS** ✅

---

## Các phase phát triển

### Phase 1: Database & Models ✅
- Database schema
- Shared models
- Database connection

### Phase 2: Repository Layer ✅
- CRUD operations
- Query methods
- Unit tests

### Phase 3: Service Layer ✅
- Business logic
- Validation
- Unit tests

### Phase 4: Socket & PyQt6 UI ⏳
- TCP Server
- TCP Client
- Server Controllers
- Client Services
- Server PyQt6 Views (Dashboard)
- Client PyQt6 Views (Lock, Login, Main, Service Menu)

### Phase 5: Integration & Testing (Tiếp theo)
- Integration tests
- Full flow testing
- Bug fixes

---

## Chi tiết Services

### AuthService
```python
login(username, password)      # Đăng nhập
logout(customer_id)            # Đăng xuất
verify_session(session_id)     # Xác thực phiên
quick_login(customer_id)        # Đăng nhập nhanh
```

### ComputerService
```python
get_all_computers()            # Lấy tất cả máy
get_available_computers()      # Lấy máy trống
lock_computer(computer_id)     # Khóa máy
unlock_computer(computer_id)   # Mở khóa máy
set_maintenance(computer_id)   # Đặt bảo trì
install_game(computer_id, game_id)  # Cài game
```

### CustomerService
```python
register(name, phone, username, password)  # Đăng ký
get_customer(customer_id)                   # Lấy thông tin
update_balance(customer_id, amount)         # Nạp tiền
deduct_balance(customer_id, amount)         # Trừ tiền
search_customer(keyword)                    # Tìm kiếm
lock_customer(customer_id)                  # Khóa tài khoản
```

### SessionService
```python
start_session(computer_id, customer_id)    # Bắt đầu phiên
end_session(session_id)                   # Kết thúc phiên
get_active_session(customer_id)            # Lấy phiên đang chơi
get_current_cost(session_id)               # Tính tiền hiện tại
```

### BillingService
```python
create_invoice(session_id)                 # Tạo hóa đơn
pay_invoice(invoice_id, payment_method)    # Thanh toán
apply_promotion(invoice_id, promotion_id)  # Áp dụng khuyến mãi
get_invoice(invoice_id)                    # Lấy hóa đơn
```

### ServiceOrderService
```python
create_order(session_id, items)            # Tạo đơn dịch vụ
get_pending_orders()                      # Lấy đơn đang chờ
mark_delivered(order_id)                   # Đánh dấu đã giao
get_menu()                                 # Lấy danh sách dịch vụ
```

### PromotionService
```python
get_active_promotions()                    # Lấy khuyến mãi đang áp dụng
calculate_discount(promotion_id, amount)   # Tính giảm giá
get_best_promotion(amount)                 # Lấy KM tốt nhất
```

### StatisticsService
```python
get_dashboard()                            # Dashboard tổng quan
get_daily_revenue(days)                    # Doanh thu theo ngày
get_monthly_revenue(months)                # Doanh thu theo tháng
get_computer_usage()                       # Thống kê sử dụng máy
get_top_customers(limit)                   # Top khách hàng
```

---

## Chi tiết Models

### Customer
```python
@dataclass
class Customer:
    makhachhang: int
    hoten: str
    sodienthoai: str
    tendangnhap: str
    matkhau: str
    sodu: float
    loaikhach: str      # "THÀNH VIÊN" hoặc "VIP"
    trangthai: str      # "HOẠT ĐỘNG" hoặc "KHÓA"

    # Properties
    is_active: bool     # Đang hoạt động
    is_vip: bool       # Là VIP

    # Methods
    can_afford(amount)  # Có đủ tiền không
    deduct_balance(amount)
    add_balance(amount)
```

### Computer
```python
@dataclass
class Computer:
    mamay: int
    tenmay: str
    loaimay: str        # "VIP" hoặc "THƯỜNG"
    trangthai: str      # "TRỐNG", "ĐANG SỬ DỤNG", "BẢO TRÌ", "KHÓA"
    vitri: str

    # Properties
    is_available: bool  # Có thể sử dụng
    is_in_use: bool     # Đang sử dụng
    is_vip: bool        # Là máy VIP
```

### Session
```python
@dataclass
class Session:
    maphien: int
    makhachhang: int
    mamay: int
    thoigianbatdau: datetime
    dongiagio: float
    trangthai: str      # "ĐANG CHƠI", "ĐÃ KẾT THÚC", "ĐÃ HỦY"

    # Properties
    is_active: bool      # Đang hoạt động

    # Methods
    calculate_time()     # Tính thời gian (phút)
    calculate_cost()     # Tính tiền
    end()                # Kết thúc phiên
```

### Invoice
```python
@dataclass
class Invoice:
    mahoadon: int
    makhachhang: int
    maphien: int
    tongtiengio: float
    tongtiendichvu: float
    giamgia: float
    tongthanhtoan: float
    phuongthucthanhtoan: str  # "TIEN_MAT", "CHUYEN_KHOAN", "THE"
    trangthai: str            # "CHUA_THANH_TOAN", "DA_THANH_TOAN", "DA_HUY"

    # Methods
    calculate_total()
    add_time_charge(amount)
    add_service_charge(amount)
    apply_discount(amount)
```

---

## Constants

### CustomerStatus
```python
ACTIVE = "HOẠT ĐỘNG"
LOCKED = "KHÓA"
```

### CustomerType
```python
MEMBER = "THÀNH VIÊN"
VIP = "VIP"
```

### ComputerStatus
```python
AVAILABLE = "TRỐNG"
IN_USE = "ĐANG SỬ DỤNG"
MAINTENANCE = "BẢO TRÌ"
LOCKED = "KHÓA"
```

### ComputerType
```python
NORMAL = "THƯỜNG"
VIP = "VIP"
```

### SessionStatus
```python
PLAYING = "ĐANG CHƠI"
ENDED = "ĐÃ KẾT THÚC"
CANCELLED = "ĐÃ HỦY"
```

### InvoiceStatus
```python
UNPAID = "CHUA_THANH_TOAN"
PAID = "DA_THANH_TOAN"
CANCELLED = "DA_HUY"
```

### PaymentMethod
```python
CASH = "TIEN_MAT"
TRANSFER = "CHUYEN_KHOAN"
CARD = "THE"
```

---

## Helper Functions

```python
format_currency(amount)           # "50.000₫"
format_datetime(dt)               # "05/05/2026 10:30:00"
format_date(dt)                  # "05/05/2026"
format_time(dt)                  # "10:30:00"
format_duration(minutes)          # "1 giờ 30 phút"
is_weekend()                     # True nếu cuối tuần
get_day_type()                    # "WEEKDAY" hoặc "WEEKEND"
validate_phone(phone)             # Kiểm tra SĐT
validate_username(username)       # Kiểm tra username
validate_password(password)       # Kiểm tra password
hash_password(password)          # Mã hóa password
verify_password(password, hash)  # So sánh password
```

---

## Tài liệu tham khảo

| File | Mô tả |
|------|--------|
| `docs/readme.md` | Tài liệu chính |
| `docs/project_requirements.md` | Yêu cầu chi tiết |
| `docs/PHASE2_ISSUES.md` | Chi tiết Phase 2 |
| `docs/PHASE3_ISSUES.md` | Chi tiết Phase 3 |
| `docs/PHASE4_ISSUES.md` | Chi tiết Phase 4 |
| `docs/QLQG.sql` | Database schema |
| `docs/TESTING_GUIDE.md` | Hướng dẫn test |

---

## Liên hệ

Nếu có thắc mắc, vui lòng liên hệ team phát triển.
