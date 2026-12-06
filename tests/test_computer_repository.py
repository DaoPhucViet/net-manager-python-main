"""
Test Computer Repository - Unit test cho ComputerRepository
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.repositories.computer_repository import ComputerRepository


def test_get_all_computers():
    """Test lấy tất cả máy trạm"""
    print("\n" + "=" * 50)
    print("TEST: get_all_computers()")
    print("=" * 50)
    
    repo = ComputerRepository()
    
    print("\n📋 Fetching all computers...")
    computers = repo.get_all()
    
    print(f"   ✅ Found {len(computers)} computers")
    
    if computers:
        print("\n   📝 Sample computers:")
        for c in computers[:3]:
            print(f"      - {c.get('TENMAY', 'N/A')} ({c.get('LOAIMAY', 'N/A')}) - {c.get('TRANGTHAI', 'N/A')}")
    
    repo.close()
    return True


def test_get_available_computers():
    """Test lấy máy trống"""
    print("\n" + "=" * 50)
    print("TEST: get_available_computers()")
    print("=" * 50)
    
    repo = ComputerRepository()
    
    print("\n📋 Fetching available computers...")
    computers = repo.get_available()
    
    print(f"   ✅ Found {len(computers)} available computers")
    
    repo.close()
    return True


def test_get_by_status():
    """Test lấy máy theo trạng thái"""
    print("\n" + "=" * 50)
    print("TEST: get_by_status()")
    print("=" * 50)
    
    repo = ComputerRepository()
    
    print("\n📋 Fetching computers by status 'TRỐNG'...")
    computers = repo.get_by_status("TRỐNG")
    print(f"   ✅ Found {len(computers)} computers with status 'TRỐNG'")
    
    print("\n📋 Fetching computers by status 'ĐANG SỬ DỤNG'...")
    computers = repo.get_by_status("ĐANG SỬ DỤNG")
    print(f"   ✅ Found {len(computers)} computers with status 'ĐANG SỬ DỤNG'")
    
    repo.close()
    return True


def test_get_status_summary():
    """Test lấy tổng hợp trạng thái"""
    print("\n" + "=" * 50)
    print("TEST: get_status_summary()")
    print("=" * 50)
    
    repo = ComputerRepository()
    
    print("\n📋 Fetching status summary...")
    summary = repo.get_status_summary()
    
    print(f"   ✅ Status summary:")
    for status, count in summary.items():
        print(f"      {status}: {count}")
    
    repo.close()
    return True


def test_get_type_summary():
    """Test lấy tổng hợp theo loại"""
    print("\n" + "=" * 50)
    print("TEST: get_type_summary()")
    print("=" * 50)
    
    repo = ComputerRepository()
    
    print("\n📋 Fetching type summary...")
    summary = repo.get_type_summary()
    
    print(f"   ✅ Type summary:")
    for type_name, count in summary.items():
        print(f"      {type_name}: {count}")
    
    repo.close()
    return True


def test_get_top_computers():
    """Test lấy top máy"""
    print("\n" + "=" * 50)
    print("TEST: get_top_computers()")
    print("=" * 50)
    
    repo = ComputerRepository()
    
    print("\n📋 Fetching top 5 computers by usage...")
    top = repo.get_top_computers(limit=5)
    
    print(f"   ✅ Found {len(top)} computers")
    
    if top:
        print("\n   📝 Top computers:")
        for i, c in enumerate(top[:5], 1):
            name = c.get('TENMAY', 'N/A')
            usage = c.get('TONGDOANHTHU', 0)
            print(f"      {i}. {name} - {usage:,.0f}đ")
    
    repo.close()
    return True


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🧪 COMPUTER REPOSITORY UNIT TESTS")
    print("=" * 60)
    
    all_passed = True
    
    try:
        if not test_get_all_computers():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_available_computers():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_by_status():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_status_summary():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_type_summary():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_top_computers():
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
