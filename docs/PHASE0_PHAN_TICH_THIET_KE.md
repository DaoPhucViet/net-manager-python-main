# PHASE 0: PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG
## Quản Lý Quán Game - Game Store Manager
### Người thực hiện: [TÊN NGƯỜI 1]

---

## MỤC LỤC

1. Giới thiệu đề tài
2. Phân tích yêu cầu hệ thống
3. Thiết kế kiến trúc hệ thống
4. Thiết kế cơ sở dữ liệu
5. Thiết kế giao diện người dùng
6. Kết luận

---

## 1. GIỚI THIỆU ĐỀ TÀI

### 1.1. Tên đề tài
**HỆ THỐNG QUẢN LÝ QUÁN GAME**

### 1.2. Mô tả đề tài
Hệ thống quản lý quán game là ứng dụng Python sử dụng mô hình Client-Server để quản lý hoạt động kinh doanh của quán net/gaming center.

### 1.3. Mục tiêu
- Quản lý máy tính trong quán
- Quản lý tài khoản khách hàng
- Tính tiền theo thời gian sử dụng
- Quản lý phiên chơi
- Gọi đồ ăn/nước uống
- Thống kê doanh thu
- Giao tiếp thời gian thực giữa server và client

---

## 2. PHÂN TÍCH YÊU CẦU HỆ THỐNG

### 2.1. Yêu cầu chức năng

#### 2.1.1. Quản lý máy tính
| STT | Chức năng | Mô tả |
|-----|-----------|-------|
| 1 | Xem danh sách máy | Hiển thị tất cả máy tính trong quán |
| 2 | Theo dõi trạng thái | TRỐNG, ĐANG SỬ DỤNG, BẢO TRÌ, KHÓA |
| 3 | Bật/Tắt máy | Điều khiển từ xa |
| 4 | Khóa/Mở khóa máy | Hạn chế sử dụng |

#### 2.1.2. Quản lý khách hàng
| STT | Chức năng | Mô tả |
|-----|-----------|-------|
| 1 | Đăng ký | Tạo tài khoản mới |
| 2 | Đăng nhập | Xác thực tài khoản |
| 3 | Nạp tiền | Tăng số dư tài khoản |
| 4 | Xem thông tin | Thông tin cá nhân, số dư |
| 5 | Khóa tài khoản | Hạn chế truy cập |

#### 2.1.3. Quản lý phiên chơi
| STT | Chức năng | Mô tả |
|-----|-----------|-------|
| 1 | Bắt đầu phiên | Chọn máy, bắt đầu tính giờ |
| 2 | Kết thúc phiên | Tính tiền, cập nhật số dư |
| 3 | Theo dõi thời gian | Hiển thị thời gian chơi thực |
| 4 | Tính tiền tự động | Theo bảng giá quy định |

#### 2.1.4. Quản lý hóa đơn
| STT | Chức năng | Mô tả |
|-----|-----------|-------|
| 1 | Tạo hóa đơn | Phiên chơi, dịch vụ, nạp tiền |
| 2 | Thanh toán | Tiền mặt, chuyển khoản, ví điện tử |
| 3 | Xuất hóa đơn | In thông tin thanh toán |
| 4 | Lịch sử hóa đơn | Xem lại các hóa đơn cũ |

#### 2.1.5. Quản lý dịch vụ
| STT | Chức năng | Mô tả |
|-----|-----------|-------|
| 1 | Xem danh sách | Đồ ăn, nước uống, thẻ game |
| 2 | Đặt dịch vụ | Gọi món từ máy khách |
| 3 | Giao dịch vụ | Cập nhật trạng thái đơn |
| 4 | Quản lý tồn kho | Theo dõi số lượng |

#### 2.1.6. Thống kê báo cáo
| STT | Chức năng | Mô tả |
|-----|-----------|-------|
| 1 | Doanh thu ngày | Tổng thu trong ngày |
| 2 | Doanh thu tháng | Tổng thu trong tháng |
| 3 | Top khách hàng | Khách chi tiêu nhiều nhất |
| 4 | Top máy sử dụng | Máy được sử dụng nhiều nhất |

