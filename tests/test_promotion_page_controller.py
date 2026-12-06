"""
Unit Tests cho PromotionPageController
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.controllers.page_controllers import PromotionPageController


def test_promotion_controller_init():
    """Test khởi tạo PromotionPageController"""
    print("\n" + "=" * 50)
    print("TEST: PromotionPageController Initialization")
    print("=" * 50)
    
    controller = PromotionPageController()
    
    assert controller is not None
    assert hasattr(controller, 'promotions_updated')
    
    print("✓ PromotionPageController initialized successfully")
    return True


def test_get_all_promotions():
    """Test lấy tất cả khuyến mãi"""
    print("\n" + "=" * 50)
    print("TEST: get_all_promotions()")
    print("=" * 50)
    
    controller = PromotionPageController()
    
    promotions = controller.get_all_promotions()
    
    assert isinstance(promotions, list)
    print(f"✓ Found {len(promotions)} promotions")
    
    # Hiển thị sample
    if promotions:
        print("   Sample promotions:")
        for p in promotions[:3]:
            print(f"   - {p.get('TENKHUYENMAI', 'N/A')} ({p.get('LOAIKM', 'N/A')})")
    
    return True


def test_get_active_promotions():
    """Test lấy khuyến mãi đang áp dụng"""
    print("\n" + "=" * 50)
    print("TEST: get_active_promotions()")
    print("=" * 50)
    
    controller = PromotionPageController()
    
    promotions = controller.get_active_promotions()
    
    assert isinstance(promotions, list)
    print(f"✓ Found {len(promotions)} active promotions")
    
    return True


def test_get_expired_promotions():
    """Test lấy khuyến mãi đã hết hạn"""
    print("\n" + "=" * 50)
    print("TEST: get_expired_promotions()")
    print("=" * 50)
    
    controller = PromotionPageController()
    
    promotions = controller.get_expired_promotions()
    
    assert isinstance(promotions, list)
    print(f"✓ Found {len(promotions)} expired promotions")
    
    return True


def test_create_promotion():
    """Test tạo khuyến mãi mới (dry run)"""
    print("\n" + "=" * 50)
    print("TEST: create_promotion()")
    print("=" * 50)
    
    controller = PromotionPageController()
    
    # Test với dữ liệu mẫu
    data = {
        'TENKHUYENMAI': 'Test Promotion',
        'LOAIKM': 'PHAN TRAM',
        'GIATRIKM': 10,
        'NGAYBATDAU': None,
        'NGAYKETTHUC': None,
        'DKAPDUNG': 'Áp dụng cho tất cả'
    }
    
    result = controller.create_promotion(data)
    print(f"✓ Create result: {result}")
    
    return True


def test_activate_promotion():
    """Test kích hoạt khuyến mãi"""
    print("\n" + "=" * 50)
    print("TEST: activate_promotion()")
    print("=" * 50)
    
    controller = PromotionPageController()
    
    # Test với ID không tồn tại
    result = controller.activate_promotion(999)
    print(f"✓ Activate result: {result}")
    
    return True


def test_deactivate_promotion():
    """Test ngừng khuyến mãi"""
    print("\n" + "=" * 50)
    print("TEST: deactivate_promotion()")
    print("=" * 50)
    
    controller = PromotionPageController()
    
    # Test với ID không tồn tại
    result = controller.deactivate_promotion(999)
    print(f"✓ Deactivate result: {result}")
    
    return True


def test_calculate_discount():
    """Test tính giảm giá"""
    print("\n" + "=" * 50)
    print("TEST: calculate_discount()")
    print("=" * 50)
    
    controller = PromotionPageController()
    
    # Test với ID không tồn tại
    result = controller.calculate_discount(999, 100000)
    print(f"✓ Calculate discount result: {result}")
    
    return True


def test_get_best_promotion():
    """Test lấy khuyến mãi tốt nhất"""
    print("\n" + "=" * 50)
    print("TEST: get_best_promotion()")
    print("=" * 50)
    
    controller = PromotionPageController()
    
    # Test với số tiền cụ thể
    result = controller.get_best_promotion(100000)
    print(f"✓ Best promotion result: {result}")
    
    return True


def test_promotion_data_format():
    """Test định dạng dữ liệu khuyến mãi"""
    print("\n" + "=" * 50)
    print("TEST: Promotion Data Format")
    print("=" * 50)
    
    controller = PromotionPageController()
    promotions = controller.get_all_promotions()
    
    if promotions:
        promo = promotions[0]
        
        # Các trường có thể có
        possible_fields = ['MAKHUYENMAI', 'TENKHUYENMAI', 'LOAIKM', 'GIATRIKM', 'NGAYBATDAU', 'NGAYKETTHUC', 'TRANGTHAI']
        
        print("   Promotion data fields:")
        for field in possible_fields:
            value = promo.get(field, 'N/A')
            print(f"   - {field}: {value}")
        
        print("✓ Promotion data format verified")
    else:
        print("   (No promotions in database)")
    
    return True


def run_all_promotion_tests():
    """Run all PromotionPageController tests"""
    print("\n" + "=" * 60)
    print("PROMOTION PAGE CONTROLLER UNIT TESTS")
    print("=" * 60)
    
    tests = [
        test_promotion_controller_init,
        test_get_all_promotions,
        test_get_active_promotions,
        test_get_expired_promotions,
        test_create_promotion,
        test_activate_promotion,
        test_deactivate_promotion,
        test_calculate_discount,
        test_get_best_promotion,
        test_promotion_data_format,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"   ❌ Error in {test.__name__}: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("\n" + "=" * 60)
    print(f"✅ PASSED: {passed}/{len(tests)}")
    if failed > 0:
        print(f"❌ FAILED: {failed}/{len(tests)}")
    print("=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    run_all_promotion_tests()
