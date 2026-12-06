# Phase 3: Service Layer - Issues cho 3 thành viên

## Tổng quan Phase 3

Phase 3 xây dựng tầng Service - chứa business logic, gọi Repository, không truy cập DB trực tiếp.

**Cấu trúc thư mục cần tạo:**
```
server/app/services/
├── __init__.py
├── base_service.py           # Base class
├── auth_service.py           # Đăng nhập, xác thực
├── customer_service.py       # Quản lý khách hàng
├── computer_service.py       # Quản lý máy trạm
├── session_service.py        # Quản lý phiên chơi
├── billing_service.py        # Tính tiền, hóa đơn
├── service_order_service.py  # Gọi dịch vụ
├── promotion_service.py      # Khuyến mãi
└── statistics_service.py     # Thống kê báo cáo
```

---

## ISSUE 1: Authentication & Computer Management
**Assignee: Tv1:bach_hoang_duong**

### File cần tạo:
- `server/app/services/base_service.py` - Base class cho tất cả services
- `server/app/services/__init__.py`
- `server/app/services/auth_service.py`
- `server/app/services/computer_service.py`

### Chi tiết từng file:

#### 1. base_service.py
```python
class BaseService:
    """Base class cho tất cả services"""
    def __init__(self):
        self._repositories = {}
    
    def _get_repository(self, repo_class):
        # Lazy load repository
        pass
```

#### 2. auth_service.py
```python
class AuthService(BaseService):
    """Xử lý đăng nhập, xác thực"""
    
    def login(self, username: str, password: str) -> dict:
        """Đăng nhập, trả về thông tin khách hàng"""
        pass
    
    def logout(self, customer_id: int) -> bool:
        """Đăng xuất"""
        pass
    
    def verify_session(self, session_id: int) -> bool:
        """Kiểm tra phiên còn valid không"""
        pass
```

#### 3. computer_service.py
```python
class ComputerService(BaseService):
    """Quản lý máy trạm"""
    
    def get_all_computers(self) -> list:
        """Lấy danh sách tất cả máy"""
        pass
    
    def get_available_computers(self) -> list:
        """Lấy danh sách máy trống"""
        pass
    
    def lock_computer(self, computer_id: int) -> bool:
        """Khóa máy"""
        pass
    
    def unlock_computer(self, computer_id: int) -> bool:
        """Mở khóa máy"""
        pass
    
    def set_maintenance(self, computer_id: int) -> bool:
        """Đặt máy vào chế độ bảo trì"""
        pass
```

### Test file cần tạo:
- `tests/test_auth_service.py`
- `tests/test_computer_service.py`

### Dependencies:
- Repository: `CustomerRepository`, `ComputerRepository`
- Models: `Customer`, `Computer`

### Done criteria:
- [ ] Chạy được `python tests/test_auth_service.py`
- [ ] Chạy được `python tests/test_computer_service.py`
- [ ] Code clean, có docstring

---

## ISSUE 2: Session & Billing Management
**Assignee: Tv2:Nguyen_phuong_thao**

### File cần tạo:
- `server/app/services/session_service.py`
- `server/app/services/billing_service.py`
- `server/app/services/customer_service.py`

### Chi tiết từng file:

#### 1. session_service.py
```python
class SessionService(BaseService):
    """Quản lý phiên chơi game"""
    
    def start_session(self, computer_id: int, customer_id: int) -> dict:
        """Bắt đầu phiên chơi mới"""
        pass
    
    def end_session(self, session_id: int) -> dict:
        """Kết thúc phiên chơi, trả về thông tin thanh toán"""
        pass
    
    def get_active_session(self, customer_id: int = None, computer_id: int = None):
        """Lấy phiên đang hoạt động"""
        pass
    
    def get_current_cost(self, session_id: int) -> float:
        """Tính tiền hiện tại của phiên"""
        pass
    
    def get_session_history(self, customer_id: int) -> list:
        """Lấy lịch sử phiên của khách"""
        pass
```

#### 2. billing_service.py
```python
class BillingService(BaseService):
    """Xử lý thanh toán, hóa đơn"""
    
    def create_invoice(self, session_id: int) -> dict:
        """Tạo hóa đơn cho phiên"""
        pass
    
    def pay_invoice(self, invoice_id: int, payment_method: str) -> bool:
        """Thanh toán hóa đơn"""
        pass
    
    def get_invoice(self, invoice_id: int) -> dict:
        """Lấy thông tin hóa đơn"""
        pass
    
    def get_unpaid_invoices(self, customer_id: int) -> list:
        """Lấy hóa đơn chưa thanh toán"""
        pass
    
    def apply_promotion(self, invoice_id: int, promotion_id: int) -> dict:
        """Áp dụng khuyến mãi vào hóa đơn"""
        pass
```

#### 3. customer_service.py
```python
class CustomerService(BaseService):
    """Quản lý khách hàng"""
    
    def register(self, name: str, phone: str, username: str, password: str) -> dict:
        """Đăng ký khách hàng mới"""
        pass
    
    def get_customer(self, customer_id: int) -> dict:
        """Lấy thông tin khách hàng"""
        pass
    
    def update_balance(self, customer_id: int, amount: float) -> bool:
        """Nạp tiền vào tài khoản"""
        pass
    
    def deduct_balance(self, customer_id: int, amount: float) -> bool:
        """Trừ tiền từ tài khoản"""
        pass
    
    def search_customer(self, keyword: str) -> list:
        """Tìm kiếm khách hàng"""
        pass
```

### Test file cần tạo:
- `tests/test_session_service.py`
- `tests/test_billing_service.py`
- `tests/test_customer_service.py`

