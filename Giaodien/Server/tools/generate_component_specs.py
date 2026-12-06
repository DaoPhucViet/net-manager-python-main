import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "ui_components"


SPECS = {
    "workstations/add_machine.json": ["workstation_form", "Thêm máy trạm", "Tạo mới bản ghi MAYTRAM với LOAIMAY và TRANGTHAI đúng enum.", "Thêm máy"],
    "workstations/edit_machine.json": ["workstation_form", "Sửa máy trạm", "Cập nhật TENMAY, LOAIMAY, TRANGTHAI, IP và ghi chú.", "Lưu thay đổi"],
    "workstations/machine_detail.json": ["workstation_detail", "Chi tiết máy trạm", "Xem thông tin máy, game đã cài và phiên chơi hiện tại.", "Đóng", "detail"],
    "workstations/delete_machine_confirm.json": ["confirm_delete", "Xác nhận xóa máy", "Xóa máy trạm chỉ nên thực hiện khi không còn phiên chơi liên quan.", "Xóa máy"],
    "workstations/change_machine_status.json": ["workstation_status", "Đổi trạng thái máy", "Chuyển trạng thái TRỐNG, ĐANG SỬ DỤNG, BẢO TRÌ hoặc KHÓA.", "Cập nhật trạng thái"],
    "workstations/remote_control.json": ["remote_control", "Điều khiển máy", "Gửi lệnh điều khiển máy nếu backend client-agent hỗ trợ.", "Gửi lệnh"],
    "workstations/installed_games.json": ["workstation_detail", "Game đã cài trên máy", "Theo dõi GAME/MAY_GAME theo từng máy.", "Đóng", "detail"],
    "workstations/current_session.json": ["workstation_detail", "Phiên chơi hiện tại của máy", "Xem khách đang chơi, thời lượng và tạm tính.", "Đóng", "detail"],

    "customers/add_customer.json": ["customer_form", "Thêm khách hàng", "Tạo KHACHHANG và tài khoản thành viên.", "Thêm khách hàng"],
    "customers/edit_customer.json": ["customer_form", "Sửa khách hàng", "Cập nhật thông tin KHACHHANG.", "Lưu thay đổi"],
    "customers/customer_detail.json": ["customer_detail", "Chi tiết khách hàng", "Xem hồ sơ, số dư, lịch sử phiên chơi, thanh toán và gọi dịch vụ.", "Đóng", "detail"],
    "customers/delete_customer_confirm.json": ["confirm_delete", "Xác nhận xóa khách hàng", "Xóa khách hàng cần kiểm tra phiên chơi/hóa đơn liên quan.", "Xóa khách hàng"],
    "customers/deposit_balance.json": ["deposit", "Nạp tiền tài khoản", "Nạp số dư khách hàng và ghi nhận phương thức thanh toán.", "Xác nhận nạp tiền"],
    "customers/toggle_lock.json": ["toggle_lock", "Khóa hoặc mở khóa khách hàng", "Cập nhật TRANGTHAI tài khoản khách hàng.", "Cập nhật trạng thái"],
    "customers/play_history.json": ["history_table", "Lịch sử phiên chơi", "Xem PHIENCHOI theo khách hàng.", "Đóng", "detail"],
    "customers/payment_history.json": ["history_table", "Lịch sử thanh toán", "Xem HOADON theo khách hàng.", "Đóng", "detail"],
    "customers/service_history.json": ["history_table", "Lịch sử gọi dịch vụ", "Xem DONDICHVU theo khách hàng.", "Đóng", "detail"],

    "playtime/start_session.json": ["session_start", "Bắt đầu phiên chơi", "Chọn khách thành viên/vãng lai và máy đang TRỐNG.", "Bắt đầu"],
    "playtime/end_session.json": ["session_end", "Kết thúc phiên chơi", "Tính thời gian chơi, tiền giờ, dịch vụ, giảm giá và tổng tiền.", "Kết thúc phiên"],
    "playtime/transfer_machine.json": ["session_transfer", "Chuyển máy", "Chọn máy trống mới cho phiên đang chơi.", "Chuyển máy"],
    "playtime/cancel_session_confirm.json": ["confirm_delete", "Hủy phiên chơi", "Hủy phiên chơi là thao tác quan trọng và cần xác nhận.", "Hủy phiên"],
    "playtime/session_detail.json": ["session_detail", "Chi tiết phiên chơi", "Theo dõi thời lượng realtime, tạm tính và dịch vụ trong phiên.", "Đóng", "detail"],
    "playtime/temporary_billing.json": ["session_end", "Tính tiền tạm thời", "Hiển thị tiền giờ, tiền dịch vụ, giảm giá và tổng tiền tạm tính.", "Cập nhật tạm tính"],

    "payments/invoice_detail.json": ["invoice_detail", "Chi tiết hóa đơn", "Xem HOADON và CHITIETHOADON.", "Đóng", "detail"],
    "payments/create_session_invoice.json": ["invoice_form", "Tạo hóa đơn phiên chơi", "Tạo HOADON từ PHIENCHOI và cộng dịch vụ/khuyến mãi.", "Tạo hóa đơn"],
    "payments/service_payment.json": ["invoice_form", "Thanh toán dịch vụ", "Thanh toán DONDICHVU độc lập hoặc gắn với phiên chơi.", "Thanh toán dịch vụ"],
    "payments/deposit_balance.json": ["deposit", "Nạp tiền từ màn hình thanh toán", "Nạp số dư tài khoản khách hàng.", "Nạp tiền"],
    "payments/choose_payment_method.json": ["payment_confirm", "Chọn phương thức thanh toán", "Chọn đúng enum PHUONGTHUCTHANHTOAN.", "Xác nhận"],
    "payments/apply_promotion.json": ["promotion_check", "Áp dụng khuyến mãi", "Kiểm tra thời hạn và loại giảm giá trước khi áp dụng.", "Áp dụng"],
    "payments/confirm_payment.json": ["payment_confirm", "Xác nhận thanh toán", "Xác nhận thanh toán hóa đơn và cập nhật trạng thái.", "Thanh toán"],
    "payments/invoice_preview.json": ["invoice_preview", "Preview hóa đơn", "Xem hóa đơn trước khi in.", "In hóa đơn"],
    "payments/cancel_invoice_confirm.json": ["confirm_delete", "Hủy hóa đơn", "Chỉ hủy hóa đơn khi trạng thái cho phép.", "Hủy hóa đơn"],
    "payments/payment_filters.json": ["payment_filter", "Lọc hóa đơn", "Lọc theo ngày, khách hàng, trạng thái và phương thức thanh toán.", "Áp dụng lọc"],

    "services/add_service.json": ["service_form", "Thêm dịch vụ", "Tạo DICHVU mới.", "Thêm dịch vụ"],
    "services/edit_service.json": ["service_form", "Sửa dịch vụ", "Cập nhật DICHVU.", "Lưu thay đổi"],
    "services/service_detail.json": ["service_form", "Chi tiết dịch vụ", "Xem thông tin DICHVU.", "Đóng", "detail"],
    "services/delete_service_confirm.json": ["confirm_delete", "Xác nhận xóa dịch vụ", "Xóa dịch vụ cần kiểm tra đơn/hóa đơn liên quan.", "Xóa dịch vụ"],
    "services/update_stock.json": ["stock_update", "Cập nhật tồn kho", "Cập nhật SOLUONGTON.", "Lưu tồn kho"],
    "services/toggle_sale_status.json": ["order_status", "Bật/tắt trạng thái bán", "Cập nhật trạng thái bán dịch vụ.", "Cập nhật"],
    "services/order_list.json": ["order_detail", "Danh sách đơn dịch vụ", "Theo dõi DONDICHVU.", "Đóng", "detail"],
    "services/create_order.json": ["order_form", "Gọi món cho khách/máy", "Tạo DONDICHVU và CHITIETDONDICHVU.", "Tạo đơn"],
    "services/order_detail.json": ["order_detail", "Chi tiết đơn dịch vụ", "Xem DONDICHVU và CHITIETDONDICHVU.", "Đóng", "detail"],
    "services/update_order_status.json": ["order_status", "Cập nhật trạng thái đơn", "Chuyển ĐÃ GỌI, ĐÃ GIAO, ĐÃ THANH TOÁN hoặc ĐÃ HỦY.", "Cập nhật"],
    "services/pay_order.json": ["payment_confirm", "Thanh toán đơn dịch vụ", "Xác nhận thanh toán DONDICHVU.", "Thanh toán"],

    "games/add_game.json": ["game_form", "Thêm game", "Tạo GAME mới.", "Thêm game"],
    "games/edit_game.json": ["game_form", "Sửa game", "Cập nhật GAME.", "Lưu thay đổi"],
    "games/game_detail.json": ["game_detail", "Chi tiết game", "Xem GAME và danh sách MAY_GAME.", "Đóng", "detail"],
    "games/delete_game_confirm.json": ["confirm_delete", "Xác nhận xóa game", "Xóa game cần kiểm tra MAY_GAME liên quan.", "Xóa game"],
    "games/machine_games.json": ["game_detail", "Game cài trên từng máy", "Theo dõi trạng thái cài đặt theo máy.", "Đóng", "detail"],
    "games/install_game.json": ["machine_game", "Cài game vào máy", "Tạo hoặc cập nhật MAY_GAME.", "Cài game"],
    "games/update_install_status.json": ["machine_game", "Cập nhật trạng thái cài đặt", "Chuyển ĐÃ CÀI, LỖI, ĐANG CẬP NHẬT hoặc ĐÃ GỠ.", "Cập nhật"],

    "prices/add_price.json": ["price_form", "Thêm khung giá", "Tạo BANGGIA theo loại máy, loại ngày và khung giờ.", "Thêm giá"],
    "prices/edit_price.json": ["price_form", "Sửa khung giá", "Cập nhật BANGGIA.", "Lưu thay đổi"],
    "prices/price_detail.json": ["price_form", "Chi tiết khung giá", "Xem thông tin BANGGIA.", "Đóng", "detail"],
    "prices/delete_price_confirm.json": ["confirm_delete", "Xác nhận xóa khung giá", "Xóa BANGGIA cần kiểm tra phiên chơi liên quan.", "Xóa giá"],
    "prices/toggle_price_status.json": ["price_form", "Bật/tắt áp dụng giá", "Cập nhật TRANGTHAI BANGGIA.", "Cập nhật"],

    "promotions/add_promotion.json": ["promotion_form", "Thêm khuyến mãi", "Tạo KHUYENMAI với PHẦN TRĂM hoặc SỐ TIỀN.", "Thêm khuyến mãi"],
    "promotions/edit_promotion.json": ["promotion_form", "Sửa khuyến mãi", "Cập nhật KHUYENMAI.", "Lưu thay đổi"],
    "promotions/promotion_detail.json": ["promotion_form", "Chi tiết khuyến mãi", "Xem thông tin và thời hạn khuyến mãi.", "Đóng", "detail"],
    "promotions/delete_promotion_confirm.json": ["confirm_delete", "Xác nhận xóa khuyến mãi", "Xóa KHUYENMAI cần kiểm tra hóa đơn liên quan.", "Xóa khuyến mãi"],
    "promotions/toggle_promotion_status.json": ["promotion_form", "Bật/tắt khuyến mãi", "Cập nhật TRANGTHAI KHUYENMAI.", "Cập nhật"],
    "promotions/check_validity.json": ["promotion_check", "Kiểm tra khuyến mãi còn hạn", "Đối chiếu ngày bắt đầu/kết thúc và trạng thái.", "Kiểm tra"],

    "reports/overview_report.json": ["report", "Báo cáo tổng quan", "Tổng quan doanh thu, phiên chơi, khách và đơn dịch vụ.", "Xem báo cáo"],
    "reports/revenue_report.json": ["report", "Báo cáo doanh thu", "Doanh thu theo ngày/tháng/khoảng thời gian.", "Xem doanh thu"],
    "reports/workstation_report.json": ["report", "Báo cáo máy trạm", "Thống kê thời gian sử dụng và hiệu suất máy.", "Xem báo cáo"],
    "reports/customer_report.json": ["report", "Báo cáo khách hàng", "Thống kê số lượng khách sử dụng.", "Xem báo cáo"],
    "reports/service_report.json": ["report", "Báo cáo dịch vụ", "Thống kê dịch vụ bán nhiều.", "Xem báo cáo"],
    "reports/peak_hours_report.json": ["report", "Báo cáo khung giờ đông khách", "Thống kê khung giờ cao điểm.", "Xem báo cáo"],

    "admin/system_config.json": ["system_config", "Cấu hình hệ thống", "Thiết lập thông tin quán và chính sách vận hành.", "Lưu cấu hình"],
    "admin/system_log_detail.json": ["log_detail", "Chi tiết nhật ký", "Xem đầy đủ bản ghi NHATKYHETHONG.", "Đóng", "detail"],
    "admin/system_log_filters.json": ["log_filter", "Lọc nhật ký hệ thống", "Lọc theo hành động, đối tượng và thời gian.", "Áp dụng lọc"],
    "admin/backup_restore.json": ["backup_restore", "Sao lưu/khôi phục dữ liệu", "Chỉ hoạt động khi backend có logic backup/restore.", "Thực hiện"],
    "admin/permissions_admin_accounts.json": ["permissions", "Phân quyền/tài khoản quản trị", "Cấu hình vai trò và quyền thao tác.", "Lưu phân quyền"],
}


def main():
    for relative, values in SPECS.items():
        template, title, subtitle, primary, *rest = values
        mode = rest[0] if rest else "form"
        target = BASE / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(
                {
                    "template": template,
                    "title": title,
                    "subtitle": subtitle,
                    "primary": primary,
                    "mode": mode,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
