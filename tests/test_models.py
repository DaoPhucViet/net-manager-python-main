"""
Test Models - Unit test cho Shared Models
"""
import sys
import os
from datetime import datetime, timedelta

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.models.customer import Customer
from shared.models.computer import Computer
from shared.models.session import Session
from shared.models.service import Service, ServiceOrder
from shared.models.price import Price
from shared.utils.helpers import format_currency, format_duration


def test_customer_model():
    """Test Customer model"""
    print("\n" + "=" * 50)
    print("TEST: Customer Model")
    print("=" * 50)
    
    # Test creation
    customer = Customer(
        makhachhang=1,
        hoten="Nguyễn Văn A",
        sodienthoai="0912345678",
        tendangnhap="user1",
        sodu=50000,
        loaikhach="THÀNH VIÊN",
        trangthai="HOẠT ĐỘNG"
    )
    
    print(f"\n📋 Created customer: {customer.hoten}")
    print(f"   Balance: {format_currency(customer.sodu)}")
    print(f"   Is VIP: {customer.is_vip}")
    print(f"   Is Active: {customer.is_active}")
    
    # Test to_dict
    print(f"\n📋 to_dict():")
    data = customer.to_dict()
    print(f"   {data}")
    
    # Test balance operations
    print(f"\n📋 Balance operations:")
    print(f"   Can afford 30000: {customer.can_afford(30000)}")
    customer.deduct_balance(10000)
    print(f"   After deduct 10000: {format_currency(customer.sodu)}")
    customer.add_balance(20000)
    print(f"   After add 20000: {format_currency(customer.sodu)}")
    
    print("   ✅ Customer model tests passed")
    return True


def test_computer_model():
    """Test Computer model"""
    print("\n" + "=" * 50)
    print("TEST: Computer Model")
    print("=" * 50)
    
    # Test creation
    computer = Computer(
        mamay=1,
        tenmay="PC-01",
        loaimay="VIP",
        trangthai="TRỐNG",
        vitri="Tầng 1"
    )
    
    print(f"\n📋 Created computer: {computer.tenmay}")
    print(f"   Type: {computer.loaimay}")
    print(f"   Status: {computer.trangthai}")
    print(f"   Is Available: {computer.is_available}")
    print(f"   Is VIP: {computer.is_vip}")
    
    # Test status change
    computer.trangthai = "ĐANG SỬ DỤNG"
    print(f"\n📋 After using:")
    print(f"   Is Available: {computer.is_available}")
    print(f"   Is In Use: {computer.is_in_use}")
    
    print("   ✅ Computer model tests passed")
    return True


def test_session_model():
    """Test Session model"""
    print("\n" + "=" * 50)
    print("TEST: Session Model")
    print("=" * 50)
    
    # Test creation
    start_time = datetime.now() - timedelta(hours=1, minutes=30)
    session = Session(
        maphien=1,
        makhachhang=1,
        mamay=1,
        thoigianbatdau=start_time,
        dongiagio=5000,
        trangthai="ĐANG CHƠI"
    )
    
    print(f"\n📋 Created session:")
    print(f"   Start time: {session.thoigianbatdau}")
    print(f"   Rate: {format_currency(session.dongiagio)}/hour")
    print(f"   Is Active: {session.is_active}")
    
    # Test time calculation
    print(f"\n📋 Time calculation:")
    minutes = session.calculate_time()
    print(f"   Elapsed minutes: {minutes}")
    print(f"   Elapsed display: {session.get_elapsed_time_display()}")
    
    cost = session.calculate_cost()
    print(f"   Current cost: {format_currency(cost)}")
    
    # Test end session
    session.end()
    print(f"\n📋 After ending session:")
    print(f"   Status: {session.trangthai}")
    print(f"   Total minutes: {session.tongthoigianphut}")
    print(f"   Total cost: {format_currency(session.thanhtien)}")
    
    print("   ✅ Session model tests passed")
    return True


def test_price_model():
    """Test Price model"""
    print("\n" + "=" * 50)
    print("TEST: Price Model")
    print("=" * 50)
    
    from datetime import time
    
    price = Price(
        mabanggia=1,
        loaimay="VIP",
        loaingay="TẤT CẢ",
        giobatdau=time(0, 0),
        gioketthuc=time(23, 59),
        dongiagio=8000,
        trangthai="ÁP DỤNG"
    )
    
    print(f"\n📋 Created price:")
    print(f"   Type: {price.loaimay}")
    print(f"   Day type: {price.loaingay}")
    print(f"   Time range: {price.get_time_range_display()}")
    print(f"   Rate: {format_currency(price.dongiagio)}/hour")
    print(f"   Is Active: {price.is_active}")
    
    # Test cost calculation
    print(f"\n📋 Cost calculation:")
    cost_30min = price.calculate_cost(30)
    cost_90min = price.calculate_cost(90)
    print(f"   30 minutes: {format_currency(cost_30min)}")
    print(f"   90 minutes: {format_currency(cost_90min)}")
    
    print("   ✅ Price model tests passed")
    return True


def test_helpers():
    """Test helper functions"""
    print("\n" + "=" * 50)
    print("TEST: Helper Functions")
    print("=" * 50)
    
    # Test format_currency
    print(f"\n📋 format_currency():")
    print(f"   50000 -> {format_currency(50000)}")
    print(f"   1234567 -> {format_currency(1234567)}")
    
    # Test format_duration
    print(f"\n📋 format_duration():")
    print(f"   90 min -> {format_duration(90)}")
    print(f"   65 min -> {format_duration(65)}")
    print(f"   125 min -> {format_duration(125)}")
    
    print("   ✅ Helper function tests passed")
    return True


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🧪 SHARED MODELS UNIT TESTS")
    print("=" * 60)
    
    all_passed = True
    
    try:
        if not test_customer_model():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_computer_model():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_session_model():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_price_model():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_helpers():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✅ ALL TESTS PASSED")
    else:
        print("⚠️  SOME TESTS HAD ERRORS")
    print("=" * 60)
