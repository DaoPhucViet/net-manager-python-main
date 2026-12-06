"""
Run All Tests - Chạy tất cả unit tests
"""
import subprocess
import sys
import os

def run_test(test_file):
    """Chạy một file test"""
    print(f"\n{'='*60}")
    print(f"Running: {test_file}")
    print('='*60)
    
    result = subprocess.run(
        [sys.executable, test_file],
        capture_output=False
    )
    return result.returncode == 0

def main():
    """Chạy tất cả tests"""
    print("="*60)
    print("RUNNING ALL UNIT TESTS")
    print("="*60)
    
    tests_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(tests_dir)
    
    test_files = [
        'test_auth_service.py',
        'test_computer_service.py',
        'test_customer_service.py',
        'test_session_service.py',
        'test_billing_service.py',
        'test_service_order_service.py',
        'test_promotion_service.py',
        'test_statistics_service.py',
    ]
    
    results = {}
    
    for test_file in test_files:
        test_path = os.path.join(tests_dir, test_file)
        success = run_test(test_path)
        results[test_file] = success
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    passed = sum(1 for v in results.values() if v)
    failed = sum(1 for v in results.values() if not v)
    
    for test_file, success in results.items():
        status = "✓ PASSED" if success else "✗ FAILED"
        print(f"{status}: {test_file}")
    
    print("\n" + "="*60)
    print(f"Total: {len(results)} | Passed: {passed} | Failed: {failed}")
    print("="*60)
    
    return failed == 0

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
