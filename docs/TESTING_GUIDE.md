# Hướng Dẫn Chạy Tests

## 1. Cài Đặt Môi Trường

### 1.1 Cài Python Dependencies

```bash
cd BTL_PY
pip install -r requirements.txt
```

### 1.2 Kiểm Tra Cấu Hình Database

Đảm bảo file `.env` có thông tin kết nối SQL Server:

```env
DB_SERVER=YOUR_SERVER_NAME
DB_NAME=QUANLYQUANGAME
```

---

## 2. Các File Tests

```
tests/
├── __init__.py
├── run_all_tests.py          # Chạy TẤT CẢ tests
├── test_connection.py         # Test kết nối database
├── test_models.py            # Test shared models
├── test_base_repository.py   # Test BaseRepository
├── test_customer_repository.py
├── test_computer_repository.py
├── test_session_repository.py
└── test_invoice_repository.py
```

---

## 3. Chạy Tests

### 3.1 Chạy Tất Cả Tests (Khuyến nghị)

```bash
cd BTL_PY
python tests/run_all_tests.py
```

**Output mong đợi:**
```
============================================================
🧪 GAME STORE MANAGER - ALL UNIT TESTS
============================================================

------------------------------------------------------------
📋 Test 1: Database Connection
------------------------------------------------------------
✅ Database connected successfully

------------------------------------------------------------
📋 Test 2: Shared Models
------------------------------------------------------------
✅ Customer model created
✅ Computer model created
✅ Session model created
✅ Price model created
✅ Helpers working

------------------------------------------------------------
📋 Test 3: Base Repository
------------------------------------------------------------
📋 Testing get_all()...
   Found 10 records
📋 Testing count()...
   Total records: 10

------------------------------------------------------------
📋 Test 4: Customer Repository
------------------------------------------------------------
📋 Fetching all customers...
   ✅ Found 5 customers

📋 Testing with non-existent user...
   Result: ❌ Should be None

... (tiếp tục)

============================================================
✅ ALL TESTS COMPLETED
============================================================
```

### 3.2 Chạy Test Kết Nối Database

```bash
cd BTL_PY
python tests/test_connection.py
```

**Output mong đợi:**
```
🎉 Database connected successfully
```

### 3.3 Chạy Test Từng Repository

```bash
# Test Customer Repository
python tests/test_customer_repository.py

# Test Computer Repository
python tests/test_computer_repository.py

# Test Session Repository
python tests/test_session_repository.py

# Test Invoice Repository
python tests/test_invoice_repository.py

# Test Base Repository
python tests/test_base_repository.py
```

### 3.4 Chạy Test Models

```bash
python tests/test_models.py
```

---

## 4. Các Test Cases

### 4.1 test_connection.py

| Test | Mô tả |
|------|-------|
| `test_connection()` | Kiểm tra kết nối SQL Server |

### 4.2 test_base_repository.py

| Test | Mô tả |
|------|-------|
| `test_connection()` | Kết nối database |
| `test_base_repository()` | Test get_all(), count() |
| `test_query_methods()` | Test _execute_scalar(), _execute_query() |

### 4.3 test_customer_repository.py

| Test | Mô tả |
|------|-------|
| `test_get_all_customers()` | Lấy tất cả khách hàng |
| `test_get_active_customers()` | Lấy khách hàng HOẠT ĐỘNG |
| `test_get_by_id()` | Lấy theo MAKHACHHANG |
| `test_authenticate()` | Xác thực đăng nhập |
| `test_get_top_customers()` | Top khách hàng theo doanh thu |
| `test_search()` | Tìm kiếm khách hàng |

### 4.4 test_computer_repository.py

| Test | Mô tả |
|------|-------|
| `test_get_all_computers()` | Lấy tất cả máy |
| `test_get_available_computers()` | Lấy máy TRỐNG |
| `test_get_by_status()` | Lấy theo trạng thái |
| `test_get_status_summary()` | Thống kê theo trạng thái |
| `test_get_type_summary()` | Thống kê theo loại máy |
| `test_get_top_computers()` | Top máy được sử dụng |

### 4.5 test_session_repository.py

| Test | Mô tả |
|------|-------|
| `test_get_all_sessions()` | Lấy tất cả phiên |
| `test_get_active_sessions()` | Lấy phiên ĐANG CHƠI |
| `test_count_active()` | Đếm phiên đang chơi |
| `test_get_statistics()` | Thống kê phiên |

### 4.6 test_invoice_repository.py

| Test | Mô tả |
|------|-------|
| `test_get_all_invoices()` | Lấy tất cả hóa đơn |
| `test_get_revenue_by_date()` | Doanh thu theo ngày |
| `test_get_daily_revenue()` | Doanh thu N ngày gần nhất |
| `test_get_monthly_revenue()` | Doanh thu N tháng gần nhất |

---

## 5. Xử Lý Lỗi Thường Gặp

### 5.1 Lỗi "Module not found"

```bash
# Đảm bảo đang ở thư mục BTL_PY
cd BTL_PY

# Cài lại dependencies
pip install -r requirements.txt
```

### 5.2 Lỗi "Connection failed"

1. Kiểm tra SQL Server đang chạy
2. Kiểm tra tên server trong `.env`
3. Kiểm tra ODBC Driver đã cài đặt

```powershell
# Kiểm tra ODBC Driver
odbcad32.exe
```

### 5.3 Lỗi "Table not found"

Database chưa được tạo. Chạy script SQL:

```sql
-- Chạy file docs/QLQG.sql trong SQL Server Management Studio
```

---

## 6. Test Thủ Công

Bạn cũng có thể test trực tiếp bằng Python:

```python
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.repositories.customer_repository import CustomerRepository

# Tạo repository
repo = CustomerRepository()

# Test các method
customers = repo.get_all()
print(f"Tổng khách hàng: {len(customers)}")

# Test đăng nhập
user = repo.authenticate("username", "password")
print(f"Đăng nhập: {user}")

# Đóng kết nối
repo.close()
```

---

## 7. pytest (Nâng cao)

Nếu muốn dùng pytest:

```bash
# Cài pytest (đã có trong requirements.txt)
pip install pytest pytest-cov

# Chạy với pytest
pytest tests/ -v

# Chạy với coverage
pytest tests/ --cov=server/app/repositories --cov-report=html
```

---

## 8. Checklist Trước Khi Push Code

- [ ] Chạy `python tests/run_all_tests.py`
- [ ] Tất cả tests phải PASS
- [ ] Database connection OK
- [ ] Không có lỗi "Module not found"

---

## Liên Hệ

Nếu gặp lỗi không giải quyết được, hãy:
1. Copy toàn bộ output của test
2. Gửi screenshot lỗi
3. Mô tả các bước đã thực hiện
