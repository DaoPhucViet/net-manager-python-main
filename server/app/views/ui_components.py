"""
UI Components cho Server Dashboard
Tích hợp từ Giaodien để hỗ trợ dialog builder
"""
import json
import re
from copy import deepcopy
from pathlib import Path

# Base dir cho UI components
BASE_DIR = Path(__file__).resolve().parent


def get_ui_components_dir():
    """Lấy đường dẫn tới thư mục ui_components"""
    giaodien_dir = BASE_DIR.parent.parent.parent / "Giaodien" / "Server" / "ui_components"
    if giaodien_dir.exists():
        return giaodien_dir
    return BASE_DIR / "ui_components"


def load_component_spec(relative_path):
    """Load component spec từ JSON file"""
    ui_dir = get_ui_components_dir()
    path = ui_dir / relative_path
    
    if not path.exists():
        # Trả về spec mặc định
        return get_default_spec(relative_path)
    
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
        return spec
    except Exception:
        return get_default_spec(relative_path)


def get_default_spec(relative_path):
    """Trả về spec mặc định dựa trên path"""
    name = Path(relative_path).stem
    
    specs = {
        "add_customer": {
            "title": "Thêm khách hàng mới",
            "subtitle": "Điền thông tin để tạo tài khoản khách hàng",
            "fields": [
                {"name": "TENKHACHHANG", "label": "Họ tên", "kind": "text", "required": True},
                {"name": "SDT", "label": "Số điện thoại", "kind": "text", "required": True},
                {"name": "TENDANGNHAP", "label": "Tên đăng nhập", "kind": "text", "required": True},
                {"name": "MATKHAU", "label": "Mật khẩu", "kind": "password", "required": True},
            ]
        },
        "edit_customer": {
            "title": "Sửa thông tin khách hàng",
            "subtitle": "Cập nhật thông tin khách hàng",
            "fields": [
                {"name": "TENKHACHHANG", "label": "Họ tên", "kind": "text"},
                {"name": "SDT", "label": "Số điện thoại", "kind": "text"},
            ]
        },
        "deposit_balance": {
            "title": "Nạp tiền",
            "subtitle": "Nạp tiền vào tài khoản khách hàng",
            "fields": [
                {"name": "SOTIEN", "label": "Số tiền nạp", "kind": "money", "required": True},
                {"name": "PHUONGTHUC", "label": "Phương thức", "kind": "combo", "options": ["TIỀN MẶT", "CHUYỂN KHOẢN", "QR CODE"]},
            ]
        },
        "add_machine": {
            "title": "Thêm máy mới",
            "subtitle": "Thêm máy trạm vào hệ thống",
            "fields": [
                {"name": "TENMAY", "label": "Tên máy", "kind": "text", "required": True},
                {"name": "LOAIMAY", "label": "Loại máy", "kind": "combo", "options": ["THƯỜNG", "VIP"]},
            ]
        },
        "add_service": {
            "title": "Thêm dịch vụ",
            "subtitle": "Thêm dịch vụ mới vào hệ thống",
            "fields": [
                {"name": "TENDICHVU", "label": "Tên dịch vụ", "kind": "text", "required": True},
                {"name": "LOAIDICHVU", "label": "Loại dịch vụ", "kind": "combo", "options": ["ĐỒ UỐNG", "ĐỒ ĂN", "KHÁC"]},
                {"name": "DONGIA", "label": "Đơn giá", "kind": "money", "required": True},
            ]
        },
        "add_game": {
            "title": "Thêm game",
            "subtitle": "Thêm game mới vào hệ thống",
            "fields": [
                {"name": "TEN_GAME", "label": "Tên game", "kind": "text", "required": True},
                {"name": "THE_LOAI", "label": "Thể loại", "kind": "text"},
                {"name": "GHI_CHU", "label": "Ghi chú", "kind": "textarea"},
            ]
        },
        "add_promotion": {
            "title": "Thêm khuyến mãi",
            "subtitle": "Tạo khuyến mãi mới",
            "fields": [
                {"name": "TEN_KHUYEN_MAI", "label": "Tên khuyến mãi", "kind": "text", "required": True},
                {"name": "NGAY_BAT_DAU", "label": "Ngày bắt đầu", "kind": "date"},
                {"name": "NGAY_KET_THUC", "label": "Ngày kết thúc", "kind": "date"},
                {"name": "NOI_DUNG", "label": "Nội dung", "kind": "textarea"},
            ]
        },
        "add_price": {
            "title": "Thêm bảng giá",
            "subtitle": "Tạo bảng giá mới",
            "fields": [
                {"name": "TEN_BANG_GIA", "label": "Tên bảng giá", "kind": "text", "required": True},
                {"name": "LOAIMAY", "label": "Loại máy", "kind": "combo", "options": ["THƯỜNG", "VIP", "ALL"]},
                {"name": "GIA_MOI_GIO", "label": "Giá mỗi giờ", "kind": "money", "required": True},
            ]
        },
        "create_order": {
            "title": "Tạo đơn hàng",
            "subtitle": "Tạo đơn hàng dịch vụ cho khách",
            "fields": [
                {"name": "MADICHVU", "label": "Dịch vụ", "kind": "combo"},
                {"name": "SOLUONG", "label": "Số lượng", "kind": "number"},
            ]
        },
        "start_session": {
            "title": "Bắt đầu phiên",
            "subtitle": "Bắt đầu phiên chơi cho khách",
            "fields": [
                {"name": "MAMAY", "label": "Máy", "kind": "combo"},
                {"name": "MAKHACHHANG", "label": "Khách hàng", "kind": "combo"},
            ]
        },
        "end_session": {
            "title": "Kết thúc phiên",
            "subtitle": "Kết thúc phiên chơi và thanh toán",
            "fields": [
                {"name": "PHUONG_THUC_TT", "label": "Phương thức thanh toán", "kind": "combo", "options": ["TIỀN MẶT", "CHUYỂN KHOẢN", "QR CODE"]},
            ]
        },
    }
    
    # Tìm spec gần đúng
    for key, spec in specs.items():
        if key in name.lower():
            return spec
    
    # Default
    return {
        "title": "Thao tác",
        "subtitle": "Xác nhận thao tác",
        "fields": []
    }


