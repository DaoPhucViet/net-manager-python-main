# Hệ thống giao diện quản lý phòng net/cyber game

## 1. Giới thiệu hệ thống

Dự án này là hệ thống giao diện quản lý phòng net/cyber game, tập trung vào các nghiệp vụ vận hành hằng ngày của một quán game: quản lý máy trạm, khách hàng, phiên chơi, thanh toán, dịch vụ, game, bảng giá, khuyến mãi, báo cáo và quản trị hệ thống.

Mục tiêu của giao diện là tạo một màn hình quản trị dễ dùng, rõ ràng, đồng bộ với database và đủ thao tác cho nhân viên/quản trị viên. Giao diện được xây dựng theo phong cách dashboard quản trị: có sidebar điều hướng, header, card thống kê, bảng dữ liệu, form nhập liệu, modal thao tác và các trạng thái trực quan.

Các nhóm chức năng chính:

- Quản lý máy trạm.
- Quản lý khách hàng/tài khoản thành viên.
- Quản lý phiên chơi.
- Thanh toán và hóa đơn.
- Quản lý dịch vụ/gọi món.
- Quản lý game và game cài trên từng máy.
- Cấu hình bảng giá.
- Quản lý khuyến mãi.
- Báo cáo và thống kê.
- Quản trị hệ thống và nhật ký thao tác.

## 2. Tổng quan giao diện

Layout chính của hệ thống nằm trong `game_cafe_manager.ui` và được khởi chạy qua `main.py`. Khi chạy chương trình, `main.py` nạp cửa sổ chính, thay các page trong `QStackedWidget` bằng các file `page_*.ui`, cấu hình lại bảng/form để tránh lỗi chồng layout, rồi kết nối sidebar với từng trang.

Các thành phần giao diện chính:

- **Sidebar**: chứa menu điều hướng tới Dashboard, Máy trạm, Khách hàng, Phiên chơi, Dịch vụ, Game, Thanh toán, Quản trị, Báo cáo, Khuyến mãi, Bảng giá và Nhật ký hệ thống.
- **Header**: hiển thị tiêu đề, trạng thái kết nối, thời gian hiện tại và các nút thao tác chung.
- **Dashboard**: hiển thị các card tổng quan về doanh thu, số máy đang dùng, số khách, phiên chơi và đơn dịch vụ.
- **Trang danh sách**: mỗi module có bảng dữ liệu chính, thanh tìm kiếm, bộ lọc và các nút thao tác.
- **Form thêm/sửa**: nằm ở panel bên phải hoặc trong modal. Form bám theo tên cột database để dễ nối backend.
- **Modal xem chi tiết**: dùng để xem thông tin đầy đủ của một bản ghi hoặc nghiệp vụ.
- **Modal xác nhận xóa/hủy/thanh toán**: dùng cho thao tác nguy hiểm hoặc thao tác ảnh hưởng dữ liệu quan trọng.
- **Badge trạng thái**: hiển thị trạng thái máy, khách hàng, đơn dịch vụ, hóa đơn, khuyến mãi, cài đặt game.
- **Bộ lọc/tìm kiếm**: hỗ trợ lọc theo trạng thái, loại máy, loại dịch vụ, thời gian, phương thức thanh toán.
- **Toast/thông báo**: hiện tại giao diện chạy thử dùng `QMessageBox` và trạng thái trong modal; khi nối backend nên bổ sung toast hoặc notification thống nhất.

Giao diện mới phải giữ đồng bộ với style hiện có: nền sáng, xanh chủ đạo, card trắng, border nhẹ, button bo góc vừa phải, bảng rõ ràng, spacing thoáng và không dùng quá nhiều màu.

## 3. Cấu trúc thư mục giao diện

Cấu trúc hiện tại của project:

```text
.
├── main.py
├── game_cafe_manager.ui
├── page_workstation.ui
├── page_customer.ui
├── page_playtime.ui
├── page_payment.ui
├── page_service.ui
├── page_game.ui
├── page_admin.ui
├── page_report.ui
├── page_promotion.ui
├── page_price.ui
├── page_system_log.ui
├── ui_components/
│   ├── dialog_builder.py
│   ├── templates.py
│   ├── workstations/
│   ├── customers/
│   ├── playtime/
│   ├── payments/
│   ├── services/
│   ├── games/
│   ├── prices/
│   ├── promotions/
│   ├── reports/
│   └── admin/
└── tools/
```

