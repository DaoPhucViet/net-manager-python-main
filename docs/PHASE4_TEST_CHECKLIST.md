# Phase 4 - Checklist Test

## Kiểm tra cấu trúc thư mục

```
BTL_PY/
├── server/app/
│   ├── socket/          ✅ 5 files (server.py, client_handler.py, message_handler.py, protocol.py, __init__.py)
│   ├── controllers/     ✅ 3 files (server_controller.py, page_controllers.py, __init__.py)
│   └── views/
│       ├── ui/          ✅ 12 files .ui
│       ├── ui_components/  ✅ 73 files JSON
│       ├── tools/       ✅ 1 file
│       ├── main_window.py
│       └── __init__.py
│
├── client/app/
│   ├── socket/          ✅ 3 files (client.py, protocol.py, __init__.py)
│   ├── controllers/     ✅ app_controller.py
│   ├── views/
│   │   ├── ui/         ✅ 10 files .ui
│   │   └── *.py        ✅ PyQt6 screens
│   └── models/         ✅ client_state.py
│
├── run_server.py       ✅
└── run_client.py       ✅
```

---

## Kiểm tra Server Socket

### 1. Server.py
- [x] TCP Server (0.0.0.0:9999)
- [x] Multi-client support
- [x] Accept connections
- [x] Send commands (lock, unlock, shutdown, restart, force_logout)
- [x] Broadcast notifications
- [x] Heartbeat

### 2. ClientHandler.py
- [x] Handle single client
- [x] Send/receive messages
- [x] Register computer name

### 3. MessageHandler.py
- [x] Handle login/logout
- [x] Handle session start/end
- [x] Handle order service
- [x] Handle recharge
- [x] Call Services

### 4. Protocol.py
- [x] CLIENT_ACTIONS
- [x] SERVER_ACTIONS
- [x] Message helpers

---

## Kiểm tra Client Socket

### 1. Client.py
- [x] TCP Client connect to server
- [x] Register computer
- [x] Send login/logout
- [x] Send orders
- [x] Receive commands (lock, unlock, shutdown, notification)
- [x] Emit signals for commands

### 2. AppController.py
- [x] Connect to server
- [x] Handle login/logout
- [x] Handle server commands
- [x] Emit signals for UI

---

## Kiểm tra Server Controllers

### 1. ServerController.py
- [x] Connect socket events to UI signals
- [x] Send commands to clients
- [x] Handle client connections

### 2. PageControllers.py
- [x] WorkstationPageController
- [x] CustomerPageController
- [x] SessionPageController
- [x] ServicePageController
- [x] InvoicePageController
- [x] LogPageController
- [x] PricePageController

---

## Kiểm tra Views

### Server Views
- [x] main_window.py - Load UI từ views/ui/
- [x] game_cafe_manager.ui
- [x] 12 page_*.ui files

### Client Views
- [x] client_ui_runner.py - Load UI từ views/ui/
- [x] PyQt6 screens (login, main, lock, service)
- [x] 10 client_*.ui files

---

## Test Commands

### Test 1: Chạy Server
```bash
cd BTL_PY
python run_server.py
```

**Expected Output:**
```
==============================================================
🎮 GAME CAFE MANAGER - SERVER DASHBOARD
==============================================================

📡 Testing database connection...
   ✅ Database connected successfully

🔌 Starting Socket Server...
   ✅ TCP Socket Server started on port 9999

🖥️ Starting Server Dashboard...
   ✅ Loaded UI from: server/app/views/ui/game_cafe_manager.ui
   ✅ Server Dashboard is running!
```

### Test 2: Chạy Client (với UI Qt Designer)
```bash
cd BTL_PY
python run_client.py --ui --computer-name=PC-01
```

**Expected Output:**
```
Connecting to Server...
✅ Connected to Server
✅ Registered as PC-01
```

### Test 3: Chạy Client (PyQt6 code)
```bash
cd BTL_PY
python run_client.py
```

---

## Test Features

### Server → Client Commands
- [ ] Lock computer → Client hiển thị màn hình khóa
- [ ] Unlock computer → Client mở khóa
- [ ] Shutdown → Client tắt máy
- [ ] Send notification → Client hiển thị thông báo
- [ ] Broadcast → Tất cả clients nhận thông báo

### Client → Server
- [ ] Login → Server xác thực → Client nhận phản hồi
- [ ] Start session → Server tạo phiên → Client nhận session info
- [ ] Order service → Server tạo đơn → Client nhận xác nhận
- [ ] Recharge → Server cập nhật số dư → Client nhận balance mới

---

## Troubleshooting

### Lỗi: "Database connection failed"
→ Kiểm tra MySQL đang chạy
→ Kiểm tra config trong server/config/.env

### Lỗi: "Cannot connect to Server"
→ Kiểm tra server đang chạy
→ Kiểm tra IP/port đúng
→ Kiểm tra firewall

### Lỗi: "UI file not found"
→ Kiểm tra file có trong server/app/views/ui/
→ Kiểm tra đường dẫn tuyệt đối
