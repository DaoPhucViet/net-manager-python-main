"""
Test All - Chạy tất cả tests
"""
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_connection import *
from tests.test_models import *
from tests.test_base_repository import *
from tests.test_customer_repository import *
from tests.test_computer_repository import *
from tests.test_session_repository import *
from tests.test_invoice_repository import *

# Import controller tests
from tests.test_chat_controller import run_all_chat_tests
from tests.test_game_page_controller import run_all_game_tests
from tests.test_promotion_page_controller import run_all_promotion_tests
from tests.test_server_controller import run_all_server_controller_tests


def run_all_tests():
    """Run all unit tests"""
    print("\n" + "=" * 60)
    print("GAME STORE MANAGER - ALL UNIT TESTS")
    print("=" * 60)
    
    all_passed = True
    
    # ==================== DATABASE & MODELS ====================
    
    # Test 1: Connection
    print("\n" + "-" * 60)
    print("📋 Test 1: Database Connection")
    print("-" * 60)
    try:
        test_connection()
        print("   ✅ Connection test passed")
    except Exception as e:
        print(f"   ❌ Connection test failed: {e}")
        all_passed = False
    
    # Test 2: Models
    print("\n" + "-" * 60)
    print("📋 Test 2: Shared Models")
    print("-" * 60)
    try:
        test_customer_model()
        test_computer_model()
        test_session_model()
        test_price_model()
        test_helpers()
        print("   ✅ Models tests passed")
    except Exception as e:
        print(f"   ❌ Models tests failed: {e}")
        all_passed = False
    
    # ==================== REPOSITORIES ====================
    
    # Test 3: Base Repository
    print("\n" + "-" * 60)
    print("📋 Test 3: Base Repository")
    print("-" * 60)
    try:
        test_base_repository()
        test_query_methods()
        print("   ✅ Base repository tests passed")
    except Exception as e:
        print(f"   ❌ Base repository tests failed: {e}")
        all_passed = False
    
    # Test 4: Customer Repository
    print("\n" + "-" * 60)
    print("📋 Test 4: Customer Repository")
    print("-" * 60)
    try:
        test_get_all_customers()
        test_get_active_customers()
        test_get_by_id()
        test_authenticate()
        test_get_top_customers()
        test_search()
        print("   ✅ Customer repository tests passed")
    except Exception as e:
        print(f"   ❌ Customer repository tests failed: {e}")
        all_passed = False
    
    # Test 5: Computer Repository
    print("\n" + "-" * 60)
    print("📋 Test 5: Computer Repository")
    print("-" * 60)
    try:
        test_get_all_computers()
        test_get_available_computers()
        test_get_by_status()
        test_get_status_summary()
        test_get_type_summary()
        test_get_top_computers()
        print("   ✅ Computer repository tests passed")
    except Exception as e:
        print(f"   ❌ Computer repository tests failed: {e}")
        all_passed = False
    
    # Test 6: Session Repository
    print("\n" + "-" * 60)
    print("📋 Test 6: Session Repository")
    print("-" * 60)
    try:
        test_get_all_sessions()
        test_get_active_sessions()
        test_count_active()
        test_get_statistics()
        print("   ✅ Session repository tests passed")
    except Exception as e:
        print(f"   ❌ Session repository tests failed: {e}")
        all_passed = False
    
    # Test 7: Invoice Repository
    print("\n" + "-" * 60)
    print("📋 Test 7: Invoice Repository")
    print("-" * 60)
    try:
        test_get_all_invoices()
        test_get_revenue_by_date()
        test_get_daily_revenue()
        test_get_monthly_revenue()
        print("   ✅ Invoice repository tests passed")
    except Exception as e:
        print(f"   ❌ Invoice repository tests failed: {e}")
        all_passed = False
    
    # ==================== CONTROLLERS ====================
    
    # Test 8: Chat Controller
    print("\n" + "-" * 60)
    print("📋 Test 8: Chat Controller")
    print("-" * 60)
    try:
        if not run_all_chat_tests():
            all_passed = False
        else:
            print("   ✅ Chat controller tests passed")
    except Exception as e:
        print(f"   ❌ Chat controller tests failed: {e}")
        all_passed = False
    
    # Test 9: Game Page Controller
    print("\n" + "-" * 60)
    print("📋 Test 9: Game Page Controller")
    print("-" * 60)
    try:
        if not run_all_game_tests():
            all_passed = False
        else:
            print("   ✅ Game page controller tests passed")
    except Exception as e:
        print(f"   ❌ Game page controller tests failed: {e}")
        all_passed = False
    
    # Test 10: Promotion Page Controller
    print("\n" + "-" * 60)
    print("📋 Test 10: Promotion Page Controller")
    print("-" * 60)
    try:
        if not run_all_promotion_tests():
            all_passed = False
        else:
            print("   ✅ Promotion page controller tests passed")
    except Exception as e:
        print(f"   ❌ Promotion page controller tests failed: {e}")
        all_passed = False
    
    # Test 11: Server Controller
    print("\n" + "-" * 60)
    print("📋 Test 11: Server Controller")
    print("-" * 60)
    try:
        if not run_all_server_controller_tests():
            all_passed = False
        else:
            print("   ✅ Server controller tests passed")
    except Exception as e:
        print(f"   ❌ Server controller tests failed: {e}")
        all_passed = False
    
    # ==================== SUMMARY ====================
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✅ ALL TESTS COMPLETED SUCCESSFULLY")
    else:
        print("⚠️  SOME TESTS HAD ERRORS")
    print("=" * 60)
    
    return all_passed


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