Giải thích:

- `main.py`: file chạy thử giao diện. File này nạp Qt binding, load `game_cafe_manager.ui`, thay các page từ file riêng, cấu hình layout bảng/form, kết nối sidebar và mở các modal thao tác.
- `game_cafe_manager.ui`: khung giao diện chính gồm sidebar, header, footer, dashboard và `QStackedWidget`.
- `page_*.ui`: các trang chính theo từng module. Đây là tương đương thư mục `pages` trong cấu trúc frontend thông thường.
- `ui_components/dialog_builder.py`: bộ dựng modal/form dùng chung từ file JSON.
- `ui_components/templates.py`: định nghĩa template field/table dùng lại cho modal.
- `ui_components/<module>/*.json`: đặc tả giao diện phụ như thêm, sửa, xem chi tiết, xác nhận xóa, nạp tiền, chuyển máy, thanh toán, cập nhật trạng thái.
- `tools/`: chứa script hỗ trợ sinh hoặc kiểm tra component nếu cần.

Quy ước mở rộng nên áp dụng nếu project lớn hơn:

- `pages/`: chứa các trang chính theo từng module, ví dụ `pages/customer`, `pages/game`, `pages/payment`.
- `components/common/`: chứa component dùng chung như bảng dữ liệu, badge, dialog xác nhận, search/filter.
- `services/`: chứa hàm gọi API/backend, ví dụ `customer_service.py`, `invoice_service.py`.
- `routes/`: chứa khai báo điều hướng. Trong project hiện tại, mapping route đang nằm trong `EXTERNAL_PAGES` và `connect_navigation()` của `main.py`.

## 4. Giải thích từng module giao diện

### 4.1. Dashboard

Dashboard là trang tổng quan đầu tiên khi mở hệ thống. Mục đích là giúp nhân viên/quản lý nhìn nhanh tình hình quán trong ngày.

Dữ liệu nên hiển thị:

- Doanh thu hôm nay/tháng này.
- Số máy đang sử dụng.
- Số máy trống, bảo trì, khóa.
- Số khách hàng đang chơi.
- Số phiên chơi đang hoạt động.
- Số đơn dịch vụ trong ngày.
- Cảnh báo nhanh như máy lỗi, tồn kho thấp, khuyến mãi sắp hết hạn.

Giao diện gồm card thống kê, bảng tóm tắt và khu vực biểu đồ nếu có thư viện chart hoặc backend thống kê.

### 4.2. Quản lý máy trạm

Bảng liên quan: `MAYTRAM`.

File giao diện chính: `page_workstation.ui`.

Giao diện phụ/component liên quan nằm trong `ui_components/workstations/`.

Chức năng:

- Xem danh sách máy trạm.
- Thêm máy mới.
- Sửa thông tin máy.
- Xóa máy, có modal xác nhận.
- Lọc theo loại máy: `THƯỜNG`, `VIP`.
- Lọc theo trạng thái: `TRỐNG`, `ĐANG SỬ DỤNG`, `BẢO TRÌ`, `KHÓA`.
- Tìm kiếm theo mã máy, tên máy, IP hoặc khách đang chơi.
- Đổi trạng thái máy.
- Khóa/mở khóa/bảo trì/kết thúc sử dụng nếu backend hỗ trợ.
- Xem game đã cài trên máy.
- Xem phiên chơi hiện tại của máy.

Các modal quan trọng:

- `add_machine.json`: thêm máy.
- `edit_machine.json`: sửa máy.
- `machine_detail.json`: xem chi tiết máy.
- `delete_machine_confirm.json`: xác nhận xóa.
- `change_machine_status.json`: đổi trạng thái máy.
- `installed_games.json`: xem game cài trên máy.
- `current_session.json`: xem phiên chơi hiện tại.

### 4.3. Quản lý khách hàng