# Export cho sử dụng ở main_window
def get_component_spec_path(button_name: str) -> str:
    """Map button name với spec path"""
    mapping = {
        # Customer
        "btnCustomerAdd": "customers/add_customer.json",
        "btnSaveCustomer": "customers/add_customer.json",
        "btnCustomerEdit": "customers/edit_customer.json",
        "btnCustomerDelete": "customers/delete_customer_confirm.json",
        "btnCustomerDeposit": "customers/deposit_balance.json",
        "btnCustomerAccount": "customers/add_customer.json",
        # Workstation
        "btnAddWorkstation": "workstations/add_machine.json",
        "btnEditWorkstation": "workstations/edit_machine.json",
        "btnDeleteWorkstation": "workstations/delete_machine_confirm.json",
        "btnControlDetail": "workstations/machine_detail.json",
        # Service
        "btnAddService": "services/add_service.json",
        "btnSaveService": "services/add_service.json",
        "btnEditService": "services/edit_service.json",
        "btnDeleteService": "services/delete_service_confirm.json",
        "btnUpdateStock": "services/update_stock.json",
        "btnOrderForCustomer": "services/create_order.json",
        # Game
        "btnAddGame": "games/add_game.json",
        "btnSaveGame": "games/add_game.json",
        "btnEditGame": "games/edit_game.json",
        "btnDeleteGame": "games/delete_game_confirm.json",
        "btnUpdateInstallStatus": "games/update_install_status.json",
        # Promotion
        "btnAddPromotion": "promotions/add_promotion.json",
        "btnSavePromotion": "promotions/add_promotion.json",
        "btnEditPromotion": "promotions/edit_promotion.json",
        "btnDeletePromotion": "promotions/delete_promotion_confirm.json",
        "btnTogglePromotion": "promotions/toggle_promotion_status.json",
        # Price
        "btnAddPrice": "prices/add_price.json",
        "btnSavePrice": "prices/add_price.json",
        "btnDeletePrice": "prices/delete_price_confirm.json",
        # Playtime
        "btnStartSession": "playtime/start_session.json",
        "btnEndSession": "playtime/end_session.json",
        "btnMoveSession": "playtime/transfer_machine.json",
        # Payment
        "btnCreateInvoice": "payments/create_session_invoice.json",
        "btnPayInvoice": "payments/confirm_payment.json",
        "btnPreviewInvoice": "payments/invoice_preview.json",
        # Admin
        "btnBackupDatabase": "admin/backup_restore.json",
        "btnRestoreDatabase": "admin/backup_restore.json",
    }
    return mapping.get(button_name, "")
