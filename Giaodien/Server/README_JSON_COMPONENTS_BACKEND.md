# Kết nối Backend/Database cho các file JSON trang phụ

Tài liệu này giải thích chi tiết vì sao các trang phụ trong thư mục `ui_components/` được tạo bằng JSON, các file đó liên quan như thế nào tới `main.py`, `dialog_builder.py`, `templates.py`, và cách mở rộng để kết nối Backend/API hoặc Database thật.

## 1. JSON trang phụ là gì?

Trong project này có hai nhóm giao diện:

| Nhóm giao diện | File đang dùng | Vai trò |
|---|---|---|
| Trang chính | `page_customer.ui`, `page_service.ui`, `page_game.ui`, ... | Màn hình lớn trong `QStackedWidget`, chứa bảng, bộ lọc, nút thao tác, layout chính của từng module |
| Trang phụ/modal | `ui_components/customers/add_customer.json`, `ui_components/admin/system_log_filters.json`, ... | Mô tả form phụ như thêm, sửa, xem chi tiết, xác nhận xóa, lọc dữ liệu, thanh toán |

Ví dụ file `ui_components/customers/add_customer.json`:

```json
{
  "template": "customer_form",
  "title": "Thêm khách hàng",
  "subtitle": "Tạo KHACHHANG và tài khoản thành viên.",
  "primary": "Thêm khách hàng",
  "mode": "form"
}
```

File JSON này không tự tạo giao diện. Nó chỉ mô tả:

- Dùng mẫu form nào: `template`.
- Tiêu đề modal là gì: `title`.
- Mô tả ngắn là gì: `subtitle`.
- Nút chính ghi chữ gì: `primary`.
- Modal thuộc loại nào: `mode`.

Phần thật sự dựng giao diện nằm trong `ui_components/dialog_builder.py`.

## 2. Vì sao không tạo mỗi trang phụ bằng một file `.ui`?

Có thể tạo từng modal bằng Qt Designer và lưu thành `.ui`, nhưng trong project này phần lớn modal có cấu trúc rất giống nhau:

- Một tiêu đề.
- Một mô tả ngắn.
- Một vùng thông báo/validate.
- Một danh sách input.
- Có thể có bảng phụ.
- Một nút hủy/đóng.
- Một nút thao tác chính.

Nếu mỗi modal đều làm thành `.ui`, project sẽ có rất nhiều file giao diện nhỏ bị lặp layout. Khi muốn sửa chiều cao input, style nút, spacing, validate cơ bản, sẽ phải sửa nhiều nơi.

Dùng JSON giúp tách rõ:

```text
JSON: modal cần có những trường nào
dialog_builder.py: modal được vẽ như thế nào
templates.py: các mẫu field/table dùng lại
```

Ưu điểm:

- Thêm modal mới nhanh hơn.
- Ít lặp layout.
- Dễ giữ style đồng bộ.
- Form bám sát tên cột database.
- Sau này có thể nối Backend bằng một cơ chế chung thay vì viết riêng từng modal.

## 3. Luồng hoạt động hiện tại

Khi người dùng bấm nút trên một trang chính, chương trình chạy theo luồng:

```text
Người dùng bấm nút trên page_*.ui
-> main.py tìm nút theo objectName
-> COMPONENT_ACTIONS trong main.py biết nút đó mở JSON nào
-> show_component_dialog() trong dialog_builder.py
-> load_component_spec() đọc file JSON
-> Nếu JSON có template, lấy field/table từ templates.py
-> dialog_builder.py dựng QDialog
-> Người dùng nhập dữ liệu
-> Bấm nút chính
-> dialog_builder.py validate dữ liệu
-> Hiện tại chỉ báo "dữ liệu hợp lệ", chưa gọi Backend thật
```

Ví dụ trong `main.py`:

```python
COMPONENT_ACTIONS = {
    "btnCustomerAdd": "customers/add_customer.json",
    "btnCustomerEdit": "customers/edit_customer.json",
    "btnCustomerDelete": "customers/delete_customer_confirm.json",
}
```

Nghĩa là:

- Nếu người dùng bấm nút có `objectName = btnCustomerAdd`.
- App sẽ mở file `ui_components/customers/add_customer.json`.
- JSON này dùng `template = customer_form`.
- `templates.py` cung cấp danh sách field của khách hàng.
- `dialog_builder.py` dựng modal thêm khách hàng.