Bảng liên quan: `KHACHHANG`.

File giao diện chính: `page_customer.ui`.

Giao diện phụ/component liên quan nằm trong `ui_components/customers/`.

Chức năng:

- Xem danh sách khách hàng.
- Thêm khách hàng.
- Sửa thông tin khách hàng.
- Xóa khách hàng, có xác nhận.
- Tạo tài khoản thành viên.
- Xem số dư tài khoản.
- Nạp tiền vào tài khoản.
- Khóa/mở khóa tài khoản.
- Xem lịch sử phiên chơi.
- Xem lịch sử thanh toán.
- Xem lịch sử gọi dịch vụ.

Các trường form nên bám theo database như `MAKHACHHANG`, `HOTEN`, `TENDANGNHAP`, `MATKHAU`, `SODIENTHOAI`, `EMAIL`, `SODU`, `TRANGTHAI`.

Các modal quan trọng:

- `add_customer.json`: thêm khách hàng.
- `edit_customer.json`: sửa khách hàng.
- `customer_detail.json`: xem chi tiết.
- `delete_customer_confirm.json`: xác nhận xóa.
- `deposit_balance.json`: nạp tiền.
- `toggle_lock.json`: khóa/mở khóa.
- `play_history.json`: lịch sử phiên chơi.
- `payment_history.json`: lịch sử thanh toán.
- `service_history.json`: lịch sử dịch vụ.

### 4.4. Quản lý phiên chơi

Bảng liên quan: `PHIENCHOI`, `MAYTRAM`, `KHACHHANG`.

File giao diện chính: `page_playtime.ui`.

Giao diện phụ/component liên quan nằm trong `ui_components/playtime/`.

Chức năng:

- Bắt đầu phiên chơi.
- Chọn khách hàng thành viên hoặc khách vãng lai.
- Chọn máy đang `TRỐNG`.
- Kết thúc phiên chơi.
- Chuyển máy.
- Hủy phiên chơi.
- Tính thời gian chơi.
- Tính tiền giờ tạm thời theo `BANGGIA`.
- Cộng tiền dịch vụ đã gọi.
- Hiển thị máy đang sử dụng, khách đang chơi, giờ bắt đầu, thời lượng và tiền tạm tính.

Các modal quan trọng:

- `start_session.json`: bắt đầu phiên chơi.
- `end_session.json`: kết thúc phiên chơi.
- `transfer_machine.json`: chuyển máy.
- `cancel_session_confirm.json`: hủy phiên.
- `session_detail.json`: xem chi tiết phiên.
- `temporary_billing.json`: xem tạm tính.

### 4.5. Thanh toán và hóa đơn

Bảng liên quan: `HOADON`, `CHITIETHOADON`, `PHIENCHOI`, `KHACHHANG`.

File giao diện chính: `page_payment.ui`.

Giao diện phụ/component liên quan nằm trong `ui_components/payments/`.

Chức năng:

- Tạo hóa đơn cho phiên chơi.
- Thanh toán tiền giờ.
- Cộng tiền dịch vụ.
- Nạp tiền vào tài khoản khách hàng.
- Chọn phương thức thanh toán: `TIỀN MẶT`, `CHUYỂN KHOẢN`, `VÍ ĐIỆN TỬ`, `SỐ DƯ TÀI KHOẢN`.
- Áp dụng khuyến mãi/giảm giá.
- Xác nhận thanh toán.
- Hủy hóa đơn nếu trạng thái cho phép.
- Xem chi tiết hóa đơn.
- Xem trước/in hóa đơn.
- Lọc lịch sử thanh toán theo ngày, khách hàng, trạng thái, phương thức.

Các modal quan trọng:

- `create_session_invoice.json`: tạo hóa đơn phiên chơi.
- `service_payment.json`: thanh toán dịch vụ.
- `choose_payment_method.json`: chọn phương thức.
- `apply_promotion.json`: áp dụng khuyến mãi.
- `confirm_payment.json`: xác nhận thanh toán.
- `invoice_detail.json`: chi tiết hóa đơn.
- `invoice_preview.json`: preview hóa đơn.
- `cancel_invoice_confirm.json`: xác nhận hủy.
- `payment_filters.json`: bộ lọc hóa đơn.

