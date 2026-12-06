# 🚀 Development Roadmap

## 📌 Current Project Status

### ✅ COMPLETED - All Phases Implemented

| Phase | Trạng thái | Chi tiết |
|-------|-----------|----------|
| **Phase 1** | ✅ Hoàn thành | Kiến trúc dự án, Database SQL Server |
| **Phase 2** | ✅ Hoàn thành | Repository Layer (customer, computer, session, invoice, service, game) |
| **Phase 3** | ✅ Hoàn thành | Service Layer (auth, billing, session management) |
| **Phase 4** | ✅ Hoàn thành | Socket Server-Client + PyQt6 UI + Server Views + Controllers |
| **Phase 5** | ✅ Hoàn thành | Testing & Documentation |
| **Phase 6** | 🚧 Tương lai | Tính năng nâng cao (Mobile App, QR Payment, AI Analytics) |

---

## 🎯 Chi tiết từng Phase

### ✅ Phase 1 — Database & Architecture (HOÀN THÀNH)

```
Đã hoàn thành:
├── Database schema: QLQG.sql
├── SQL Server connection: server/database/db.py
├── MVC + Client-Server structure
└── Kiến trúc hệ thống
```

### ✅ Phase 2 — Repository Layer (HOÀN THÀNH)

```
Đã hoàn thành:
├── server/app/repositories/customer_repository.py
├── server/app/repositories/computer_repository.py
├── server/app/repositories/session_repository.py
├── server/app/repositories/invoice_repository.py
├── server/app/repositories/service_repository.py
├── server/app/repositories/game_repository.py
├── server/app/repositories/price_repository.py
├── server/app/repositories/log_repository.py
└── server/app/repositories/promotion_repository.py
```

### ✅ Phase 3 — Service Layer (HOÀN THÀNH)

```
Đã hoàn thành:
├── Authentication service
├── Billing logic
├── Session management
├── Computer management
├── Price calculation
└── Invoice generation
```

### ✅ Phase 4 — Socket Communication & PyQt6 UI (HOÀN THÀNH)

#### 4.1. Socket Server
```
server/app/socket/server.py
├── TCP Socket Server (port 9999)
├── Multi-client support (threading)
├── Message handler
└── Broadcast to all clients
```

#### 4.2. Socket Client
```
client/app/socket/client.py
├── TCP Socket Client
├── Auto-discovery (UDP broadcast)
├── Message sender/receiver
└── Heartbeat mechanism
```

#### 4.3. Client GUI (PyQt6)
```
client/app/views/
├── login_screen.py          # Màn hình đăng nhập
├── main_screen.py           # Màn hình chính
├── lock_screen.py           # Màn hình khóa máy
└── service_menu_screen.py   # Menu gọi đồ

client/app/controllers/
└── app_controller.py        # Controller chính + Signals

client/app/models/
└── client_state.py          # Lưu trữ trạng thái
```

#### 4.4. Shared Code
```
shared/
└── auto_discovery.py        # UDP Broadcast tìm Server tự động
```

---

## 🔌 Message Protocol - Đã triển khai

| Message Type | Chiều | Mô tả | Trạng thái |
|--------------|-------|-------|------------|
| `LOGIN` | Client → Server | Đăng nhập | ✅ |
| `QUICK_LOGIN` | Client → Server | Đăng nhập nhanh (Khách) | ✅ |
| `LOGOUT` | Client → Server | Đăng xuất | ✅ |
| `START_SESSION` | Client → Server | Bắt đầu phiên chơi | ✅ |
| `END_SESSION` | Client → Server | Kết thúc phiên | ✅ |
| `ORDER_SERVICE` | Client → Server | Đặt dịch vụ/đồ ăn | ✅ |
| `RECHARGE` | Client → Server | Nạp tiền | ✅ |
| `GET_INFO` | Client → Server | Lấy thông tin phiên | ✅ |
| `LOCK` | Server → Client | Khóa máy từ xa | ✅ |
| `UNLOCK` | Server → Client | Mở khóa máy | ✅ |
| `HEARTBEAT` | Client ↔ Server | Kiểm tra kết nối | ✅ |
| `SESSION_UPDATE` | Server → Client | Cập nhật thông tin phiên | ✅ |

---

## 📁 Cấu trúc Project hiện tại