## 4. Vai trò của `templates.py`

File `ui_components/templates.py` chứa các mẫu form dùng lại.

Ví dụ `customer_form` thường gồm các trường:

```python
"customer_form": {
    "fields": [
        field("MAKHACHHANG", "MAKHACHHANG", required=True),
        field("HOTEN", "HOTEN", required=True),
        field("TENDANGNHAP", "TENDANGNHAP", required=True),
        field("MATKHAU", "MATKHAU", "password", required=True),
        field("SODIENTHOAI", "SODIENTHOAI", required=True),
        field("EMAIL", "EMAIL"),
        field("SODU", "SODU", "money", placeholder="0 VNĐ"),
        field("TRANGTHAI", "TRANGTHAI", "combo", required=True, options=CUSTOMER_STATUS),
    ]
}
```

Khi JSON ghi:

```json
{
  "template": "customer_form"
}
```

thì `dialog_builder.py` sẽ lấy toàn bộ danh sách field từ `templates.py`.

Nhờ vậy, nhiều modal có thể dùng chung cấu trúc:

- `add_customer.json`: thêm khách hàng.
- `edit_customer.json`: sửa khách hàng.
- Có thể dùng chung `customer_form`, chỉ khác `title`, `subtitle`, `primary`, `action`.

## 5. Vai trò của `dialog_builder.py`

File `ui_components/dialog_builder.py` là bộ dựng modal dùng chung.

Các việc chính:

1. Đọc JSON.
2. Ghép JSON với template.
3. Tạo `QDialog`.
4. Tạo `QLineEdit`, `QComboBox`, `QDateEdit`, `QTextEdit` theo từng field.
5. Tạo bảng nếu JSON/template có `tables`.
6. Tạo nút hủy/đóng và nút chính.
7. Validate dữ liệu cơ bản khi bấm nút chính.

Hiện tại phần submit trong `dialog_builder.py` mới dừng ở mức demo:

```text
Nếu lỗi validate -> hiện lỗi trong modal
Nếu hợp lệ -> hiện thông báo dữ liệu hợp lệ
```

Để kết nối Backend/Database thật, cần sửa phần submit này để:

```text
Lấy dữ liệu từ input
-> gọi Backend/API hoặc service Python
-> nhận kết quả
-> báo thành công/thất bại
-> refresh bảng ở trang chính nếu cần
```

## 6. JSON có nên kết nối thẳng Database không?

Không nên.

File JSON chỉ nên mô tả giao diện và action cần gọi. Không nên đặt các thông tin như:

- Chuỗi kết nối database.
- Tên user/password database.
- Câu SQL.
- Token bí mật.
- Logic nghiệp vụ phức tạp.

Lý do:

- JSON là file giao diện, không phải nơi xử lý nghiệp vụ.
- Để SQL hoặc mật khẩu trong JSON rất dễ lộ thông tin.
- Backend vẫn phải validate dữ liệu, kiểm tra quyền và xử lý transaction.
- Sau này nếu đổi database hoặc đổi từ DB trực tiếp sang API, không phải sửa toàn bộ JSON.

Cách đúng hơn:

```text
JSON chỉ khai báo: form này khi lưu thì gọi action nào
Python service/API client xử lý: gọi Backend hoặc Database
Backend xử lý: nghiệp vụ, validate, phân quyền, lưu DB
```

## 7. Kiến trúc đề xuất

Nên tổ chức theo một trong hai hướng.

### Hướng A: PyQt gọi REST API

Đây là hướng nên dùng nếu bạn có Backend riêng như FastAPI, Flask, Django, Node.js, Spring Boot, ASP.NET, ...

```text
PyQt UI
-> dialog_builder.py
-> action_runner.py
-> backend_client.py
-> REST API Backend
-> Service/Repository
-> Database
```

Ưu điểm:

- UI không cần biết database dùng gì.
- Backend quản lý validate, phân quyền, transaction.
- Dễ triển khai nhiều client khác nhau: desktop, web, mobile.
- Bảo mật tốt hơn vì DB credential nằm ở Backend.

### Hướng B: PyQt gọi Database/service trực tiếp

Chỉ nên dùng nếu đây là app nội bộ nhỏ, chạy cùng mạng với database và chưa có Backend riêng.

