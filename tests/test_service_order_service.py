"""
Unit Tests cho ServiceOrderService
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.services import ServiceOrderService


def test_create_order():
    """Test tạo đơn dịch vụ"""
    print("Testing create_order...")
    service = ServiceOrderService()
    
    # Test với session_id không tồn tại
    result = service.create_order(session_id=999, items=[{'madichvu': 1, 'soluong': 1}])
    print(f"Result (session not found): {result}")
    assert result['status'] == 'error'
    
    # Test với items rỗng
    result = service.create_order(session_id=1, items=[])
    print(f"Result (empty items): {result}")
    assert result['status'] == 'error'
    
    print("✓ Create order test completed")


def test_get_order():
    """Test lấy thông tin đơn"""
    print("\nTesting get_order...")
    service = ServiceOrderService()
    
    # Test với order_id không tồn tại
    result = service.get_order(order_id=999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Get order test completed")


def test_get_pending_orders():
    """Test lấy đơn chưa giao"""
    print("\nTesting get_pending_orders...")
    service = ServiceOrderService()
    
    result = service.get_pending_orders()
    print(f"Result: {result}")
    assert result['status'] == 'success'
    print(f"Pending orders: {len(result.get('data', []))}")
    
    print("✓ Get pending orders test completed")


def test_get_orders_by_session():
    """Test lấy đơn theo phiên"""
    print("\nTesting get_orders_by_session...")
    service = ServiceOrderService()
    
    # Test với session_id không hợp lệ
    result = service.get_orders_by_session(None)
    print(f"Result (invalid): {result}")
    assert result['status'] == 'error'
    
    result = service.get_orders_by_session(1)
    print(f"Result: {result}")
    
    print("✓ Get orders by session test completed")


def test_mark_delivered():
    """Test đánh dấu đã giao"""
    print("\nTesting mark_delivered...")
    service = ServiceOrderService()
    
    # Test với order_id không tồn tại
    result = service.mark_delivered(order_id=999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Mark delivered test completed")


def test_mark_paid():
    """Test đánh dấu đã thanh toán"""
    print("\nTesting mark_paid...")
    service = ServiceOrderService()
    
    # Test với order_id không tồn tại
    result = service.mark_paid(order_id=999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Mark paid test completed")


def test_cancel_order():
    """Test hủy đơn"""
    print("\nTesting cancel_order...")
    service = ServiceOrderService()
    
    # Test với order_id không tồn tại
    result = service.cancel_order(order_id=999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Cancel order test completed")


def test_get_menu():
    """Test lấy danh sách dịch vụ"""
    print("\nTesting get_menu...")
    service = ServiceOrderService()
    
    result = service.get_menu()
    print(f"Result: {result}")
    assert result['status'] == 'success'
    print(f"Available services: {len(result.get('data', []))}")
    
    print("✓ Get menu test completed")


def test_get_menu_by_type():
    """Test lấy dịch vụ theo loại"""
    print("\nTesting get_menu_by_type...")
    service = ServiceOrderService()
    
    result = service.get_menu_by_type("ĐỒ ĂN")
    print(f"Result: {result}")
    assert result['status'] == 'success'
    
    print("✓ Get menu by type test completed")


if __name__ == "__main__":
    print("=" * 50)
    print("ServiceOrderService Unit Tests")
    print("=" * 50)
    
    try:
        test_create_order()
        test_get_order()
        test_get_pending_orders()
        test_get_orders_by_session()
        test_mark_delivered()
        test_mark_paid()
        test_cancel_order()
        test_get_menu()
        test_get_menu_by_type()
        
        print("\n" + "=" * 50)
        print("All tests completed!")
        print("=" * 50)
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