### 2.2. Yêu cầu phi chức năng

#### 2.2.1. Hiệu năng
- Hệ thống phản hồi trong vòng 2 giây
- Hỗ trợ đồng thời 50 máy khách
- Xử lý 100 giao dịch/giây

#### 2.2.2. Bảo mật
- Mã hóa mật khẩu (không lưu plain text)
- Kiểm tra dữ liệu đầu vào
- Phân quyền người dùng
- Chống SQL Injection

#### 2.2.3. Độ tin cậy
- Sao lưu dữ liệu định kỳ
- Khôi phục khi có lỗi
- Ghi log hệ thống

---

## 3. THIẾT KẾ KIẾN TRÚC HỆ THỐNG

### 3.1. Mô hình kiến trúc

```
┌─────────────────────────────────────────────────────────────┐
│                      CLIENT (PyQt5)                         │
│  ┌─────────┐    ┌─────────────┐    ┌─────────────────────┐  │
│  │   GUI   │ →  │ Controller  │ →  │   Socket Client    │  │
│  └─────────┘    └─────────────┘    └──────────┬──────────┘  │
└──────────────────────────────────────────────┼──────────────┘
                                               │
                    ┌──────────────────────────┴──────────────┐
                    │              NETWORK (TCP Socket)       │
                    └──────────────────────────────────────────┘
                                               │
┌──────────────────────────────────────────────┼──────────────┐
│                      SERVER                   │              │
│  ┌──────────────────┐    ┌──────────────────┴──────────┐   │
│  │  Socket Server   │ →  │       Controller             │   │
│  └──────────────────┘    └──────────────────┬──────────┘   │
│                                              │              │
│  ┌───────────────────────────────────────────┴───────────┐   │
│  │                    SERVICE LAYER                      │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌─────────┐  │   │
│  │  │  Auth    │ │ Session  │ │  Billing │ │Service  │  │   │
│  │  │ Service  │ │ Service  │ │ Service  │ │ Service │  │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └─────────┘  │   │
│  └───────────────────────────────────────────────────────┘   │
│                                              │              │
│  ┌───────────────────────────────────────────┴───────────┐   │
│  │                REPOSITORY LAYER                       │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌─────────┐  │   │
│  │  │Customer  │ │ Computer │ │ Session  │ │ Invoice │  │   │
│  │  │Repository│ │Repository │ │Repository│ │Repository│  │   │
│  │  └──────────┘ └──────────┘ └──────────┘ └─────────┘  │   │
│  └───────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
                                               │
                    ┌──────────────────────────┴──────────────┐
                    │         SQL SERVER DATABASE             │
                    │  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐   │
                    │  │ MAY  │ │ KH   │ │ PH   │ │ HD   │   │
                    │  │ TRAM │ │ HANG │ │ IEN  │ │ ON   │   │
                    │  └──────┘ └──────┘ └──────┘ └──────┘   │
                    └──────────────────────────────────────────┘
```

### 3.2. Luồng xử lý dữ liệu

