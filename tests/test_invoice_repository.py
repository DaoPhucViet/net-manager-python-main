"""
Test Invoice Repository - Unit test cho InvoiceRepository
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.repositories.invoice_repository import InvoiceRepository


def test_get_all_invoices():
    """Test lấy tất cả hóa đơn"""
    print("\n" + "=" * 50)
    print("TEST: get_all_invoices()")
    print("=" * 50)
    
    repo = InvoiceRepository()
    
    print("\n📋 Fetching all invoices...")
    invoices = repo.get_all()
    
    print(f"   ✅ Found {len(invoices)} invoices")
    
    if invoices:
        print("\n   📝 Sample invoice:")
        inv = invoices[0]
        print(f"      Invoice ID: {inv.get('MAHOADON', 'N/A')}")
        print(f"      Customer: {inv.get('TENKHACHHANG', 'N/A')}")
        print(f"      Total: {inv.get('TONGTHANHTOAN', 0):,.0f}đ")
        print(f"      Status: {inv.get('TRANGTHAI', 'N/A')}")
    
    repo.close()
    return True


def test_get_revenue_by_date():
    """Test lấy doanh thu theo ngày"""
    print("\n" + "=" * 50)
    print("TEST: get_revenue_by_date()")
    print("=" * 50)
    
    repo = InvoiceRepository()
    
    from datetime import date
    today = date.today().isoformat()
    
    print(f"\n📋 Fetching revenue for today ({today})...")
    revenue = repo.get_revenue_by_date(today)
    
    print(f"   ✅ Revenue data:")
    print(f"      Total invoices: {revenue.get('SOHOADON', 0)}")
    print(f"      Time charge: {revenue.get('TONGTIENGIO', 0):,.0f}đ")
    print(f"      Service charge: {revenue.get('TONGTIENDICHVU', 0):,.0f}đ")
    print(f"      Discount: {revenue.get('TONGGIAMGIA', 0):,.0f}đ")
    print(f"      Total revenue: {revenue.get('TONGDOANHTHU', 0):,.0f}đ")
    
    repo.close()
    return True


def test_get_daily_revenue():
    """Test lấy doanh thu hàng ngày"""
    print("\n" + "=" * 50)
    print("TEST: get_daily_revenue()")
    print("=" * 50)
    
    repo = InvoiceRepository()
    
    print("\n📋 Fetching daily revenue for last 7 days...")
    daily = repo.get_daily_revenue(days=7)
    
    print(f"   ✅ Found {len(daily)} days with revenue")
    
    if daily:
        print("\n   📝 Daily revenue:")
        for d in daily[:7]:
            ngay = d.get('NGAY', 'N/A')
            sohoadon = d.get('SOHOADON', 0)
            doanhthu = d.get('DOANHTHU', 0)
            print(f"      {ngay}: {sohoadon} invoices - {doanhthu:,.0f}đ")
    
    repo.close()
    return True


def test_get_monthly_revenue():
    """Test lấy doanh thu hàng tháng"""
    print("\n" + "=" * 50)
    print("TEST: get_monthly_revenue()")
    print("=" * 50)
    
    repo = InvoiceRepository()
    
    print("\n📋 Fetching monthly revenue for last 12 months...")
    monthly = repo.get_monthly_revenue(months=12)
    
    print(f"   ✅ Found {len(monthly)} months with revenue")
    
    if monthly:
        print("\n   📝 Monthly revenue:")
        for m in monthly[:6]:
            nam = m.get('NAM', 'N/A')
            thang = m.get('THANG', 'N/A')
            doanhthu = m.get('DOANHTHU', 0)
            print(f"      {thang}/{nam}: {doanhthu:,.0f}đ")
    
    repo.close()
    return True


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🧪 INVOICE REPOSITORY UNIT TESTS")
    print("=" * 60)
    
    all_passed = True
    
    try:
        if not test_get_all_invoices():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_revenue_by_date():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_daily_revenue():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_monthly_revenue():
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
