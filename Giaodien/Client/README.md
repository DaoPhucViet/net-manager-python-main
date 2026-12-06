# Client UI

Thư mục này chứa giao diện client máy trạm bằng file `.ui`, tách riêng từng màn hình để mở và sửa bằng Qt Designer.

## Chạy thử giao diện

Chạy từ thư mục gốc project:

```powershell
py Client\run_client.py
```

Hoặc chạy trực tiếp trong thư mục `Client`:

```powershell
py run_client.py
```

File `run_client.py` tự dò PySide6, PyQt6 hoặc PyQt5, load `client_panel.ui`, áp dụng `client_style.qss` và mở các dialog client theo nút trên panel.

## File giao diện

- `client_panel.ui`: panel nhỏ ở máy trạm, hiển thị `MAYTRAM`, `PHIENCHOI`, số dư, phí dịch vụ và các nút chức năng.
- `client_login_dialog.ui`: đăng nhập bằng `KHACHHANG.TENDANGNHAP` và `MATKHAU`.
- `client_service_order_dialog.ui`: gọi dịch vụ từ `DICHVU`, tạo `DONDICHVU` và `CHITIETDONDICHVU`.
- `client_utilities_dialog.ui`: hộp tiện ích, các thao tác hệ thống đang disable để chờ native client/agent.
- `client_chat_dialog.ui`: giao tiếp khách hàng với nhân viên/admin, chờ API hoặc socket.
- `client_customer_info_dialog.ui`: xem thông tin `KHACHHANG`, không cho sửa số dư, loại khách, trạng thái.
- `client_change_password_dialog.ui`: đổi mật khẩu, cần ghi log hành động `ĐỔI MẬT KHẨU` nhưng không log mật khẩu.
- `client_update_customer_dialog.ui`: cập nhật `HOTEN`, `SODIENTHOAI`, `TENDANGNHAP` nếu backend cho phép.
- `client_deposit_dialog.ui`: gửi yêu cầu nạp tiền, tạo `HOADON` loại `NẠP TIỀN` nếu backend hỗ trợ.
- `client_toast_widget.ui`: component toast dùng cho thông báo thành công/thất bại.
- `client_style.qss`: stylesheet dùng chung cho các `.ui` client, bám theo màu và variant button của server/admin.

## Ghi log hệ thống

Khi nối backend, các thao tác sau nên ghi vào `NHATKYHETHONG` nếu API đã hỗ trợ:

- Đăng nhập, đăng xuất, khóa máy.
- Gọi dịch vụ.
- Gửi tin nhắn giao tiếp.
- Đổi mật khẩu.
- Cập nhật thông tin khách hàng.
- Nạp tiền.

Không ghi dữ liệu nhạy cảm như mật khẩu cũ hoặc mật khẩu mới vào log.