```
BTL_PY/
├── run_server.py                 # Entry point Server
├── run_client.py                 # Entry point Client
├── requirements.txt              # Dependencies
│
├── server/
│   ├── main.py                   # Server main
│   ├── config/
│   │   ├── settings.py           # Cấu hình
│   │   └── .env                  # Environment variables
│   ├── database/
│   │   └── db.py                 # Database connection
│   └── app/
│       ├── repositories/         # Data access layer
│       ├── services/             # Business logic layer
│       └── socket/
│           └── server.py         # TCP Socket Server
│
├── client/
│   ├── main.py                   # Client main
│   ├── config/
│   │   └── settings.py           # Cấu hình
│   └── app/
│       ├── controllers/          # Controller layer
│       ├── models/               # Data models
│       ├── views/                # PyQt6 UI screens
│       └── socket/
│           └── client.py         # TCP Socket Client
│
├── shared/
│   └── auto_discovery.py         # UDP Broadcast Server discovery
│
├── docs/
│   ├── readme.md                 # Tài liệu chính
│   ├── development_roadmap.md    # Roadmap này
│   └── QLQG.sql                  # Database schema
│
└── tests/
    └── test_*.py                 # Unit tests
```

---

## 🚀 Hướng phát triển tiếp theo

### Phase 5 — Testing & Documentation (HOÀN THÀNH ✅)

- [x] Unit tests cho tất cả repositories
- [x] Integration tests cho Socket communication
- [x] Unit tests cho Controllers (ServerController, ChatController, GamePageController, PromotionPageController)
- [x] Unit tests cho Services (SessionService, CustomerService, BillingService, etc.)
- [x] Documentation

### Phase 6 — Tính năng nâng cao (TƯƠNG LAI)

- [ ] Mobile App cho khách hàng
- [ ] QR Code Payment
- [ ] AI Analytics (phân tích hành vi khách)
- [ ] Cloud Sync (đồng bộ dữ liệu lên cloud)
- [ ] Fingerprint Authentication
- [ ] Email/SMS Notifications

---

## 📊 Architecture Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    CLIENT (Máy trạm)                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐       │
│   │  PyQt6 UI   │───►│ Controller  │───►│ Socket      │       │
│   │  (Views)    │◄───│             │◄───│ Client      │       │
│   └─────────────┘    └─────────────┘    └──────┬──────┘       │
│                                                  │               │
│                                                  │ TCP Socket   │
└──────────────────────────────────────────────────┼───────────────┘
                                                   │
                    ┌──────────────────────────────┴───────────────┐
                    │           SERVER (Máy quản lý)              │
                    ├───────────────────────────────────────────────┤
                    │                                               │
                    │   ┌─────────────┐    ┌─────────────┐        │
                    │   │   Socket    │───►│  Services   │        │
                    │   │   Server    │◄───│             │        │
                    │   └─────────────┘    └──────┬──────┘        │
                    │                             │                │
                    │                             ▼                │
                    │   ┌─────────────┐    ┌─────────────┐        │
                    │   │   Dashboard │◄───│Repositories │        │
                    │   │   (PyQt6)    │    │             │        │
                    │   └─────────────┘    └──────┬──────┘        │
                    │                             │                │
                    │                             ▼                │
                    │                      ┌─────────────┐         │
                    │                      │  Database   │         │
                    │                      │ (SQL Server)│         │
                    │                      └─────────────┘         │
                    │                                               │
                    └───────────────────────────────────────────────┘
```

---

## ✅ Checklist Hoàn thành

- [x] Database design & implementation
- [x] Repository layer (9 repositories)
- [x] Service layer (auth, billing, session)
- [x] Socket Server (TCP, multi-client)
- [x] Socket Client (TCP, auto-discovery)
- [x] Login Screen (PyQt6)
- [x] Main Screen (PyQt6)
- [x] Lock Screen (PyQt6)
- [x] Service Menu Screen (PyQt6)
- [x] UDP Broadcast Auto-discovery
- [x] JSON Message Protocol
- [x] Real-time Clock & Billing
- [x] Remote Lock/Unlock
- [x] Documentation (readme.md)

---

## 📌 Ghi chú quan trọng

### Database Rules
- ✅ Không sửa database structure (đã hoàn thành)
- ✅ Tuân thủ schema từ QLQG.sql
- ✅ Sử dụng parameterized SQL queries

### Architecture Rules
- ✅ Flow: GUI → Controller → Service → Repository → Database
- ✅ Không đặt SQL trong GUI
- ✅ Client giao tiếp qua Socket, không truy cập DB trực tiếp

### Forbidden Actions
- ❌ Không bỏ qua Service layer
- ❌ Không cho Client kết nối trực tiếp vào Database

---

**Last updated: May 10, 2026**