```
Client GUI
    ↓
Client Controller
    ↓
Client Service
    ↓
Socket Client
    ↓
🌐 Network (TCP)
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

### 3.3. Cấu trúc thư mục dự án

```
BTL_PY/
├── server/                    # Server application
│   ├── main.py               # Entry point
│   ├── config/               # Configuration
│   │   ├── settings.py       # Server settings
│   │   └── .env              # Environment variables
│   ├── app/
│   │   ├── repositories/     # Repository layer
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
│   │   └── services/         # Service layer
│   ├── database/             # Database connection
│   │   └── db.py
├── client/                    # Client application
│   ├── main.py               # Entry point
│   ├── config/               # Configuration
│   │   ├── settings.py
│   │   └── .env
│   └── app/                  # Client logic
├── shared/                    # Shared code
│   ├── models/               # Data models
│   ├── protocol/             # Message protocol
│   ├── constants/            # Constants
│   └── utils/                # Utilities
├── tests/                     # Unit tests
├── docs/                      # Documentation
├── requirements.txt          # Dependencies
├── run_server.py            # Run server
└── run_client.py            # Run client
```

---

## 4. THIẾT KẾ CƠ SỞ DỮ LIỆU

### 4.1. Sơ đồ ERD

```
┌─────────────┐       ┌─────────────┐       ┌─────────────┐
│  KHACHHANG  │       │   PHIENCHOI  │       │   MAYTRAM   │
├─────────────┤       ├─────────────┤       ├─────────────┤
│ MAKHACHHANG │───────│ MAKHACHHANG │───────│   MAMAY     │
│ HOTEN       │       │ MAPHIEN     │       │ TENMAY      │
│ SODIENTHOAI │       │ MAMAY       │───────│ LOAIMAY     │
│ TENDANGNHAP │       │ THOIGIANBD  │       │ TRANGTHAI   │
│ MATKHAU     │       │ THOIGIANKT  │       │ VITRI       │
│ SODU        │       │ TONGPHUT    │       └─────────────┘
│ LOAIKHACH   │       │ THANHTIEN   │
│ TRANGTHAI   │       │ TRANGTHAI   │
└─────────────┘       └─────────────┘
       │                    │
       │                    │
       │                    │
       ▼                    ▼
┌─────────────┐       ┌─────────────┐       ┌─────────────┐
│   HOADON    │       │ DONDICHVU   │       │  DICHVU     │
├─────────────┤       ├─────────────┤       ├─────────────┤
│ MAHOADON    │       │ MADONDICHVU │       │ MADICHVU    │
│ MAKHACHHANG │───────│ MAKHACHHANG │───────│ TENDICHVU   │
│ MAPHIEN     │       │ MAPHIEN     │       │ LOAIDICHVU  │
│ NGAYLAP     │       │ MAMAY       │       │ DONGIA      │
│ TONGTIEN    │       │ TONGTIEN    │       │ SOLUONGTON  │
│ TRANGTHAI   │       │ TRANGTHAI   │       │ TRANGTHAI   │
└─────────────┘       └─────────────┘       └─────────────┘
       │                    │
       │                    │
       ▼                    ▼
┌─────────────┐       ┌─────────────┐
│CHITIETHOADON│       │CHITIETDONDV │
├─────────────┤       ├─────────────┤
│ MACHITIET   │       │ MACHITIET   │
│ MAHOADON    │───────│ MADONDICHVU │
│ LOAIMUC     │       │ MADICHVU    │──────
│ MOTA        │       │ SOLUONG     │
│ SOLUONG     │       │ THANHTIEN   │
│ DONGIA      │       └─────────────┘
│ THANHTIEN   │             │
└─────────────┘             │
                            │
       ┌────────────────────┘
       ▼
┌─────────────┐       ┌─────────────┐       ┌─────────────┐
│    GAME     │       │  MAY_GAME   │       │  BANGGIA    │
├─────────────┤       ├─────────────┤       ├─────────────┤
│ MAGAME      │───────│ MAMAY       │       │ MABANGGIA   │
│ TENGAME     │       │ MAGAME      │       │ LOAIMAY     │
│ THELOAI     │       │ TRANGTHAICD │       │ LOAINGAY    │
│ TRANGTHAI   │       └─────────────┘       │ GIOBATDAU   │
└─────────────┘                              │ GIOKETTHUC  │
                                              │ DONGIAGIO   │
                                              │ TRANGTHAI   │
                                              └─────────────┘

