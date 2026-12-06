"""
Test Base Repository - Unit test cho BaseRepository
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.repositories.base_repository import BaseRepository
from server.database.db import get_connection


def test_connection():
    """Test kết nối database"""
    print("=" * 50)
    print("TEST: Database Connection")
    print("=" * 50)
    
    conn = get_connection()
    
    if conn:
        print("✅ Database connected successfully")
        conn.close()
        return True
    else:
        print("❌ Database connection failed")
        return False


def test_base_repository():
    """Test BaseRepository"""
    print("\n" + "=" * 50)
    print("TEST: BaseRepository")
    print("=" * 50)
    
    repo = BaseRepository()
    repo.table_name = "KHACHHANG"
    repo.primary_key = "MAKHACHHANG"
    
    # Test get_all
    print("\n📋 Testing get_all()...")
    results = repo.get_all()
    print(f"   Found {len(results)} records")
    if results:
        print(f"   Sample: {results[0]}")
    
    # Test count
    print("\n📋 Testing count()...")
    count = repo.count()
    print(f"   Total records: {count}")
    
    repo.close()
    return True


def test_query_methods():
    """Test các phương thức truy vấn"""
    print("\n" + "=" * 50)
    print("TEST: Query Methods")
    print("=" * 50)
    
    repo = BaseRepository()
    repo.table_name = "KHACHHANG"
    repo.primary_key = "MAKHACHHANG"
    
    # Test _execute_scalar
    print("\n📋 Testing _execute_scalar()...")
    result = repo._execute_scalar("SELECT COUNT(*) FROM KHACHHANG")
    print(f"   Count result: {result}")
    
    # Test _execute_query
    print("\n📋 Testing _execute_query()...")
    results = repo._execute_query("SELECT TOP 3 * FROM KHACHHANG")
    print(f"   Found {len(results)} records")
    
    repo.close()
    return True


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🧪 BASE REPOSITORY UNIT TESTS")
    print("=" * 60)
    
    all_passed = True
    
    if not test_connection():
        all_passed = False
    
    if not test_base_repository():
        all_passed = False
    
    if not test_query_methods():
        all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✅ ALL TESTS PASSED")
    else:
        print("❌ SOME TESTS FAILED")
    print("=" * 60)
