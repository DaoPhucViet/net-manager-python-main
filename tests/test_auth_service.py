"""
Unit Tests cho AuthService
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.services import AuthService


def test_login_success():
    """Test đăng nhập thành công"""
    print("Testing login...")
    auth_service = AuthService()
    
    # Test với dữ liệu mẫu
    result = auth_service.login("testuser", "testpass")
    print(f"Result: {result}")
    print("✓ Login test completed")


def test_login_invalid_username():
    """Test đăng nhập với username không tồn tại"""
    print("\nTesting login with invalid username...")
    auth_service = AuthService()
    
    result = auth_service.login("nonexistent", "password")
    print(f"Result: {result}")
    assert result['status'] == 'error'
    print("✓ Invalid username test passed")


def test_login_empty_credentials():
    """Test đăng nhập với credentials rỗng"""
    print("\nTesting login with empty credentials...")
    auth_service = AuthService()
    
    result = auth_service.login("", "")
    print(f"Result: {result}")
    assert result['status'] == 'error'
    assert 'field' in result
    print("✓ Empty credentials test passed")


def test_verify_session():
    """Test kiểm tra phiên"""
    print("\nTesting verify session...")
    auth_service = AuthService()
    
    result = auth_service.verify_session(999)
    print(f"Result: {result}")
    print("✓ Verify session test completed")


def test_quick_login():
    """Test đăng nhập nhanh"""
    print("\nTesting quick login...")
    auth_service = AuthService()
    
    result = auth_service.quick_login(1)
    print(f"Result: {result}")
    print("✓ Quick login test completed")


def test_base_response_methods():
    """Test các phương thức response của BaseService"""
    print("\nTesting base response methods...")
    auth_service = AuthService()
    
    # Test success response
    success = auth_service._success_response(data={"test": "value"}, message="OK")
    print(f"Success response: {success}")
    assert success['status'] == 'success'
    assert success['data'] == {"test": "value"}
    
    # Test error response
    error = auth_service._error_response("Error occurred", "ERR_CODE")
    print(f"Error response: {error}")
    assert error['status'] == 'error'
    assert error['message'] == "Error occurred"
    
    # Test validation error
    validation = auth_service._validation_error("Invalid input", "field_name")
    print(f"Validation response: {validation}")
    assert validation['status'] == 'error'
    assert validation['type'] == 'validation'
    assert validation['field'] == 'field_name'
    
    print("✓ Base response methods test passed")


if __name__ == "__main__":
    print("=" * 50)
    print("AuthService Unit Tests")
    print("=" * 50)
    
    try:
        test_login_success()
        test_login_invalid_username()
        test_login_empty_credentials()
        test_verify_session()
        test_quick_login()
        test_base_response_methods()
        
        print("\n" + "=" * 50)
        print("All tests completed!")
        print("=" * 50)
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
