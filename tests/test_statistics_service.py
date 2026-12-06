"""
Unit Tests cho StatisticsService
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.services import StatisticsService


def test_get_dashboard():
    """Test lấy dashboard"""
    print("Testing get_dashboard...")
    service = StatisticsService()
    
    result = service.get_dashboard()
    print(f"Result status: {result['status']}")
    assert result['status'] == 'success'
    
    data = result.get('data', {})
    print(f"Computers: {data.get('computers')}")
    print(f"Active sessions: {data.get('active_sessions')}")
    print(f"Pending orders: {data.get('pending_orders')}")
    
    print("✓ Get dashboard test completed")


def test_get_daily_revenue():
    """Test lấy doanh thu theo ngày"""
    print("\nTesting get_daily_revenue...")
    service = StatisticsService()
    
    # Test với số ngày hợp lệ
    result = service.get_daily_revenue(days=7)
    print(f"Result: {result}")
    assert result['status'] == 'success'
    
    # Test với số ngày không hợp lệ
    result = service.get_daily_revenue(days=0)
    print(f"Result (invalid days): {result}")
    assert result['status'] == 'error'
    
    print("✓ Get daily revenue test completed")


def test_get_monthly_revenue():
    """Test lấy doanh thu theo tháng"""
    print("\nTesting get_monthly_revenue...")
    service = StatisticsService()
    
    result = service.get_monthly_revenue(months=12)
    print(f"Result: {result}")
    assert result['status'] == 'success'
    
    print("✓ Get monthly revenue test completed")


def test_get_computer_usage():
    """Test thống kê sử dụng máy"""
    print("\nTesting get_computer_usage...")
    service = StatisticsService()
    
    result = service.get_computer_usage()
    print(f"Result: {result}")
    assert result['status'] == 'success'
    print(f"Computer count: {len(result.get('data', []))}")
    
    print("✓ Get computer usage test completed")


def test_get_top_customers():
    """Test top khách hàng"""
    print("\nTesting get_top_customers...")
    service = StatisticsService()
    
    result = service.get_top_customers(limit=10)
    print(f"Result: {result}")
    assert result['status'] == 'success'
    
    print("✓ Get top customers test completed")


def test_get_service_stats():
    """Test thống kê dịch vụ"""
    print("\nTesting get_service_stats...")
    service = StatisticsService()
    
    result = service.get_service_stats()
    print(f"Result: {result}")
    assert result['status'] == 'success'
    
    data = result.get('data', {})
    print(f"Service count: {len(data.get('services', []))}")
    print(f"Total revenue: {data.get('summary', {}).get('total_revenue')}")
    
    print("✓ Get service stats test completed")


def test_get_summary_report():
    """Test báo cáo tổng hợp"""
    print("\nTesting get_summary_report...")
    service = StatisticsService()
    
    result = service.get_summary_report()
    print(f"Result: {result}")
    assert result['status'] == 'success'
    
    data = result.get('data', {})
    print(f"Period: {data.get('period')}")
    print(f"Revenue: {data.get('revenue')}")
    
    print("✓ Get summary report test completed")


def test_invalid_date_range():
    """Test với ngày không hợp lệ"""
    print("\nTesting invalid date range...")
    service = StatisticsService()
    
    result = service.get_revenue_by_date_range(start_date=None, end_date=None)
    print(f"Result: {result}")
    assert result['status'] == 'error'
    
    print("✓ Invalid date range test passed")


if __name__ == "__main__":
    print("=" * 50)
    print("StatisticsService Unit Tests")
    print("=" * 50)
    
    try:
        test_get_dashboard()
        test_get_daily_revenue()
        test_get_monthly_revenue()
        test_get_computer_usage()
        test_get_top_customers()
        test_get_service_stats()
        test_get_summary_report()
        test_invalid_date_range()
        
        print("\n" + "=" * 50)
        print("All tests completed!")
        print("=" * 50)
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