### 4.6. Quản lý dịch vụ

Bảng liên quan: `DICHVU`, `DONDICHVU`, `CHITIETDONDICHVU`.

File giao diện chính: `page_service.ui`.

Giao diện phụ/component liên quan nằm trong `ui_components/services/`.

Chức năng:

- Quản lý đồ ăn, nước uống, thẻ game, dịch vụ khác.
- Thêm dịch vụ.
- Sửa dịch vụ.
- Xóa dịch vụ, có xác nhận.
- Cập nhật số lượng tồn.
- Bật/tắt trạng thái bán.
- Tạo đơn dịch vụ cho khách hoặc máy đang chơi.
- Xem danh sách đơn dịch vụ.
- Xem chi tiết đơn dịch vụ.
- Cập nhật trạng thái đơn: `ĐÃ GỌI`, `ĐÃ GIAO`, `ĐÃ THANH TOÁN`, `ĐÃ HỦY`.
- Thanh toán đơn dịch vụ.

Các modal quan trọng:

- `add_service.json`: thêm dịch vụ.
- `edit_service.json`: sửa dịch vụ.
- `service_detail.json`: xem chi tiết.
- `delete_service_confirm.json`: xác nhận xóa.
- `update_stock.json`: cập nhật tồn kho.
- `toggle_sale_status.json`: bật/tắt bán.
- `create_order.json`: gọi món/tạo đơn.
- `order_list.json`: danh sách đơn.
- `order_detail.json`: chi tiết đơn.
- `update_order_status.json`: cập nhật trạng thái.
- `pay_order.json`: thanh toán đơn.

### 4.7. Quản lý game

Bảng liên quan: `GAME`, `MAY_GAME`, `MAYTRAM`.

File giao diện chính: `page_game.ui`.

Giao diện phụ/component liên quan nằm trong `ui_components/games/`.

Chức năng:

- Quản lý danh sách game trong quán.
- Thêm game.
- Sửa game.
- Xóa game, có xác nhận.
- Phân loại game theo thể loại.
- Quản lý game đã cài trên từng máy.
- Cài game vào máy.
- Cập nhật trạng thái cài đặt: `ĐÃ CÀI`, `LỖI`, `ĐANG CẬP NHẬT`, `ĐÃ GỠ`.
- Lọc theo thể loại, trạng thái cài đặt và máy trạm.

Các modal quan trọng:

- `add_game.json`: thêm game.
- `edit_game.json`: sửa game.
- `game_detail.json`: xem chi tiết.
- `delete_game_confirm.json`: xác nhận xóa.
- `machine_games.json`: game cài theo máy.
- `install_game.json`: cài game vào máy.
- `update_install_status.json`: cập nhật trạng thái cài đặt.

### 4.8. Bảng giá

Bảng liên quan: `BANGGIA`.

File giao diện chính: `page_price.ui`; trong trang quản trị cũng có phần cấu hình nhanh bảng giá.

Giao diện phụ/component liên quan nằm trong `ui_components/prices/`.

Chức năng:

- Xem danh sách khung giá.
- Thêm khung giá.
- Sửa khung giá.
- Xóa khung giá, có xác nhận.
- Xem chi tiết khung giá.
- Lọc theo loại máy, loại ngày, trạng thái.
- Bật/tắt áp dụng giá.
- Hiển thị giá theo định dạng VNĐ/giờ.

Các modal quan trọng:

- `add_price.json`: thêm bảng giá.
- `edit_price.json`: sửa bảng giá.
- `price_detail.json`: chi tiết bảng giá.
- `delete_price_confirm.json`: xác nhận xóa.
- `toggle_price_status.json`: bật/tắt áp dụng.

### 4.9. Khuyến mãi

Bảng liên quan: `KHUYENMAI`.

File giao diện chính: `page_promotion.ui`.

Giao diện phụ/component liên quan nằm trong `ui_components/promotions/`.

Chức năng:

- Xem danh sách khuyến mãi.
- Thêm khuyến mãi.
- Sửa khuyến mãi.
- Xóa khuyến mãi, có xác nhận.
- Bật/tắt khuyến mãi.
- Kiểm tra hạn khuyến mãi.
- Lọc theo loại khuyến mãi, trạng thái và thời gian áp dụng.
- Hiển thị loại khuyến mãi: `PHẦN TRĂM` hoặc `SỐ TIỀN`.
- Hiển thị trạng thái: `ÁP DỤNG`, `HẾT HẠN`, `NGỪNG ÁP DỤNG`.

Các modal quan trọng:

- `add_promotion.json`: thêm khuyến mãi.
- `edit_promotion.json`: sửa khuyến mãi.
- `promotion_detail.json`: xem chi tiết.
- `delete_promotion_confirm.json`: xác nhận xóa.
- `toggle_promotion_status.json`: bật/tắt khuyến mãi.
- `check_validity.json`: kiểm tra hiệu lực.

### 4.10. Báo cáo và thống kê

File giao diện chính: `page_report.ui`.

Giao diện phụ/component liên quan nằm trong `ui_components/reports/`.

Chức năng:

- Thống kê doanh thu theo ngày/tháng/khoảng thời gian.
- Thống kê thời gian dùng máy.
- Thống kê dịch vụ bán nhiều.
- Thống kê số lượng khách hàng sử dụng.
- Thống kê khung giờ đông khách.
- Hiển thị bằng card tổng quan, bảng chi tiết và biểu đồ nếu có thư viện chart.
- Lọc báo cáo theo ngày, tháng hoặc khoảng thời gian.

Các modal/báo cáo phụ:

- `overview_report.json`: báo cáo tổng quan.
- `revenue_report.json`: doanh thu.
- `workstation_report.json`: máy trạm.
- `customer_report.json`: khách hàng.
- `service_report.json`: dịch vụ.
- `peak_hours_report.json`: khung giờ đông khách.

### 4.11. Quản trị hệ thống

Bảng liên quan: `NHATKYHETHONG`.

File giao diện chính: `page_admin.ui` và `page_system_log.ui`.

Giao diện phụ/component liên quan nằm trong `ui_components/admin/`.

Chức năng:

- Xem nhật ký thao tác hệ thống.
- Lọc nhật ký theo hành động, đối tượng, thời gian.
- Xem chi tiết nhật ký.
- Ghi nhận thao tác thêm/sửa/xóa dữ liệu quan trọng.
- Cấu hình hệ thống nếu backend có hỗ trợ.
- Sao lưu/khôi phục dữ liệu nếu backend có hỗ trợ.
- Quản lý phân quyền/tài khoản quản trị nếu project có bảng/API tương ứng.

Các modal quan trọng:

- `system_log_detail.json`: chi tiết nhật ký.
- `system_log_filters.json`: bộ lọc nhật ký.
- `system_config.json`: cấu hình hệ thống.
- `backup_restore.json`: sao lưu/khôi phục.
- `permissions_admin_accounts.json`: phân quyền/tài khoản quản trị.

## 5. Quy chuẩn thiết kế giao diện

Khi thêm hoặc sửa giao diện, cần giữ style hiện tại:

- Màu nền chính: sáng, nhẹ, ưu tiên trắng/xanh.
- Font: Segoe UI/Arial theo style hiện có.
- Card: nền trắng, viền nhẹ, bo góc vừa phải.
- Button: cùng hệ màu, rõ trạng thái chính/phụ/nguy hiểm.
- Table: header rõ, padding đủ, không để cột hoặc ô bị dính.
- Modal: có tiêu đề, mô tả, vùng nội dung và footer thao tác.
- Form: input/select/textarea đủ cao, có padding, spacing rõ ràng.
- Icon: nếu bổ sung icon thì dùng đồng bộ, tránh trộn nhiều style.
- Badge trạng thái: màu dễ phân biệt nhưng không quá sặc sỡ.

Quy chuẩn dữ liệu:

- Không tự tạo trạng thái ngoài database hoặc ngoài `CHECK constraint`.
- Tiền tệ hiển thị dạng VNĐ.
- Ngày giờ hiển thị dễ đọc, ví dụ `dd/MM/yyyy HH:mm`.
- Khóa ngoại nên hiển thị tên dễ hiểu thay vì chỉ ID:
  - `MAMAY` hiển thị `TENMAY`.
  - `MAKHACHHANG` hiển thị `HOTEN` hoặc `TENDANGNHAP`.
  - `MADICHVU` hiển thị `TENDICHVU`.
  - `MAGAME` hiển thị `TENGAME`.

## 6. Quy chuẩn component

Các component dùng chung nên có hoặc nên được chuẩn hóa:

- **DataTable**: bảng dữ liệu có header, row selection, loading state, empty state, scrollbar và action column.
- **SearchBar**: ô tìm kiếm theo mã, tên, số điện thoại hoặc nội dung chính của module.
- **FilterBar**: bộ lọc theo trạng thái, loại, thời gian, phương thức thanh toán.
- **StatusBadge**: hiển thị trạng thái như `TRỐNG`, `ĐANG SỬ DỤNG`, `KHÓA`, `ĐÃ THANH TOÁN`, `ĐÃ HỦY`.
- **ConfirmDialog**: modal xác nhận thao tác nguy hiểm như xóa, hủy phiên, hủy hóa đơn, khôi phục dữ liệu.
- **PageHeader**: tiêu đề trang, mô tả ngắn và nút thao tác chính.
- **FormModal**: modal chứa form thêm/sửa/chi tiết.
- **EmptyState**: hiển thị khi bảng chưa có dữ liệu.
- **LoadingState**: hiển thị khi đang gọi API hoặc đang tải dữ liệu.

Trong project hiện tại, phần component phụ được đặc tả bằng JSON trong `ui_components/<module>/` và được dựng bởi `ui_components/dialog_builder.py`.

## 7. Quy chuẩn thao tác CRUD

Mỗi thao tác CRUD nên xử lý theo quy trình thống nhất:

### Thêm mới

- Mở modal/form thêm mới.
- Validate các trường bắt buộc.
- Gửi API tạo bản ghi.
- Hiển thị thông báo thành công/lỗi.
- Refresh lại danh sách hoặc cập nhật state cục bộ.

### Chỉnh sửa

- Chọn bản ghi từ bảng.
- Mở modal/form sửa với dữ liệu hiện tại.
- Validate dữ liệu.
- Gửi API cập nhật.
- Refresh danh sách sau khi lưu.

### Xem chi tiết

- Mở modal hoặc panel chi tiết.
- Hiển thị đầy đủ thông tin bản ghi.
- Với khóa ngoại, ưu tiên hiển thị tên dễ đọc.

### Xóa

- Không xóa trực tiếp.
- Luôn mở `ConfirmDialog`.
- Hiển thị rõ bản ghi sẽ bị xóa.
- Gửi API xóa sau khi xác nhận.
- Refresh danh sách.

### Xử lý lỗi API

- Không để giao diện crash.
- Hiển thị lỗi thân thiện.
- Giữ lại dữ liệu form nếu lưu thất bại.
- Log lỗi nếu backend có hệ thống nhật ký.

## 8. Quy chuẩn route

Trong project hiện tại, route được quản lý trong `main.py`:

- `EXTERNAL_PAGES`: mapping giữa object name trong `QStackedWidget` và file `page_*.ui`.
- `connect_navigation()`: kết nối nút sidebar tới page tương ứng.
- `COMPONENT_ACTIONS`: mapping giữa tên button và file JSON component/modal.

Quy ước route giao diện:

| Route logic | File/Page |
|---|---|
| Dashboard | `game_cafe_manager.ui` |
| Máy trạm | `page_workstation.ui` |
| Khách hàng | `page_customer.ui` |
| Phiên chơi | `page_playtime.ui` |
| Thanh toán | `page_payment.ui` |
| Dịch vụ | `page_service.ui` |
| Game | `page_game.ui` |
| Quản trị | `page_admin.ui` |
| Báo cáo | `page_report.ui` |
| Khuyến mãi | `page_promotion.ui` |
| Bảng giá | `page_price.ui` |
| Nhật ký hệ thống | `page_system_log.ui` |

