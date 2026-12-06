"""
Unit Tests cho CustomerService
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.services import CustomerService


def test_register_success():
    """Test đăng ký khách hàng mới"""
    print("Testing register...")
    service = CustomerService()
    
    # Test với dữ liệu mẫu
    result = service.register(
        name="Test Customer",
        phone="0912345678",
        username="testcustomer",
        password="test123"
    )
    print(f"Result: {result}")
    print("✓ Register test completed")


def test_register_empty_name():
    """Test đăng ký với tên rỗng"""
    print("\nTesting register with empty name...")
    service = CustomerService()
    
    result = service.register(name="", phone="0912345678")
    print(f"Result: {result}")
    assert result['status'] == 'error'
    assert result.get('field') == 'name'
    
    print("✓ Empty name test passed")


def test_get_customer():
    """Test lấy thông tin khách hàng"""
    print("\nTesting get_customer...")
    service = CustomerService()
    
    result = service.get_customer(999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Get customer test completed")


def test_get_all_customers():
    """Test lấy danh sách tất cả khách hàng"""
    print("\nTesting get_all_customers...")
    service = CustomerService()
    
    result = service.get_all_customers()
    print(f"Result status: {result['status']}")
    print(f"Customer count: {len(result.get('data', []))}")
    
    print("✓ Get all customers test completed")


def test_update_balance():
    """Test nạp tiền"""
    print("\nTesting update_balance...")
    service = CustomerService()
    
    # Test với ID không tồn tại
    result = service.update_balance(999, 100000)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Update balance test completed")


def test_deduct_balance():
    """Test trừ tiền"""
    print("\nTesting deduct_balance...")
    service = CustomerService()
    
    # Test với ID không tồn tại
    result = service.deduct_balance(999, 50000)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Deduct balance test completed")


def test_search_customer():
    """Test tìm kiếm khách hàng"""
    print("\nTesting search_customer...")
    service = CustomerService()
    
    # Test với từ khóa quá ngắn
    result = service.search_customer("a")
    print(f"Result (too short): {result}")
    assert result['status'] == 'error'
    
    # Test với từ khóa hợp lệ
    result = service.search_customer("test")
    print(f"Result (search): {result}")
    
    print("✓ Search customer test completed")


def test_invalid_amount():
    """Test với số tiền không hợp lệ"""
    print("\nTesting invalid amount...")
    service = CustomerService()
    
    result = service.update_balance(1, -100)
    print(f"Result: {result}")
    assert result['status'] == 'error'
    assert result.get('field') == 'amount'
    
    print("✓ Invalid amount test passed")


def test_get_top_customers():
    """Test lấy top khách hàng"""
    print("\nTesting get_top_customers...")
    service = CustomerService()
    
    result = service.get_top_customers(limit=10)
    print(f"Result: {result}")
    assert result['status'] == 'success'
    
    print("✓ Get top customers test completed")


def test_update_customer():
    """Test cập nhật thông tin khách hàng"""
    print("\nTesting update_customer...")
    service = CustomerService()
    
    # 1. Update với ID không tồn tại
    result = service.update_customer(999, hoten="New Name")
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    # 2. Update thành công cho khách hàng có MAKHACHHANG = 2 (từ test_register_success)
    result = service.update_customer(2, hoten="Updated Fullname", sodienthoai="0999999999")
    print(f"Result (success): {result}")
    assert result['status'] == 'success'
    assert result['data']['HOTEN'] == 'Updated Fullname'
    assert result['data']['SODIENTHOAI'] == '0999999999'
    
    print("✓ Update customer test completed")


if __name__ == "__main__":
    print("=" * 50)
    print("CustomerService Unit Tests")
    print("=" * 50)
    
    try:
        test_register_success()
        test_register_empty_name()
        test_get_customer()
        test_get_all_customers()
        test_update_balance()
        test_deduct_balance()
        test_search_customer()
        test_invalid_amount()
        test_get_top_customers()
        test_update_customer()
        
        print("\n" + "=" * 50)
        print("All tests completed!")
        print("=" * 50)
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
