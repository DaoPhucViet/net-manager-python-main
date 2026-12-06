# 🎮 Game Store Manager — Project Requirements

## 📌 Project Overview

### EN

Game Store Manager is a client–server based Python application for managing an Internet Cafe / Gaming Center.

The system allows:

* Computer management
* User account management
* Time-based billing
* Session management
* Food & drink ordering
* Revenue statistics
* Real-time communication between server and clients

---

### VI

Game Store Manager là ứng dụng Python sử dụng mô hình client–server để quản lý quán game / quán net.

Hệ thống hỗ trợ:

* Quản lý máy tính
* Quản lý tài khoản người dùng
* Tính tiền theo thời gian
* Quản lý phiên chơi
* Gọi đồ ăn / nước uống
* Thống kê doanh thu
* Giao tiếp thời gian thực giữa server và client

---

# 🏗 System Architecture

## Architecture Pattern

* MVC Architecture
* Client–Server Architecture
* Repository–Service Pattern

---

## Layer Structure

### Model

Responsible for:

* Data structures
* Database mapping

---

### View

Responsible for:

* GUI
* User interaction

GUI framework:

* PyQt5

---

### Controller

Responsible for:

* Receiving requests
* Calling services

---

### Service

Responsible for:

* Business logic
* Billing calculation
* Session processing

---

### Repository

Responsible for:

* Database access
* SQL queries

---

# 📁 Project Structure

```bash
BTL_PY/
│
├── server/
├── client/
├── shared/
├── tests/
├── docs/
└── README.md
```

---

# 🗄 Database Requirements

## Database System

Use:

* Microsoft SQL Server

---

## Database Rules

* Client MUST NOT access database directly
* Only server can connect to SQL Server
* All queries must go through repository layer

---

## Main Tables

### users

Store user accounts.

### computers

Store computer information.

### sessions

Store gameplay sessions.

### invoices

Store billing invoices.

### services

Store food & drink services.

### games

Store game information.

### orders

Store user service orders.

---

# 🔌 Network Requirements

## Communication Method

Use:

* TCP Socket

---

## Requirements

* Multi-client support
* Real-time communication
* Stable connection
* JSON message format

---

## Message Example

```json
{
  "type": "LOGIN",
  "data": {
    "username": "admin",
    "password": "123"
  }
}
```

---

# 💻 Server Requirements

## Features

### Authentication

* Login validation
* User management

---

### Computer Management

* View all computers
* Monitor status
* Shutdown / restart computer
* Lock / unlock computer

---

### Session Management

* Start session
* End session
* Track play time

---

### Billing

* Calculate play cost
* Generate invoices
* Handle payments

---

### Service Management

* Food & drink ordering
* Service history

---

### Statistics

* Daily revenue
* Monthly revenue
* Top users
* Most used computers

---

# 🖥 Client Requirements

## Features

### Login Screen

* Fullscreen mode
* Username/password login
* Display notifications

---

### User Panel

* Remaining balance
* Session time
* Order services
* Logout

---

### Security

* Disable unauthorized exit
* Lock screen before login

---

# 🎨 GUI Requirements

## Design Style

* Modern gaming style
* Dark theme
* Minimal interface

---

## Recommended Colors

* Black
* Dark gray
* Blue accent

---

## GUI Rules

* GUI must NOT contain business logic
* Use services for processing
* Keep UI responsive

---

# ⚙️ Technical Requirements

## Programming Language

* Python 3.11+

---

## Required Technologies

* Python Socket
* SQL Server
* PyQt5
* pyodbc

---

## Recommended Libraries

```bash
pip install pyqt5
pip install pyodbc
pip install python-dotenv
```

---

# 🔐 Security Requirements

* Validate all socket messages
* Prevent SQL Injection
* Use parameterized queries
* Hide sensitive configuration in `.env`

---

# 🧪 Testing Requirements

## Functional Testing

* Login
* Billing
* Session management
* Ordering services

---

## Network Testing

* Multiple clients
* Disconnect handling
* Reconnect handling

---

# 🚀 Deployment Requirements

## Server

* Run continuously
* Accept multiple clients

---

## Client

* Auto connect to server
* Stable communication

---

# 📌 Development Rules

* Follow MVC architecture strictly
* Follow repository-service pattern
* Do NOT put business logic inside GUI
* Keep code modular and readable
* Use shared protocol format
* Keep socket layer separated from GUI

---

# 🔄 System Flow

```text
Client GUI
   ↓
Client Controller
   ↓
Client Service
   ↓
Socket Client
   ↓
🌐 Network
   ↓
Socket Server
   ↓
Server Controller
   ↓
Server Service
   ↓
Repository Layer
   ↓
SQL Server Database
```

---

# 🎯 Final Goal

Build a professional Internet Cafe Management System similar to commercial software:

* Real-time computer management
* Time-based billing
* Client-server communication
* Beautiful GUI
* Stable database system
* Multi-client support

---