Khi thêm page mới:

1. Tạo file `.ui` riêng.
2. Thêm mapping vào `EXTERNAL_PAGES`.
3. Thêm nút sidebar nếu cần.
4. Kết nối button trong `connect_navigation()`.
5. Nếu có modal phụ, thêm JSON vào `ui_components/<module>/` và khai báo trong `COMPONENT_ACTIONS`.

## 9. Liên kết giao diện với database

| Module giao diện | Bảng database liên quan | Ghi chú hiển thị |
|---|---|---|
| Quản lý máy trạm | `MAYTRAM` | Hiển thị `TENMAY`, `LOAIMAY`, `TRANGTHAI`, IP, phiên hiện tại |
| Quản lý khách hàng | `KHACHHANG` | Hiển thị `HOTEN`, `TENDANGNHAP`, `SODU`, trạng thái tài khoản |
| Phiên chơi | `PHIENCHOI`, `MAYTRAM`, `KHACHHANG` | Hiển thị khách đang chơi, máy, giờ bắt đầu, thời lượng, tạm tính |
| Hóa đơn | `HOADON`, `CHITIETHOADON` | Hiển thị tiền giờ, tiền dịch vụ, giảm giá, tổng tiền, phương thức |
| Dịch vụ | `DICHVU`, `DONDICHVU`, `CHITIETDONDICHVU` | Hiển thị tên dịch vụ, tồn kho, đơn dịch vụ, trạng thái đơn |
| Game | `GAME`, `MAY_GAME` | Hiển thị tên game, thể loại, máy đã cài, trạng thái cài đặt |
| Bảng giá | `BANGGIA` | Hiển thị loại máy, khung giờ, giá/giờ, trạng thái áp dụng |
| Khuyến mãi | `KHUYENMAI` | Hiển thị loại khuyến mãi, giá trị, thời gian, trạng thái |
| Nhật ký hệ thống | `NHATKYHETHONG` | Hiển thị hành động, đối tượng, người thao tác, thời gian |
| Báo cáo | Tổng hợp từ nhiều bảng | Doanh thu, giờ chơi, khách hàng, dịch vụ, khung giờ đông |

## 10. Ghi chú cho lập trình viên

- Không gom nhiều giao diện vào một file lớn. Mỗi module nên có page riêng và component/modal riêng.
- Không tự tạo trạng thái ngoài database.
- Không đổi tên bảng/cột nếu backend đang dùng các tên hiện tại.
- Không phá giao diện cũ nếu chỉ cần bổ sung chức năng.
- Ưu tiên tái sử dụng component trong `ui_components`.
- Nếu thiếu API, vẫn có thể tạo UI trước nhưng cần ghi chú rõ API/backend cần bổ sung.
- Nếu file `.ui` quá dài, tách phần thao tác phụ thành modal JSON hoặc component nhỏ.
- Khi thêm button mới, cần khai báo action trong `COMPONENT_ACTIONS` nếu button mở modal.
- Khi thêm page mới, cần khai báo trong `EXTERNAL_PAGES`.
- Khi sửa form, kiểm tra lại spacing, min-height và khả năng scroll để tránh input/button bị chồng.
- Khi sửa bảng, kiểm tra header, độ rộng cột, empty state và loading state.

## 11. Kết luận

README này mô tả toàn bộ hệ thống giao diện của dự án quản lý phòng net/cyber game, bao gồm cấu trúc file, chức năng từng module, component dùng chung, quy chuẩn CRUD, route và mapping với database.

Mục tiêu của tài liệu là giúp người khác đọc vào có thể hiểu giao diện đang tổ chức như thế nào, từng trang dùng để làm gì, liên quan tới bảng database nào và cần bảo trì/mở rộng theo quy chuẩn nào để không phá vỡ style hiện có.

Tài liệu quy ước chi tiết giữa FE và BE nằm tại [`README_UI_CONVENTIONS.md`](README_UI_CONVENTIONS.md). Khi thay đổi text hiển thị, button, trạng thái, form field, route hoặc API expectation, cần cập nhật file đó để FE và BE không bị lệch nghiệp vụ.
