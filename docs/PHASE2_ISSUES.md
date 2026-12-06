# Phase 2: Repository Layer - Issues cho 3 thành viên

## Tổng quan Phase 2

Phase 2 đã hoàn thành. Dưới đây là chia files để tạo issues trên GitHub.

---

## ISSUE 1: Repositories - Phần 1
**Assignee: Tv1:bach_hoang_duong**

### Files đã làm:
```
server/app/repositories/base_repository.py
server/app/repositories/__init__.py
server/app/repositories/customer_repository.py
server/app/repositories/computer_repository.py
```

### Mô tả:
- **base_repository.py** - Base class với CRUD operations chung
- **customer_repository.py** - Repository cho KHACHHANG (thêm, sửa, xóa, tìm kiếm, xác thực)
- **computer_repository.py** - Repository cho MAYTRAM (trạng thái, khóa/mở, thống kê)

### Database Tables:
- KHACHHANG
- MAYTRAM

### Labels:
`phase-2` `repository` `backend`

### Done criteria:
- [x] Đã code xong
- [x] Tests chạy OK
- [x] Merge vào main

---

## ISSUE 2: Repositories - Phần 2
**Assignee: Tv2:nguyen_phuong_thao**

### Files đã làm:
```
server/app/repositories/session_repository.py
server/app/repositories/invoice_repository.py
server/app/repositories/price_repository.py
```

### Mô tả:
- **session_repository.py** - Repository cho PHIENCHOI (bắt đầu/kết thúc phiên, tính tiền)
- **invoice_repository.py** - Repository cho HOADON, CHITIETHOADON (tạo hóa đơn, doanh thu)
- **price_repository.py** - Repository cho BANGGIA (quản lý bảng giá)

### Database Tables:
- PHIENCHOI
- HOADON
- CHITIETHOADON
- BANGGIA

### Labels:
`phase-2` `repository` `backend`

### Done criteria:
- [x] Đã code xong
- [x] Tests chạy OK
- [x] Merge vào main

---

## ISSUE 3: Repositories - Phần 3
**Assignee: Tv3:dao_phuc_viet**

### Files đã làm:
```
server/app/repositories/service_repository.py
server/app/repositories/game_repository.py
server/app/repositories/promotion_repository.py
server/app/repositories/log_repository.py
```

### Mô tả:
- **service_repository.py** - Repository cho DICHVU, DONDICHVU (đồ ăn, nước uống, thẻ game)
- **game_repository.py** - Repository cho GAME, MAY_GAME (quản lý game cài đặt)
- **promotion_repository.py** - Repository cho KHUYENMAI (khuyến mãi, giảm giá)
- **log_repository.py** - Repository cho NHATKYHETHONG (nhật ký hành động)

### Database Tables:
- DICHVU
- DONDICHVU
- GAME
- MAY_GAME
- KHUYENMAI
- NHATKYHETHONG

### Labels:
`phase-2` `repository` `backend`

### Done criteria:
- [x] Đã code xong
- [x] Tests chạy OK
- [x] Merge vào main

---

## Tổng kết

| Issue | Files | Tables |
|-------|-------|--------|
| #1 | 4 files | KHACHHANG, MAYTRAM |
| #2 | 3 files | PHIENCHOI, HOADON, BANGGIA |
| #3 | 4 files | DICHVU, GAME, KHUYENMAI, NHATKY |

---

## Shared Components (Đã làm chung)

```
shared/models/          # 10 model classes
shared/utils/          # Helper functions  
shared/constants/      # Constants
shared/protocol/       # Message protocol
tests/                 # 7 test files
```

---

## Test Results
```
✅ Database Connection: OK
✅ All 7 test suites: PASS
✅ Repositories: 10/10 hoạt động
```

---

## Tiếp theo

Sau khi merge Phase 2:
- **Phase 3: Service Layer** - Chia tiếp 3 người
- **Phase 4: Socket Communication** - Client/Server