```text
PyQt UI
-> dialog_builder.py
-> action_runner.py
-> services/customer_service.py
-> database.py
-> Database
```

Nhược điểm:

- App desktop phải giữ thông tin kết nối DB.
- Khó kiểm soát phân quyền nếu nhiều máy cùng chạy.
- Dễ lẫn logic giao diện với logic nghiệp vụ.

Nếu mục tiêu là làm hệ thống quản lý phòng net có thể mở rộng, nên ưu tiên hướng REST API.

## 8. Thêm block `action` vào JSON

Để JSON biết sau khi bấm nút chính thì cần gọi Backend nào, có thể thêm block `action`.

Ví dụ `ui_components/customers/add_customer.json`:

```json
{
  "template": "customer_form",
  "title": "Thêm khách hàng",
  "subtitle": "Tạo KHACHHANG và tài khoản thành viên.",
  "primary": "Thêm khách hàng",
  "mode": "form",
  "action": {
    "type": "api",
    "method": "POST",
    "endpoint": "/customers",
    "success_message": "Đã thêm khách hàng thành công.",
    "refresh": "customers.list"
  }
}
```

Ý nghĩa:

| Thuộc tính | Ý nghĩa |
|---|---|
| `type` | Kiểu action, ví dụ `api` hoặc `service` |
| `method` | HTTP method nếu gọi API: `GET`, `POST`, `PUT`, `DELETE` |
| `endpoint` | Đường dẫn API cần gọi |
| `success_message` | Thông báo khi thao tác thành công |
| `refresh` | Gợi ý phần dữ liệu cần refresh sau khi lưu |

Khi người dùng nhập form và bấm `Thêm khách hàng`, app sẽ tạo payload từ input:

```json
{
  "MAKHACHHANG": "KH001",
  "HOTEN": "Nguyễn Văn A",
  "TENDANGNHAP": "nguyenvana",
  "MATKHAU": "123456",
  "SODIENTHOAI": "0900000000",
  "EMAIL": "a@example.com",
  "SODU": "0",
  "TRANGTHAI": "HOẠT ĐỘNG"
}
```

Sau đó gọi:

```text
POST /customers
```

## 9. Thêm `backend_client.py` nếu gọi REST API

Có thể tạo file `backend_client.py` ở root project:

```python
import requests


API_BASE_URL = "http://localhost:8000/api"


def api_request(method, endpoint, payload=None, params=None):
    response = requests.request(
        method,
        f"{API_BASE_URL}{endpoint}",
        json=payload,
        params=params,
        timeout=15,
    )
    response.raise_for_status()

    if response.content:
        return response.json()

    return None
```

File này chỉ có nhiệm vụ gửi request tới Backend.

Ví dụ:

```python
api_request("POST", "/customers", payload={
    "MAKHACHHANG": "KH001",
    "HOTEN": "Nguyễn Văn A"
})
```

## 10. Thêm `action_runner.py`

Nên có một file trung gian để `dialog_builder.py` không phải biết chi tiết gọi API hay service.

Ví dụ tạo `ui_components/action_runner.py`:

```python
from backend_client import api_request


def run_component_action(spec, values):
    action = spec.get("action")
    if not action:
        return {
            "message": "Dữ liệu hợp lệ. Chưa khai báo action backend cho modal này."
        }

    action_type = action.get("type")

    if action_type == "api":
        method = action.get("method", "POST").upper()
        endpoint = action["endpoint"]

        if method == "GET":
            data = api_request(method, endpoint, params=values)
        else:
            data = api_request(method, endpoint, payload=values)

        return {
            "data": data,
            "message": action.get("success_message", "Thao tác thành công."),
            "refresh": action.get("refresh"),
        }

    raise ValueError(f"Loại action chưa hỗ trợ: {action_type}")
```

Sau này nếu có action kiểu `service`, có thể mở rộng trong file này.

## 11. Sửa `dialog_builder.py` để lấy dữ liệu từ form

Trong `dialog_builder.py`, mỗi input hiện đang được lưu trong biến:

```python
inputs = []
```

Có thể thêm hàm gom dữ liệu:

```python
def collect_values():
    values = {}
    for item, widget in inputs:
        name = item.get("name")
        if name:
            values[name] = _value(widget)
    return values
```

Sau đó sửa `submit()` từ trạng thái demo sang gọi action:

