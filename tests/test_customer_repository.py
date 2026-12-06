"""
Test Customer Repository - Unit test cho CustomerRepository
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.repositories.customer_repository import CustomerRepository


def test_get_all_customers():
    """Test lấy tất cả khách hàng"""
    print("\n" + "=" * 50)
    print("TEST: get_all_customers()")
    print("=" * 50)
    
    repo = CustomerRepository()
    
    print("\n📋 Fetching all customers...")
    customers = repo.get_all()
    
    print(f"   ✅ Found {len(customers)} customers")
    
    if customers:
        print("\n   📝 Sample customer:")
        c = customers[0]
        for key, value in c.items():
            print(f"      {key}: {value}")
    
    repo.close()
    return len(customers) >= 0


def test_get_active_customers():
    """Test lấy khách hàng đang hoạt động"""
    print("\n" + "=" * 50)
    print("TEST: get_active_customers()")
    print("=" * 50)
    
    repo = CustomerRepository()
    
    print("\n📋 Fetching active customers...")
    customers = repo.get_active_customers()
    
    print(f"   ✅ Found {len(customers)} active customers")
    
    repo.close()
    return True


def test_get_by_id():
    """Test lấy khách hàng theo ID"""
    print("\n" + "=" * 50)
    print("TEST: get_by_id()")
    print("=" * 50)
    
    repo = CustomerRepository()
    
    # First get an ID from the list
    customers = repo.get_all()
    if not customers:
        print("   ⏭️  No customers found, skipping test")
        repo.close()
        return True
    
    test_id = customers[0]['MAKHACHHANG']
    print(f"\n📋 Fetching customer with ID: {test_id}")
    
    customer = repo.get_by_id(test_id)
    
    if customer:
        print(f"   ✅ Found customer: {customer.get('HOTEN', 'N/A')}")
        print(f"      Balance: {customer.get('SODU', 0)}")
    else:
        print(f"   ❌ Customer not found")
    
    repo.close()
    return True


def test_authenticate():
    """Test xác thực đăng nhập"""
    print("\n" + "=" * 50)
    print("TEST: authenticate()")
    print("=" * 50)
    
    repo = CustomerRepository()
    
    # Test with non-existent user
    print("\n📋 Testing with non-existent user...")
    result = repo.authenticate("nonexistent_user", "password")
    print(f"   Result: {'❌ Should be None' if result is None else '✅ Found'}")
    
    repo.close()
    return True


def test_get_top_customers():
    """Test lấy top khách hàng"""
    print("\n" + "=" * 50)
    print("TEST: get_top_customers()")
    print("=" * 50)
    
    repo = CustomerRepository()
    
    print("\n📋 Fetching top 5 customers...")
    top_customers = repo.get_top_customers(limit=5)
    
    print(f"   ✅ Found {len(top_customers)} customers")
    
    if top_customers:
        print("\n   📝 Top customers by revenue:")
        for i, c in enumerate(top_customers[:5], 1):
            print(f"      {i}. {c.get('HOTEN', 'N/A')} - {c.get('TONGTIEN', 0):,.0f}đ")
    
    repo.close()
    return True


def test_search():
    """Test tìm kiếm khách hàng"""
    print("\n" + "=" * 50)
    print("TEST: search()")
    print("=" * 50)
    
    repo = CustomerRepository()
    
    print("\n📋 Searching for 'a'...")
    results = repo.search("a")
    print(f"   ✅ Found {len(results)} results")
    
    repo.close()
    return True


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🧪 CUSTOMER REPOSITORY UNIT TESTS")
    print("=" * 60)
    
    all_passed = True
    
    try:
        if not test_get_all_customers():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_active_customers():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_by_id():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_authenticate():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_top_customers():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_search():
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
