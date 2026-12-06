"""
Test Session Repository - Unit test cho SessionRepository
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.repositories.session_repository import SessionRepository


def test_get_all_sessions():
    """Test lấy tất cả phiên chơi"""
    print("\n" + "=" * 50)
    print("TEST: get_all_sessions()")
    print("=" * 50)
    
    repo = SessionRepository()
    
    print("\n📋 Fetching all sessions...")
    sessions = repo.get_all()
    
    print(f"   ✅ Found {len(sessions)} sessions")
    
    if sessions:
        print("\n   📝 Sample session:")
        s = sessions[0]
        print(f"      Session ID: {s.get('MAPHIEN', 'N/A')}")
        print(f"      Computer: {s.get('TENMAY', 'N/A')}")
        print(f"      Status: {s.get('TRANGTHAI', 'N/A')}")
        print(f"      Total: {s.get('THANHTIEN', 0):,.0f}đ")
    
    repo.close()
    return True


def test_get_active_sessions():
    """Test lấy các phiên đang chơi"""
    print("\n" + "=" * 50)
    print("TEST: get_active_sessions()")
    print("=" * 50)
    
    repo = SessionRepository()
    
    print("\n📋 Fetching active sessions...")
    sessions = repo.get_active_sessions()
    
    print(f"   ✅ Found {len(sessions)} active sessions")
    
    if sessions:
        print("\n   📝 Active sessions:")
        for s in sessions[:5]:
            name = s.get('TENKHACHHANG', 'N/A')
            computer = s.get('TENMAY', 'N/A')
            print(f"      - {name} đang chơi {computer}")
    
    repo.close()
    return True


def test_count_active():
    """Test đếm phiên đang chơi"""
    print("\n" + "=" * 50)
    print("TEST: count_active()")
    print("=" * 50)
    
    repo = SessionRepository()
    
    print("\n📋 Counting active sessions...")
    count = repo.count_active()
    
    print(f"   ✅ Active session count: {count}")
    
    repo.close()
    return True


def test_get_statistics():
    """Test lấy thống kê phiên"""
    print("\n" + "=" * 50)
    print("TEST: get_statistics()")
    print("=" * 50)
    
    repo = SessionRepository()
    
    print("\n📋 Fetching session statistics...")
    stats = repo.get_statistics()
    
    print(f"   ✅ Statistics:")
    print(f"      Total sessions: {stats.get('TONGPHIEN', 0)}")
    print(f"      Total time (min): {stats.get('TONGTHOIGIAN', 0) or 0}")
    print(f"      Total revenue: {(stats.get('TONGDOANHTHU', 0) or 0):,.0f}đ")
    print(f"      Avg time (min): {stats.get('TBTHOIGIAN', 0) or 0:.1f}")
    print(f"      Avg revenue: {(stats.get('TBDOANHTHU', 0) or 0):,.0f}đ")
    
    repo.close()
    return True


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🧪 SESSION REPOSITORY UNIT TESTS")
    print("=" * 60)
    
    all_passed = True
    
    try:
        if not test_get_all_sessions():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_active_sessions():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_count_active():
            all_passed = False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        all_passed = False
    
    try:
        if not test_get_statistics():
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
