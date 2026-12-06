"""
Unit Tests cho PromotionService
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.services import PromotionService


def test_get_all_promotions():
    """Test lấy tất cả khuyến mãi"""
    print("Testing get_all_promotions...")
    service = PromotionService()
    
    result = service.get_all_promotions()
    print(f"Result status: {result['status']}")
    print(f"Promotion count: {len(result.get('data', []))}")
    print("✓ Get all promotions test completed")


def test_get_active_promotions():
    """Test lấy khuyến mãi đang áp dụng"""
    print("\nTesting get_active_promotions...")
    service = PromotionService()
    
    result = service.get_active_promotions()
    print(f"Result status: {result['status']}")
    print(f"Active promotions: {len(result.get('data', []))}")
    
    print("✓ Get active promotions test completed")


def test_get_promotion():
    """Test lấy thông tin một khuyến mãi"""
    print("\nTesting get_promotion...")
    service = PromotionService()
    
    # Test với ID không tồn tại
    result = service.get_promotion(999)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    print("✓ Get promotion test completed")


def test_calculate_discount():
    """Test tính số tiền được giảm"""
    print("\nTesting calculate_discount...")
    service = PromotionService()
    
    # Test với ID không tồn tại
    result = service.calculate_discount(999, 100000)
    print(f"Result (not found): {result}")
    assert result['status'] == 'error'
    
    # Test với số tiền không hợp lệ
    result = service.calculate_discount(1, -100)
    print(f"Result (invalid amount): {result}")
    assert result['status'] == 'error'
    
    print("✓ Calculate discount test completed")


def test_get_best_promotion():
    """Test lấy khuyến mãi tốt nhất"""
    print("\nTesting get_best_promotion...")
    service = PromotionService()
    
    # Test với số tiền không hợp lệ
    result = service.get_best_promotion(-100)
    print(f"Result (invalid amount): {result}")
    assert result['status'] == 'error'
    
    result = service.get_best_promotion(100000)
    print(f"Result: {result}")
    
    print("✓ Get best promotion test completed")


def test_get_expired_promotions():
    """Test lấy khuyến mãi đã hết hạn"""
    print("\nTesting get_expired_promotions...")
    service = PromotionService()
    
    result = service.get_expired_promotions()
    print(f"Result: {result}")
    assert result['status'] == 'success'
    
    print("✓ Get expired promotions test completed")


if __name__ == "__main__":
    print("=" * 50)
    print("PromotionService Unit Tests")
    print("=" * 50)
    
    try:
        test_get_all_promotions()
        test_get_active_promotions()
        test_get_promotion()
        test_calculate_discount()
        test_get_best_promotion()
        test_get_expired_promotions()
        
        print("\n" + "=" * 50)
        print("All tests completed!")
        print("=" * 50)
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
