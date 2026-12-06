"""
Unit Tests cho ComputerService
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.services import ComputerService


def test_get_all_computers():
    """Test lấy danh sách tất cả máy"""
    print("Testing get_all_computers...")
    service = ComputerService()
    
    result = service.get_all_computers()
    print(f"Result status: {result['status']}")
    print(f"Computer count: {len(result.get('data', []))}")
    print("✓ Get all computers test completed")


def test_get_available_computers():
    """Test lấy danh sách máy trống"""
    print("\nTesting get_available_computers...")
    service = ComputerService()
    
    result = service.get_available_computers()
    print(f"Result status: {result['status']}")
    print(f"Available count: {len(result.get('data', []))}")
    print("✓ Get available computers test completed")


def test_get_computer_by_id():
    """Test lấy thông tin một máy"""
    print("\nTesting get_computer_by_id...")
    service = ComputerService()
    
    # Test với ID không tồn tại
    result = service.get_computer_by_id(999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Get computer by ID test completed")


def test_lock_computer():
    """Test khóa máy"""
    print("\nTesting lock_computer...")
    service = ComputerService()
    
    # Test với ID không tồn tại
    result = service.lock_computer(999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Lock computer test completed")


def test_unlock_computer():
    """Test mở khóa máy"""
    print("\nTesting unlock_computer...")
    service = ComputerService()
    
    # Test với ID không tồn tại
    result = service.unlock_computer(999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Unlock computer test completed")


def test_set_maintenance():
    """Test đặt máy vào bảo trì"""
    print("\nTesting set_maintenance...")
    service = ComputerService()
    
    # Test với ID không tồn tại
    result = service.set_maintenance(999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Set maintenance test completed")


def test_get_computer_stats():
    """Test lấy thống kê máy"""
    print("\nTesting get_computer_stats...")
    service = ComputerService()
    
    result = service.get_computer_stats()
    print(f"Result: {result}")
    assert result['status'] == 'success'
    assert 'data' in result
    stats = result['data']
    print(f"Total: {stats.get('total')}, Available: {stats.get('available')}")
    
    print("✓ Get computer stats test passed")


def test_invalid_computer_id():
    """Test với computer_id không hợp lệ"""
    print("\nTesting invalid computer_id...")
    service = ComputerService()
    
    result = service.get_computer_by_id(None)
    print(f"Result: {result}")
    assert result['status'] == 'error'
    assert result.get('field') == 'computer_id'
    
    print("✓ Invalid computer_id test passed")


if __name__ == "__main__":
    print("=" * 50)
    print("ComputerService Unit Tests")
    print("=" * 50)
    
    try:
        test_get_all_computers()
        test_get_available_computers()
        test_get_computer_by_id()
        test_lock_computer()
        test_unlock_computer()
        test_set_maintenance()
        test_get_computer_stats()
        test_invalid_computer_id()
        
        print("\n" + "=" * 50)
        print("All tests completed!")
        print("=" * 50)
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
