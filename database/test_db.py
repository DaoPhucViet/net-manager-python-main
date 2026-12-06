"""
Test Database Connection
Chạy: python -m server.database.test_db
"""
import sys
sys.path.insert(0, ".")

from server.database import test_connection

if __name__ == "__main__":
    print("=" * 50)
    print("🔍 Testing Database Connection")
    print("=" * 50)
    
    success = test_connection()
    
    print("=" * 50)
    if success:
        print("✅ Kết nối Database THÀNH CÔNG!")
    else:
        print("❌ Kết nối Database THẤT BẠI!")
    print("=" * 50)
