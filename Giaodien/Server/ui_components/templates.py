MACHINE_STATUS = ["TRỐNG", "ĐANG SỬ DỤNG", "BẢO TRÌ", "KHÓA"]
MACHINE_TYPES = ["THƯỜNG", "VIP"]
PAYMENT_METHODS = ["TIỀN MẶT", "CHUYỂN KHOẢN", "VÍ ĐIỆN TỬ", "SỐ DƯ TÀI KHOẢN"]
SERVICE_ORDER_STATUS = ["ĐÃ GỌI", "ĐÃ GIAO", "ĐÃ THANH TOÁN", "ĐÃ HỦY"]
INSTALL_STATUS = ["ĐÃ CÀI", "LỖI", "ĐANG CẬP NHẬT", "ĐÃ GỠ"]
PROMOTION_TYPES = ["PHẦN TRĂM", "SỐ TIỀN"]
PROMOTION_STATUS = ["ÁP DỤNG", "HẾT HẠN", "NGỪNG ÁP DỤNG"]
PRICE_STATUS = ["ÁP DỤNG", "NGỪNG ÁP DỤNG"]
CUSTOMER_STATUS = ["HOẠT ĐỘNG", "KHÓA"]
INVOICE_STATUS = ["CHƯA THANH TOÁN", "ĐÃ THANH TOÁN", "ĐÃ HỦY"]
SESSION_STATUS = ["ĐANG CHƠI", "ĐÃ KẾT THÚC", "ĐÃ HỦY"]
SERVICE_TYPES = ["ĐỒ ĂN", "NƯỚC UỐNG", "THẺ GAME", "DỊCH VỤ KHÁC"]
GAME_GENRES = ["MOBA", "FPS", "RPG", "SPORT", "CASUAL", "OFFLINE"]
LOG_ACTIONS = ["THÊM", "SỬA", "XÓA", "ĐĂNG NHẬP", "THANH TOÁN", "SAO LƯU", "KHÔI PHỤC"]
LOG_OBJECTS = ["MAYTRAM", "KHACHHANG", "PHIENCHOI", "HOADON", "DICHVU", "GAME", "BANGGIA", "KHUYENMAI"]


def field(name, label, kind="text", required=False, options=None, placeholder="", readonly=False):
    return {
        "name": name,
        "label": label,
        "kind": kind,
        "required": required,
        "options": options or [],
        "placeholder": placeholder,
        "readonly": readonly,
    }


def table(title, columns):
    return {"title": title, "columns": columns}