### Dependencies:
- Repository: `SessionRepository`, `InvoiceRepository`, `CustomerRepository`, `PriceRepository`, `PromotionRepository`
- Models: `Session`, `Invoice`, `Customer`

### Done criteria:
- [ ] Chạy được `python tests/test_session_service.py`
- [ ] Chạy được `python tests/test_billing_service.py`
- [ ] Chạy được `python tests/test_customer_service.py`
- [ ] Code clean, có docstring

---

## ISSUE 3: Service Order & Statistics
**Assignee: Tv3: dao_phuc_viet**

### File cần tạo:
- `server/app/services/service_order_service.py`
- `server/app/services/promotion_service.py`
- `server/app/services/statistics_service.py`

### Chi tiết từng file:

#### 1. service_order_service.py
```python
class ServiceOrderService(BaseService):
    """Quản lý đơn dịch vụ (đồ ăn, nước uống)"""
    
    def create_order(self, session_id: int, items: list) -> dict:
        """Tạo đơn dịch vụ mới"""
        # items = [{'madichvu': 1, 'soluong': 2}, ...]
        pass
    
    def get_order(self, order_id: int) -> dict:
        """Lấy thông tin đơn"""
        pass
    
    def get_pending_orders(self) -> list:
        """Lấy các đơn chưa giao"""
        pass
    
    def mark_delivered(self, order_id: int) -> bool:
        """Đánh dấu đã giao"""
        pass
    
    def mark_paid(self, order_id: int) -> bool:
        """Đánh dấu đã thanh toán"""
        pass
    
    def cancel_order(self, order_id: int) -> bool:
        """Hủy đơn"""
        pass
    
    def get_menu(self) -> list:
        """Lấy danh sách dịch vụ có thể đặt"""
        pass
```

#### 2. promotion_service.py
```python
class PromotionService(BaseService):
    """Quản lý khuyến mãi"""
    
    def get_active_promotions(self) -> list:
        """Lấy các khuyến mãi đang áp dụng"""
        pass
    
    def calculate_discount(self, promotion_id: int, amount: float) -> float:
        """Tính số tiền được giảm"""
        pass
    
    def get_best_promotion(self, amount: float) -> dict:
        """Lấy khuyến mãi tốt nhất cho một số tiền"""
        pass
```

#### 3. statistics_service.py
```python
class StatisticsService(BaseService):
    """Thống kê và báo cáo"""
    
    def get_dashboard(self) -> dict:
        """Dashboard tổng quan - số máy, phiên, doanh thu"""
        pass
    
    def get_daily_revenue(self, days: int = 7) -> list:
        """Doanh thu theo ngày"""
        pass
    
    def get_monthly_revenue(self, months: int = 12) -> list:
        """Doanh thu theo tháng"""
        pass
    
    def get_computer_usage(self) -> list:
        """Thống kê sử dụng máy"""
        pass
    
    def get_top_customers(self, limit: int = 10) -> list:
        """Top khách hàng theo doanh thu"""
        pass
    
    def get_service_stats(self) -> dict:
        """Thống kê dịch vụ"""
        pass
```

### Test file cần tạo:
- `tests/test_service_order_service.py`
- `tests/test_promotion_service.py`
- `tests/test_statistics_service.py`

### Dependencies:
- Repository: `ServiceRepository`, `ServiceOrderRepository`, `PromotionRepository`, `InvoiceRepository`, `SessionRepository`, `ComputerRepository`
- Models: `Service`, `ServiceOrder`, `Promotion`

### Done criteria:
- [ ] Chạy được `python tests/test_service_order_service.py`
- [ ] Chạy được `python tests/test_promotion_service.py`
- [ ] Chạy được `python tests/test_statistics_service.py`
- [ ] Code clean, có docstring

---

## Tổng kết

| Issue | Thành viên | Số files | Độ khó |
|-------|------------|-----------|--------|
| #1 | Authentication & Computer | 4 files + 2 tests | Trung bình |
| #2 | Session & Billing | 3 files + 3 tests | Trung bình |
| #3 | Service Order & Statistics | 3 files + 3 tests | Trung bình |

---

## Hướng dẫn chung

### 1. Cấu trúc Service

```python
class XxxService(BaseService):
    def __init__(self):
        super().__init__()
        self._customer_repo = None  # Lazy load
    
    @property
    def customer_repo(self):
        if self._customer_repo is None:
            self._customer_repo = CustomerRepository()
        return self._customer_repo
    
    def some_method(self) -> dict:
        """Docstring mô tả method"""
        try:
            # Business logic
            result = self.customer_repo.get_all()
            return {"status": "success", "data": result}
        except Exception as e:
            return {"status": "error", "message": str(e)}
```

### 2. Return format chuẩn

```python
# Success
return {"status": "success", "data": {...}}

# Error
return {"status": "error", "message": "Lỗi gì đó"}

# Validation
return {"status": "error", "message": "Invalid input", "field": "username"}
```

### 3. Chạy test

```bash
cd BTL_PY
python tests/test_xxx_service.py
```

### 4. Đẩy code lên GitHub

```bash
# Tạo branch cho issue của bạn
git checkout -b phase-3-issue-#N

# Thêm files
git add server/app/services/xxx_service.py
git add tests/test_xxx_service.py

# Commit
git commit -m "Phase 3: Add XxxService - Issue #N"

# Push
git push origin phase-3-issue-#N
```

---

## Liên hệ

Nếu gặp khó khăn, hãy hỏi trong issue hoặc nhắn team.