```python
from .action_runner import run_component_action


def submit():
    errors = validate()
    if errors:
        status_label.setText("\n".join(errors))
        status_label.setProperty("class", "error")
    else:
        values = collect_values()

        try:
            result = run_component_action(spec, values)
        except Exception as exc:
            status_label.setText(f"Lỗi khi gọi backend: {exc}")
            status_label.setProperty("class", "error")
            status_label.style().unpolish(status_label)
            status_label.style().polish(status_label)
            return

        status_label.setText(result.get("message", "Thao tác thành công."))
        status_label.setProperty("class", "success")

    status_label.style().unpolish(status_label)
    status_label.style().polish(status_label)
```

Đây là điểm quan trọng nhất: JSON không tự gọi DB, mà `dialog_builder.py` đọc `action` trong JSON rồi gọi `action_runner.py`.

## 12. Với form sửa dữ liệu

Ví dụ `edit_customer.json` có thể khai báo:

```json
{
  "template": "customer_form",
  "title": "Sửa khách hàng",
  "subtitle": "Cập nhật thông tin KHACHHANG.",
  "primary": "Lưu thay đổi",
  "mode": "form",
  "action": {
    "type": "api",
    "method": "PUT",
    "endpoint": "/customers/{MAKHACHHANG}",
    "success_message": "Đã cập nhật khách hàng.",
    "refresh": "customers.list"
  }
}
```

Khi chạy thật, app cần biết khách hàng đang được chọn là ai. Có hai cách:

- Lấy `MAKHACHHANG` từ dòng đang chọn trong bảng.
- Hoặc cho `MAKHACHHANG` là field readonly trong form.

Khi gọi API, `action_runner.py` cần thay `{MAKHACHHANG}` bằng giá trị thật trong payload.

Ví dụ:

```text
PUT /customers/KH001
```

## 13. Với modal xóa hoặc xác nhận

Ví dụ `delete_customer_confirm.json`:

```json
{
  "template": "confirm_delete",
  "title": "Xóa khách hàng",
  "subtitle": "Thao tác này không thể hoàn tác.",
  "primary": "Xóa khách hàng",
  "mode": "confirm",
  "action": {
    "type": "api",
    "method": "DELETE",
    "endpoint": "/customers/{MAKHACHHANG}",
    "success_message": "Đã xóa khách hàng.",
    "refresh": "customers.list"
  }
}
```

Lưu ý:

- UI nên bắt người dùng nhập `XOA`.
- Backend vẫn phải kiểm tra quyền.
- Backend phải kiểm tra ràng buộc dữ liệu, ví dụ khách hàng còn hóa đơn/phiên chơi thì có cho xóa không.

## 14. Với modal lọc dữ liệu

Ví dụ `ui_components/admin/system_log_filters.json` có thể mở rộng:

```json
{
  "template": "log_filter",
  "title": "Lọc nhật ký hệ thống",
  "subtitle": "Lọc theo hành động, đối tượng và thời gian.",
  "primary": "Áp dụng lọc",
  "mode": "form",
  "action": {
    "type": "api",
    "method": "GET",
    "endpoint": "/system-logs",
    "target_table": "tableSystemLog",
    "success_message": "Đã áp dụng bộ lọc."
  }
}
```

Khi người dùng bấm `Áp dụng lọc`, form tạo query params:

```text
GET /system-logs?TU_NGAY=2026-05-01&DEN_NGAY=2026-05-14&HANHDONG=THÊM&DOITUONG=KHACHHANG
```

Sau khi API trả danh sách nhật ký, app cần cập nhật bảng trên trang chính, ví dụ bảng có objectName `tableSystemLog`.

Phần này cần thêm cơ chế refresh bảng ở `main.py` hoặc một file riêng như `page_refresh.py`.

## 15. Với modal xem chi tiết

Ví dụ `ui_components/admin/system_log_detail.json`:

```json
{
  "template": "log_detail",
  "title": "Chi tiết nhật ký",
  "subtitle": "Xem đầy đủ bản ghi NHATKYHETHONG.",
  "primary": "Đóng",
  "mode": "detail",
  "load": {
    "type": "api",
    "method": "GET",
    "endpoint": "/system-logs/{MANHATKY}"
  }
}
```

Luồng chạy:

```text
Người dùng chọn một dòng trong bảng nhật ký
-> Bấm xem chi tiết
-> App lấy MANHATKY của dòng đang chọn
-> Mở system_log_detail.json
-> dialog_builder.py gọi GET /system-logs/{MANHATKY}
-> Backend trả dữ liệu
-> dialog_builder.py điền dữ liệu vào các field readonly
```

Ví dụ response:

```json
{
  "MANHATKY": "LOG001",
  "THOIGIAN": "2026-05-14 10:30",
  "TAIKHOAN": "admin",
  "HANHDONG": "THÊM",
  "DOITUONG": "KHACHHANG",
  "NOIDUNG": "Thêm khách hàng KH001",
  "IP": "127.0.0.1"
}
```

## 16. Dữ liệu động cho combo box

Hiện tại nhiều combo đang dùng dữ liệu tĩnh trong `templates.py`.

Ví dụ:

```python
CUSTOMER_STATUS = ["HOẠT ĐỘNG", "KHÓA"]
```

Với các dữ liệu ít thay đổi như trạng thái enum, dùng tĩnh là ổn. Nhưng với dữ liệu như khách hàng, máy trống, phiên chơi, dịch vụ, nên lấy từ Backend.

Có thể thêm `data_sources` vào JSON:

```json
{
  "template": "session_start",
  "title": "Bắt đầu phiên chơi",
  "primary": "Bắt đầu",
  "mode": "form",
  "data_sources": {
    "MAKHACHHANG": {
      "type": "api",
      "method": "GET",
      "endpoint": "/customers/options"
    },
    "MAMAY": {
      "type": "api",
      "method": "GET",
      "endpoint": "/workstations/available"
    }
  }
}
```

Backend nên trả về dạng:

```json
[
  {
    "label": "KH001 - Nguyễn Văn A",
    "value": "KH001"
  },
  {
    "label": "KH002 - Lê Hoàng Nam",
    "value": "KH002"
  }
]
```

Khi dựng combo, nên dùng:

```python
combo.addItem(label, value)
```

Khi lấy dữ liệu gửi Backend, nên lấy `currentData()` thay vì `currentText()`. Như vậy UI hiển thị tên dễ đọc, còn Backend nhận đúng mã khóa chính.

## 17. Refresh bảng sau khi lưu

Sau khi thêm/sửa/xóa thành công, thường cần tải lại bảng trên trang chính.

Ví dụ `add_customer.json` có:

```json
"refresh": "customers.list"
```

Có thể tạo một mapping trong Python:

```python
REFRESH_HANDLERS = {
    "customers.list": refresh_customer_table,
    "workstations.list": refresh_workstation_table,
    "system_logs.list": refresh_system_log_table,
}
```

Sau khi `run_component_action()` trả kết quả:

```python
refresh_key = result.get("refresh")
if refresh_key:
    refresh_handler = REFRESH_HANDLERS.get(refresh_key)
    if refresh_handler:
        refresh_handler()
```

Phần refresh này nên nằm ở tầng page/main window, vì `dialog_builder.py` không nên biết chi tiết bảng nào nằm ở đâu.

## 18. Quy ước endpoint gợi ý

| Module | Method | Endpoint | Mục đích |
|---|---|---|---|
| Khách hàng | `GET` | `/customers` | Lấy danh sách khách hàng |
| Khách hàng | `POST` | `/customers` | Thêm khách hàng |
| Khách hàng | `PUT` | `/customers/{MAKHACHHANG}` | Sửa khách hàng |
| Khách hàng | `DELETE` | `/customers/{MAKHACHHANG}` | Xóa khách hàng |
| Máy trạm | `GET` | `/workstations` | Lấy danh sách máy |
| Máy trạm | `POST` | `/workstations` | Thêm máy |
| Máy trạm | `PUT` | `/workstations/{MAMAY}` | Sửa máy |
| Phiên chơi | `POST` | `/play-sessions` | Bắt đầu phiên |
| Phiên chơi | `POST` | `/play-sessions/{MAPHIEN}/end` | Kết thúc phiên |
| Hóa đơn | `POST` | `/invoices` | Tạo hóa đơn |
| Hóa đơn | `POST` | `/invoices/{MAHOADON}/pay` | Thanh toán |
| Dịch vụ | `GET` | `/services` | Lấy danh sách dịch vụ |
| Dịch vụ | `POST` | `/service-orders` | Tạo đơn dịch vụ |
| Nhật ký | `GET` | `/system-logs` | Lọc nhật ký |
| Nhật ký | `GET` | `/system-logs/{MANHATKY}` | Xem chi tiết nhật ký |