TEMPLATES = {
    "workstation_form": {
        "fields": [
            field("MAMAY", "MAMAY", required=True),
            field("TENMAY", "TENMAY", required=True),
            field("LOAIMAY", "LOAIMAY", "combo", required=True, options=MACHINE_TYPES),
            field("TRANGTHAI", "TRANGTHAI", "combo", required=True, options=MACHINE_STATUS),
            field("IPMAY", "IP máy/LAN", placeholder="192.168.1.x"),
            field("GHICHU", "Ghi chú", "textarea"),
        ],
        "validation": ["MAMAY không được rỗng", "TENMAY không được rỗng", "LOAIMAY/TRANGTHAI phải đúng enum database"],
    },
    "workstation_status": {
        "fields": [
            field("MAMAY", "Máy trạm", "combo", required=True, options=["PC01", "PC02", "PC03"]),
            field("TRANGTHAI", "Trạng thái mới", "combo", required=True, options=MACHINE_STATUS),
            field("LYDO", "Lý do", "textarea", required=True),
        ],
    },
    "workstation_detail": {
        "fields": [
            field("MAMAY", "MAMAY", readonly=True),
            field("TENMAY", "TENMAY", readonly=True),
            field("LOAIMAY", "LOAIMAY", readonly=True),
            field("TRANGTHAI", "TRANGTHAI", readonly=True),
            field("IPMAY", "IP máy", readonly=True),
        ],
        "tables": [
            table("Game đã cài trên máy", ["MAGAME", "TENGAME", "TRANGTHAICAIDAT", "PHIENBANCAI"]),
            table("Phiên chơi hiện tại", ["MAPHIEN", "Khách hàng", "Bắt đầu", "Thời lượng", "Tạm tính"]),
        ],
    },
    "confirm_delete": {
        "kind": "confirm",
        "fields": [field("CONFIRM", "Nhập XOA để xác nhận", required=True, placeholder="XOA")],
        "validation": ["Thao tác xóa bắt buộc nhập XOA trước khi thực hiện"],
    },
    "remote_control": {
        "fields": [
            field("MAMAY", "Máy trạm", "combo", required=True, options=["PC01", "PC02", "PC03"]),
            field("LENH", "Lệnh điều khiển", "combo", required=True, options=["MỞ KHÓA", "KHÓA", "BẢO TRÌ", "KẾT THÚC SỬ DỤNG"]),
            field("NOIDUNG", "Tin nhắn/lý do", "textarea"),
        ],
    },
    "customer_form": {
        "fields": [
            field("HOTEN", "Họ tên", required=True),
            field("TENDANGNHAP", "Tài khoản", required=True),
            field("MATKHAU", "Mật khẩu", "password", required=True),
            field("SODIENTHOAI", "Số điện thoại", required=True),
            field("TRANGTHAI", "Trạng thái", "combo", required=True, options=["HOẠT ĐỘNG", "KHÓA"]),
        ],
        "validation": ["Họ tên, Tài khoản, Mật khẩu, SĐT, Trạng thái không được rỗng", "Số điện thoại phải đủ 10 số"],
    },
    "customer_detail": {
        "fields": [
            field("MAKHACHHANG", "MAKHACHHANG", readonly=True),
            field("HOTEN", "HOTEN", readonly=True),
            field("TENDANGNHAP", "TENDANGNHAP", readonly=True),
            field("SODIENTHOAI", "SODIENTHOAI", readonly=True),
            field("SODU", "SODU", readonly=True),
            field("TRANGTHAI", "TRANGTHAI", readonly=True),
        ],
        "tables": [
            table("Lịch sử phiên chơi", ["MAPHIEN", "TENMAY", "Bắt đầu", "Kết thúc", "Tiền giờ"]),
            table("Lịch sử thanh toán", ["MAHOADON", "Tổng tiền", "Phương thức", "Thời gian", "Trạng thái"]),
            table("Lịch sử gọi dịch vụ", ["MADON", "TENDICHVU", "Số lượng", "Thành tiền", "Trạng thái"]),
        ],
    },
    "deposit": {
        "fields": [
            field("MAKHACHHANG", "Khách hàng", "combo", required=True, options=["KH001 - Nguyễn Văn A", "KH002 - Lê Hoàng Nam"]),
            field("SOTIEN", "Số tiền nạp", "money", required=True, placeholder="100000"),
            field("PHUONGTHUC", "Phương thức", "combo", required=True, options=PAYMENT_METHODS[:-1]),
            field("GHICHU", "Ghi chú", "textarea"),
        ],
    },
    "toggle_lock": {
        "fields": [
            field("MAKHACHHANG", "Khách hàng", "combo", required=True, options=["KH001 - Nguyễn Văn A", "KH002 - Lê Hoàng Nam"]),
            field("TRANGTHAI", "Trạng thái mới", "combo", required=True, options=CUSTOMER_STATUS),
            field("LYDO", "Lý do", "textarea", required=True),
        ],
    },
    "change_password": {
        "fields": [
            field("MAKHACHHANG", "Khách hàng", "combo", required=True, options=["KH001 - Nguyễn Văn A", "KH002 - Lê Hoàng Nam"]),
            field("SDT_XACMINH", "Nhập SĐT để xác minh", "text", required=True, placeholder="Nhập số điện thoại chính xác"),
            field("MATKHAUMOI", "Mật khẩu mới", "password", required=True, placeholder="Ít nhất 1 ký tự"),
        ],
    },
    "add_playtime": {
        "fields": [
            field("MAKHACHHANG", "Khách hàng", "combo", required=True, options=["KH001 - Nguyễn Văn A", "KH002 - Lê Hoàng Nam"]),
            field("SOPHUT", "Số phút cần cộng", "number", required=True, placeholder="VD: 60"),
            field("LYDO", "Lý do", "textarea"),
        ],
    },
    "deduct_playtime": {
        "fields": [
            field("MAKHACHHANG", "Khách hàng", "combo", required=True, options=["KH001 - Nguyễn Văn A", "KH002 - Lê Hoàng Nam"]),
            field("SOPHUT", "Số phút cần trừ", "number", required=True, placeholder="VD: 30"),
            field("LYDO", "Lý do", "textarea"),
        ],
    },
    "history_table": {
        "tables": [table("Dữ liệu lịch sử", ["Mã", "Thời gian", "Đối tượng", "Nội dung", "Số tiền", "Trạng thái"])],
    },
    "session_start": {
        "fields": [
            field("MAPHIEN", "MAPHIEN", required=True),
            field("LOAIKHACH", "Loại khách", "combo", required=True, options=["THÀNH VIÊN", "VÃNG LAI"]),
            field("MAKHACHHANG", "Khách hàng", "combo", options=["KH001 - Nguyễn Văn A", "KH002 - Lê Hoàng Nam"]),
            field("MAMAY", "Máy trống", "combo", required=True, options=["PC02", "PC06", "PC09"]),
            field("THOIGIANBATDAU", "Thời gian bắt đầu", "datetime", required=True),
        ],
    },
    "session_end": {
        "fields": [
            field("MAPHIEN", "Phiên chơi", "combo", required=True, options=["P001 - PC01", "P002 - PC05"]),
            field("THOIGIANKETTHUC", "Thời gian kết thúc", "datetime", required=True),
            field("TIENGIO", "Tiền giờ", "money", readonly=True),
            field("TIENDICHVU", "Tiền dịch vụ", "money", readonly=True),
            field("GIAMGIA", "Giảm giá", "money"),
            field("TONGTIEN", "Tổng tiền", "money", readonly=True),
        ],
    },
    "session_transfer": {
        "fields": [
            field("MAPHIEN", "Phiên chơi", "combo", required=True, options=["P001 - PC01", "P002 - PC05"]),
            field("MAMAY_CU", "Máy hiện tại", readonly=True),
            field("MAMAY_MOI", "Máy trống mới", "combo", required=True, options=["PC02", "PC06", "PC09"]),
            field("LYDO", "Lý do chuyển máy", "textarea"),
        ],
    },
    "session_detail": {
        "fields": [
            field("MAPHIEN", "MAPHIEN", readonly=True),
            field("Khách hàng", "Khách hàng", readonly=True),
            field("TENMAY", "TENMAY", readonly=True),
            field("THOIGIANBATDAU", "Bắt đầu", readonly=True),
            field("THOILUONG", "Thời lượng realtime", readonly=True),
            field("TAMTINH", "Tạm tính", readonly=True),
        ],
        "tables": [table("Dịch vụ trong phiên", ["MADICHVU", "TENDICHVU", "Số lượng", "Thành tiền", "Trạng thái"])],
    },
    "invoice_form": {
        "fields": [
            field("MAHOADON", "MAHOADON", required=True),
            field("MAPHIEN", "Phiên chơi", "combo", required=True, options=["P001 - PC01", "P002 - PC05"]),
            field("TIENGIO", "TIENGIO", "money", required=True),
            field("TIENDICHVU", "TIENDICHVU", "money"),
            field("GIAMGIA", "GIAMGIA", "money"),
            field("TONGTIEN", "TONGTIEN", "money", readonly=True),
            field("PHUONGTHUCTHANHTOAN", "PHUONGTHUCTHANHTOAN", "combo", required=True, options=PAYMENT_METHODS),
            field("TRANGTHAI", "TRANGTHAI", "combo", required=True, options=INVOICE_STATUS),
        ],
    },
    "invoice_detail": {
        "fields": [
            field("MAHOADON", "MAHOADON", readonly=True),
            field("Khách hàng", "Khách hàng", readonly=True),
            field("TENMAY", "TENMAY", readonly=True),
            field("TONGTIEN", "TONGTIEN", readonly=True),
            field("PHUONGTHUCTHANHTOAN", "PHUONGTHUCTHANHTOAN", readonly=True),
        ],
        "tables": [table("CHITIETHOADON", ["MACHITIET", "Loại", "Tên", "Số lượng", "Đơn giá", "Thành tiền"])],
    },
    "payment_confirm": {
        "kind": "confirm",
        "fields": [
            field("MAHOADON", "Hóa đơn", "combo", required=True, options=["HD001", "HD002"]),
            field("PHUONGTHUCTHANHTOAN", "Phương thức", "combo", required=True, options=PAYMENT_METHODS),
            field("CONFIRM", "Nhập THANHTOAN để xác nhận", required=True, placeholder="THANHTOAN"),
        ],
    },
    "invoice_preview": {
        "fields": [field("MAHOADON", "Hóa đơn", "combo", required=True, options=["HD001", "HD002"])],
        "preview": "GAME CAFE MANAGER\nHÓA ĐƠN THANH TOÁN\nTiền giờ: 0 VNĐ\nDịch vụ: 0 VNĐ\nGiảm giá: 0 VNĐ\nTổng tiền: 0 VNĐ",
    },
    "payment_filter": {
        "fields": [
            field("TU_NGAY", "Từ ngày", "date"),
            field("DEN_NGAY", "Đến ngày", "date"),
            field("MAKHACHHANG", "Khách hàng", "combo", options=["Tất cả", "KH001", "KH002"]),
            field("TRANGTHAI", "Trạng thái", "combo", options=["Tất cả"] + INVOICE_STATUS),
            field("PHUONGTHUCTHANHTOAN", "Phương thức", "combo", options=["Tất cả"] + PAYMENT_METHODS),
        ],
    },
    "service_form": {
        "fields": [
            field("MADICHVU", "MADICHVU", required=True),
            field("TENDICHVU", "TENDICHVU", required=True),
            field("LOAIDICHVU", "LOAIDICHVU", "combo", required=True, options=SERVICE_TYPES),
            field("DONGIA", "DONGIA", "money", required=True),
            field("SOLUONGTON", "SOLUONGTON", "number", required=True),
            field("DONVI", "DONVI"),
            field("TRANGTHAI", "TRANGTHAI", "combo", options=["ĐANG BÁN", "NGỪNG BÁN"]),
        ],
    },
    "stock_update": {
        "fields": [
            field("MADICHVU", "Dịch vụ", "combo", required=True, options=["DV001 - Nước suối", "DV002 - Mì ly"]),
            field("SOLUONGTON", "Số lượng tồn mới", "number", required=True),
            field("LYDO", "Lý do cập nhật", "textarea"),
        ],
    },
    "order_form": {
        "fields": [
            field("MADON", "MADON", required=True),
            field("MAPHIEN", "Phiên chơi/máy", "combo", required=True, options=["P001 - PC01", "P002 - PC05"]),
            field("MADICHVU", "Dịch vụ", "combo", required=True, options=["DV001 - Nước suối", "DV002 - Mì ly"]),
            field("SOLUONG", "SOLUONG", "number", required=True),
            field("DONGIA", "DONGIA", "money", readonly=True),
            field("THANHTIEN", "THANHTIEN", "money", readonly=True),
            field("TRANGTHAI", "TRANGTHAI", "combo", required=True, options=SERVICE_ORDER_STATUS),
        ],
    },
    "order_detail": {
        "fields": [
            field("MADON", "MADON", readonly=True),
            field("Khách hàng", "Khách hàng", readonly=True),
            field("TENMAY", "TENMAY", readonly=True),
            field("TONGTIEN", "TONGTIEN", readonly=True),
            field("TRANGTHAI", "TRANGTHAI", readonly=True),
        ],
        "tables": [table("CHITIETDONDICHVU", ["MADICHVU", "TENDICHVU", "Số lượng", "Đơn giá", "Thành tiền"])],
    },
    "order_status": {
        "fields": [
            field("MADON", "Đơn dịch vụ", "combo", required=True, options=["DON001", "DON002"]),
            field("TRANGTHAI", "Trạng thái mới", "combo", required=True, options=SERVICE_ORDER_STATUS),
            field("GHICHU", "Ghi chú", "textarea"),
        ],
    },
    "game_form": {
        "fields": [
            field("MAGAME", "MAGAME", required=True),
            field("TENGAME", "TENGAME", required=True),
            field("THELOAI", "THELOAI", "combo", required=True, options=GAME_GENRES),
            field("DUNGLUONG", "DUNGLUONG"),
            field("PHIENBAN", "PHIENBAN"),
            field("NHAPHATHANH", "NHAPHATHANH"),
        ],
    },
    "game_detail": {
        "fields": [
            field("MAGAME", "MAGAME", readonly=True),
            field("TENGAME", "TENGAME", readonly=True),
            field("THELOAI", "THELOAI", readonly=True),
            field("PHIENBAN", "PHIENBAN", readonly=True),
        ],
        "tables": [table("Máy đã cài game", ["MAMAY", "TENMAY", "TRANGTHAICAIDAT", "PHIENBANCAI", "NGAYCAPNHAT"])],
    },
    "machine_game": {
        "fields": [
            field("MAMAY", "Máy trạm", "combo", required=True, options=["PC01", "PC02", "PC03"]),
            field("MAGAME", "Game", "combo", required=True, options=["GAME001 - Liên Minh", "GAME002 - Valorant"]),
            field("TRANGTHAICAIDAT", "TRANGTHAICAIDAT", "combo", required=True, options=INSTALL_STATUS),
            field("PHIENBANCAI", "PHIENBANCAI"),
            field("GHICHU", "Ghi chú", "textarea"),
        ],
    },
    "price_form": {
        "fields": [
            field("MABANGGIA", "MABANGGIA", required=True),
            field("TENBANGGIA", "TENBANGGIA", required=True),
            field("LOAIMAY", "LOAIMAY", "combo", required=True, options=MACHINE_TYPES),
            field("LOAINGAY", "LOAINGAY", "combo", options=["NGÀY THƯỜNG", "CUỐI TUẦN", "NGÀY LỄ"]),
            field("GIATIEN", "GIATIEN", "money", required=True),
            field("GIOBATDAU", "GIOBATDAU", placeholder="HH:mm"),
            field("GIOKETTHUC", "GIOKETTHUC", placeholder="HH:mm"),
            field("TRANGTHAI", "TRANGTHAI", "combo", required=True, options=PRICE_STATUS),
        ],
    },
    "promotion_form": {
        "fields": [
            field("MAKHUYENMAI", "MAKHUYENMAI", required=True),
            field("TENKHUYENMAI", "TENKHUYENMAI", required=True),
            field("LOAIKHUYENMAI", "LOAIKHUYENMAI", "combo", required=True, options=PROMOTION_TYPES),
            field("GIATRI", "GIATRI", "money", required=True),
            field("NGAYBATDAU", "NGAYBATDAU", "date", required=True),
            field("NGAYKETTHUC", "NGAYKETTHUC", "date", required=True),
            field("DIEUKIENAPDUNG", "DIEUKIENAPDUNG", "textarea"),
            field("TRANGTHAI", "TRANGTHAI", "combo", required=True, options=PROMOTION_STATUS),
        ],
    },
    "promotion_check": {
        "fields": [
            field("MAKHUYENMAI", "Khuyến mãi", "combo", required=True, options=["KM001", "KM002"]),
            field("NGAYKIEMTRA", "Ngày kiểm tra", "date", required=True),
        ],
        "tables": [table("Kết quả kiểm tra", ["MAKHUYENMAI", "Loại", "Giá trị", "Ngày bắt đầu", "Ngày kết thúc", "Trạng thái"])],
    },
    "report": {
        "fields": [
            field("TU_NGAY", "Từ ngày", "date"),
            field("DEN_NGAY", "Đến ngày", "date"),
            field("KIEU_BAOCAO", "Kiểu báo cáo", "combo", options=["NGÀY", "THÁNG", "KHOẢNG THỜI GIAN"]),
        ],
        "tables": [table("Bảng dữ liệu chi tiết", ["Thời gian", "Doanh thu", "Số phiên", "Số khách", "Dịch vụ", "Ghi chú"])],
    },
    "system_config": {
        "fields": [
            field("TENQUAN", "Tên quán", required=True),
            field("DIACHI", "Địa chỉ"),
            field("SODIENTHOAI", "Số điện thoại"),
            field("CHE_DO_BACKUP", "Chế độ sao lưu", "combo", options=["THỦ CÔNG", "HẰNG NGÀY", "HẰNG TUẦN"]),
        ],
    },
    "log_detail": {
        "fields": [
            field("MANHATKY", "MANHATKY", readonly=True),
            field("THOIGIAN", "THOIGIAN", readonly=True),
            field("TAIKHOAN", "Tài khoản", readonly=True),
            field("HANHDONG", "HANHDONG", readonly=True),
            field("DOITUONG", "DOITUONG", readonly=True),
            field("NOIDUNG", "NOIDUNG", "textarea", readonly=True),
            field("IP", "IP", readonly=True),
        ],
    },
    "log_filter": {
        "fields": [
            field("TU_NGAY", "Từ ngày", "date"),
            field("DEN_NGAY", "Đến ngày", "date"),
            field("HANHDONG", "HANHDONG", "combo", options=["Tất cả"] + LOG_ACTIONS),
            field("DOITUONG", "DOITUONG", "combo", options=["Tất cả"] + LOG_OBJECTS),
        ],
    },
    "backup_restore": {
        "fields": [
            field("CHE_DO", "Thao tác", "combo", required=True, options=["SAO LƯU", "KHÔI PHỤC"]),
            field("DUONG_DAN", "Đường dẫn file"),
            field("CONFIRM", "Nhập BACKUP hoặc RESTORE để xác nhận"),
        ],
    },
    "permissions": {
        "fields": [
            field("TAIKHOAN", "Tài khoản quản trị", "combo", required=True, options=["admin", "staff01"]),
            field("VAITRO", "Vai trò", "combo", required=True, options=["ADMIN", "QUẢN LÝ", "NHÂN VIÊN"]),
            field("QUYEN", "Quyền chức năng", "textarea", placeholder="MAYTRAM, KHACHHANG, HOADON..."),
        ],
    },
}