┌─────────────┐       ┌─────────────┐
│ KHUYENMAI   │       │NHATKYHETHONG│
├─────────────┤       ├─────────────┤
│ MAKHUYENMAI │       │ MANHATKY    │
│ TENKHUYENMAI│       │ HANHDONG    │
│ LOAIKM      │       │ DOITUONG    │
│ GIATRIGIAM  │       │ MADOITUONG  │
│ NGAYBATDAU  │       │ THOIGIAN    │
│ NGAYKETTHUC │       │ NOIDUNG     │
│ TRANGTHAI   │
└─────────────┘
```

### 4.2. Danh sách bảng

| STT | Tên bảng | Mô tả |
|-----|----------|-------|
| 1 | MAYTRAM | Máy trạm trong quán |
| 2 | KHACHHANG | Thông tin khách hàng |
| 3 | PHIENCHOI | Phiên chơi của khách |
| 4 | HOADON | Hóa đơn thanh toán |
| 5 | CHITIETHOADON | Chi tiết hóa đơn |
| 6 | DICHVU | Dịch vụ (đồ ăn, nước, thẻ) |
| 7 | DONDICHVU | Đơn dịch vụ |
| 8 | CHITIETDONDICHVU | Chi tiết đơn dịch vụ |
| 9 | GAME | Thông tin game |
| 10 | MAY_GAME | Game cài trên máy |
| 11 | BANGGIA | Bảng giá theo giờ |
| 12 | KHUYENMAI | Khuyến mãi |
| 13 | NHATKYHETHONG | Nhật ký hệ thống |

---

## 5. THIẾT KẾ GIAO DIỆN NGƯỜI DÙNG

### 5.1. Màn hình Server (Quản trị)

#### 5.1.1. Giao diện chính
- Header: Logo, thông tin đăng nhập
- Sidebar: Menu chức năng
- Content: Nội dung chính
- Footer: Thông tin hệ thống

#### 5.1.2. Các màn hình con
| STT | Màn hình | Chức năng |
|-----|----------|-----------|
| 1 | Dashboard | Tổng quan hệ thống |
| 2 | Quản lý máy | Danh sách, trạng thái máy |
| 3 | Quản lý khách | Danh sách, thông tin KH |
| 4 | Quản lý phiên | Phiên đang chơi |
| 5 | Hóa đơn | Danh sách, tạo hóa đơn |
| 6 | Dịch vụ | Quản lý đồ ăn/nước |
| 7 | Thống kê | Báo cáo doanh thu |
| 8 | Cài đặt | Hệ thống, bảng giá |

### 5.2. Màn hình Client (Máy khách)

#### 5.2.1. Màn hình khóa
- Hình nền quán game
- Logo quán
- Thông tin máy
- Hướng dẫn đăng nhập

#### 5.2.2. Màn hình người dùng
| STT | Màn hình | Chức năng |
|-----|----------|-----------|
| 1 | Thông tin | Số dư, thời gian chơi |
| 2 | Đặt dịch vụ | Gọi đồ ăn/nước |
| 3 | Lịch sử | Hóa đơn, giao dịch |

### 5.3. Màu sắc và phong cách
- **Phong cách**: Gaming hiện đại, Dark theme
- **Màu chính**: Đen, xám đậm
- **Màu accent**: Xanh dương, xanh lá
- **Font chữ**: Sans-serif, dễ đọc

---

## 6. KẾT LUẬN

### 6.1. Tổng kết
Phase 0 đã hoàn thành:
- Phân tích đầy đủ yêu cầu hệ thống
- Thiết kế kiến trúc Client-Server
- Thiết kế cơ sở dữ liệu 13 bảng
- Xác định luồng xử lý dữ liệu
- Lên kế hoạch giao diện người dùng

### 6.2. Hướng phát triển
- Phase 1: Triển khai Database
- Phase 2: Triển khai Repository Layer
- Phase 3: Triển khai Service Layer
- Phase 4: Socket Communication
- Phase 5: GUI Implementation

---

**Người thực hiện**: [Tên người 1]
**Ngày**: [Ngày làm báo cáo]