## 19. Quy ước field giữa JSON và Database

Nên giữ tên field trong JSON gần với tên cột database.

Ví dụ:

| JSON field | Cột database | Ý nghĩa |
|---|---|---|
| `MAKHACHHANG` | `KHACHHANG.MAKHACHHANG` | Mã khách hàng |
| `HOTEN` | `KHACHHANG.HOTEN` | Họ tên khách hàng |
| `MAMAY` | `MAYTRAM.MAMAY` | Mã máy |
| `MAPHIEN` | `PHIENCHOI.MAPHIEN` | Mã phiên chơi |
| `MAHOADON` | `HOADON.MAHOADON` | Mã hóa đơn |
| `MADICHVU` | `DICHVU.MADICHVU` | Mã dịch vụ |

Ưu điểm:

- Dễ map dữ liệu từ UI sang Backend.
- Người đọc biết form liên quan tới bảng/cột nào.
- Dễ kiểm tra thiếu field khi nối API.

Backend vẫn có thể convert sang naming convention khác, ví dụ từ `MAKHACHHANG` sang `customer_id`, nhưng cần làm rõ ở tầng API.

## 20. Các bước triển khai thực tế

Thứ tự nên làm:

1. Xác định Backend dùng REST API hay PyQt gọi DB trực tiếp.
2. Nếu dùng REST API, tạo `backend_client.py`.
3. Tạo `ui_components/action_runner.py`.
4. Sửa `dialog_builder.py` để có `collect_values()` và gọi `run_component_action()`.
5. Thêm block `action` vào từng JSON cần kết nối.
6. Với combo cần dữ liệu động, thêm `data_sources`.
7. Với modal chi tiết, thêm `load`.
8. Sửa luồng mở dialog để truyền dữ liệu dòng đang chọn, ví dụ `MAKHACHHANG`, `MAMAY`, `MANHATKY`.
9. Thêm cơ chế refresh bảng sau khi thao tác thành công.
10. Test từng module: thêm, sửa, xóa, xem chi tiết, lọc.

## 21. Những lỗi thường gặp

### Lỗi 1: Đưa SQL trực tiếp vào JSON

Không nên làm:

```json
{
  "sql": "INSERT INTO KHACHHANG ..."
}
```

Nên để Backend hoặc service Python xử lý SQL.

### Lỗi 2: UI validate rồi tin luôn dữ liệu

UI validate chỉ để hỗ trợ người dùng. Backend vẫn phải validate lại:

- Field bắt buộc.
- Kiểu dữ liệu.
- Trạng thái enum.
- Khóa ngoại có tồn tại không.
- Người dùng có quyền thao tác không.

### Lỗi 3: Combo hiển thị label nhưng gửi sai value

Ví dụ combo hiển thị:

```text
KH001 - Nguyễn Văn A
```

Nhưng Backend chỉ cần:

```text
KH001
```

Vì vậy nên dùng `combo.addItem(label, value)` và gửi `currentData()`.

### Lỗi 4: Không refresh bảng sau khi lưu

Nếu thêm khách hàng thành công nhưng bảng không refresh, người dùng sẽ tưởng thao tác thất bại. Vì vậy mỗi action nên có `refresh`.

### Lỗi 5: Không truyền ID dòng đang chọn

Các thao tác sửa/xóa/xem chi tiết cần biết bản ghi nào đang được chọn. Phải lấy ID từ bảng trước khi mở modal.

## 22. Kết luận

Các file JSON trong `ui_components/` không phải là Backend và cũng không phải Database. Chúng là lớp mô tả giao diện phụ.

Cách kết nối đúng nên là:

```text
JSON mô tả form/action
-> dialog_builder.py dựng modal và gom dữ liệu
-> action_runner.py quyết định gọi API/service nào
-> Backend xử lý nghiệp vụ
-> Database lưu dữ liệu
-> UI refresh bảng
```

Cách làm này giữ project dễ mở rộng hơn: thêm một modal mới chỉ cần thêm JSON, còn logic gọi Backend dùng chung qua `action_runner.py`.
