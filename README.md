# Net Manager – Python

Dự án quản lý phòng máy/quán game, gồm ứng dụng Server, Client, mã dùng chung, giao tiếp realtime, cấu hình cơ sở dữ liệu và bộ kiểm thử. Tài liệu phân tích, đặc tả, sơ đồ và test case được lưu trong `docs/` cùng các tài liệu ở thư mục gốc.

## Cấu trúc chính

- `server/`: ứng dụng và dịch vụ phía Server, cấu hình, truy cập cơ sở dữ liệu.
- `client/`: ứng dụng phía máy trạm.
- `shared/`: thành phần dùng chung giữa Server và Client.
- `tests/`: unit, integration, property và smoke tests.
- `docs/`: tài liệu thiết kế, hướng dẫn, SQL và ghi chú triển khai.
- `Giaodien/`: tài nguyên giao diện Qt Designer.

## Yêu cầu

- Python 3.11+ (theo tài liệu dự án).
- SQL Server và ODBC Driver phù hợp nếu chạy các chức năng cần cơ sở dữ liệu.
- Các máy Client/Server cần cấu hình mạng theo hướng dẫn trong `docs/readme.md` nếu triển khai trên nhiều máy.

## Cấu hình môi trường

Không commit file `.env`, machine token hoặc thông tin kết nối thật. Tạo file cấu hình cục bộ từ các mẫu:

```bash
# Server
cp server/config/.env.example server/config/.env

# Client
cp client/config/.env.example client/config/.env
```

Trên Windows có thể sao chép hai file bằng File Explorer hoặc lệnh `copy`. Sau đó cập nhật các giá trị phù hợp với máy của bạn.

Các biến cần chú ý:

- `DB_DSN`: chuỗi kết nối SQL Server.
- `RT_HOST`, `RT_PORT`: địa chỉ và cổng realtime.
- `MACHINE_TOKEN_PATH`: đường dẫn tới machine token của máy Client.
- `OPENAI_API_KEY`: khóa dùng cho phần AI summary (nếu bật).
- `GROQ_API_KEY`: khóa dùng cho phần AI chat. Để trống nếu không sử dụng tính năng này.

**Không dán API key, mật khẩu, machine token hoặc chuỗi kết nối thật vào source code, README, issue hay commit.** Nếu khóa đã từng được commit hoặc chia sẻ, hãy thu hồi và tạo khóa mới; xóa khỏi file hiện tại không xóa được khỏi lịch sử Git cũ.

## Cài đặt dependencies

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate

pip install -r server/requirements.txt
```

`client/requirements.txt` hiện không khai báo dependency riêng. Một số chức năng giao diện cũ có thể yêu cầu thêm thư viện tùy môi trường; xem tài liệu và thông báo lỗi khi chạy.

## Chạy ứng dụng

Các entry point hiện có ở thư mục gốc:

```bash
python run_server.py
python run_client.py
```

Kiểm tra cấu hình mạng, cơ sở dữ liệu và token trước khi chạy Client trên máy khác. Tham khảo `docs/readme.md`, `docs/user_guide.md` và các tài liệu trong `docs/` để biết chi tiết triển khai.

## Chạy kiểm thử

```bash
python -m pytest
```

Một số bài kiểm thử cần các dependency tùy chọn, SQL Server hoặc cấu hình môi trường. Kết quả kiểm thử phụ thuộc môi trường thực thi.

## Đưa lên GitHub

```bash
git init
git add .
git status
# Kiểm tra kỹ danh sách file, đặc biệt không có .env, machine token, log hoặc dữ liệu cá nhân.
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<your-account>/<your-repository>.git
git push -u origin main
```

Nếu repository GitHub đã tồn tại và có commit, hãy kiểm tra hướng dẫn đồng bộ trước khi push để tránh ghi đè lịch sử.
