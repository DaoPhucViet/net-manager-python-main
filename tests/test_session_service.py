"""
Unit Tests cho SessionService
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.services import SessionService


def test_start_session():
    """Test bắt đầu phiên chơi"""
    print("Testing start_session...")
    service = SessionService()
    
    # Test với computer_id không hợp lệ
    result = service.start_session(computer_id=999)
    print(f"Result (computer not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Start session test completed")


def test_end_session():
    """Test kết thúc phiên chơi"""
    print("\nTesting end_session...")
    service = SessionService()
    
    # Test với session_id không tồn tại
    result = service.end_session(session_id=999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ End session test completed")


def test_get_active_session():
    """Test lấy phiên đang hoạt động"""
    print("\nTesting get_active_session...")
    service = SessionService()
    
    # Test không có tham số
    result = service.get_active_session()
    print(f"Result (no params): {result}")
    assert result['status'] == 'error'
    
    # Test với customer_id
    result = service.get_active_session(customer_id=1)
    print(f"Result (by customer): {result}")
    
    print("✓ Get active session test completed")


def test_get_current_cost():
    """Test tính tiền hiện tại"""
    print("\nTesting get_current_cost...")
    service = SessionService()
    
    # Test với session_id không tồn tại
    result = service.get_current_cost(session_id=999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Get current cost test completed")


def test_get_session_history():
    """Test lấy lịch sử phiên"""
    print("\nTesting get_session_history...")
    service = SessionService()
    
    result = service.get_session_history(customer_id=1)
    print(f"Result: {result}")
    assert result['status'] == 'success'
    
    print("✓ Get session history test completed")


def test_get_all_active_sessions():
    """Test lấy tất cả phiên đang hoạt động"""
    print("\nTesting get_all_active_sessions...")
    service = SessionService()
    
    result = service.get_all_active_sessions()
    print(f"Result: {result}")
    assert result['status'] == 'success'
    print(f"Active sessions: {len(result.get('data', []))}")
    
    print("✓ Get all active sessions test completed")


def test_cancel_session():
    """Test hủy phiên"""
    print("\nTesting cancel_session...")
    service = SessionService()
    
    # Test với session_id không tồn tại
    result = service.cancel_session(session_id=999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Cancel session test completed")


def test_invalid_session_id():
    """Test với session_id không hợp lệ"""
    print("\nTesting invalid session_id...")
    service = SessionService()
    
    result = service.end_session(session_id=None)
    print(f"Result: {result}")
    assert result['status'] == 'error'
    assert result.get('field') == 'session_id'
    
    print("✓ Invalid session_id test passed")


if __name__ == "__main__":
    print("=" * 50)
    print("SessionService Unit Tests")
    print("=" * 50)
    
    try:
        test_start_session()
        test_end_session()
        test_get_active_session()
        test_get_current_cost()
        test_get_session_history()
        test_get_all_active_sessions()
        test_cancel_session()
        test_invalid_session_id()
        
        print("\n" + "=" * 50)
        print("All tests completed!")
        print("=" * 50)
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
