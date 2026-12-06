"""
Add test workstations for testing client connection.
"""
import sys
sys.path.insert(0, ".")

from server.app.repositories.computer_repository import ComputerRepository

def add_test_workstations():
    repo = ComputerRepository()
    
    # Check existing machines
    existing = repo.get_all()
    print(f"Current machines: {len(existing)}")
    
    # Test machines to add
    test_machines = [
        ("PC-01", "THƯỜNG", "192.168.1.101", "Máy 1"),
        ("PC-02", "THƯỜNG", "192.168.1.102", "Máy 2"),
        ("PC-03", "THƯỜNG", "192.168.1.103", "Máy 3"),
        ("PC-04", "THƯỜNG", "192.168.1.104", "Máy 4"),
        ("PC-05", "VIP", "192.168.1.105", "Máy VIP 1"),
        ("PC-06", "VIP", "192.168.1.106", "Máy VIP 2"),
        ("PC-07", "THƯỜNG", "192.168.1.107", "Máy 7"),
        ("PC-08", "THƯỜNG", "192.168.1.108", "Máy 8"),
    ]
    
    # Add machines
    for tenmay, loaimay, vitri, ghichu in test_machines:
        # Check if exists
        existing_names = [w.get('TENMAY') for w in existing]
        if tenmay in existing_names:
            print(f"  ⏭️  {tenmay} đã tồn tại, bỏ qua")
            continue
            
        result = repo.create(tenmay=tenmay, loaimay=loaimay, vitri=vitri, ghichu=ghichu)
        if result:
            print(f"  ✅ Đã thêm: {tenmay} ({loaimay}) - {vitri}")
        else:
            print(f"  ❌ Lỗi khi thêm: {tenmay}")
    
    # Show final count
    final = repo.get_all()
    print(f"\nTổng số máy hiện tại: {len(final)}")
    
    # Show summary
    summary = repo.get_status_summary()
    print(f"  - Trống: {summary.get('TRỐNG', 0)}")
    print(f"  - Đang sử dụng: {summary.get('ĐANG SỬ DỤNG', 0)}")
    print(f"  - Bảo trì: {summary.get('BẢO TRÌ', 0)}")
    print(f"  - Khóa: {summary.get('KHÓA', 0)}")

if __name__ == "__main__":
    add_test_workstations()
