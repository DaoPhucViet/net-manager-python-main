"""
cleanup_duplicate_sessions.py
Chạy script này để xóa các phiên trùng lặp trên cùng một máy trạm.

Cách chạy (từ thư mục gốc của project):
    python -m server.database.cleanup_duplicate_sessions

Hoặc:
    cd server/database
    python cleanup_duplicate_sessions.py
"""
import sys
from datetime import datetime

# Thêm đường dẫn gốc để import được server modules
sys.path.insert(0, ".")
sys.path.insert(0, "../..")  # nếu chạy từ server/database

import pyodbc
from server.config import server_config


def _build_conn_str() -> str:
    dsn = (server_config.db_dsn or "").strip()
    if dsn:
        return dsn
    return (
        f"DRIVER={{{server_config.DB_DRIVER}}};"
        f"SERVER={server_config.DB_SERVER};"
        f"DATABASE={server_config.DB_NAME};"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )


def get_connection():
    try:
        return pyodbc.connect(_build_conn_str(), timeout=10)
    except pyodbc.Error as exc:
        print(f"[LỖI] Không kết nối được database: {exc}")
        return None


def list_duplicate_sessions(conn: pyodbc.Connection):
    """Liệt kê các phiên trùng lặp: cùng MAMAY, cùng TRANGTHAI='ĐANG CHƠI'."""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT m.TENMAY, p.MAMAY, p.MAPHIEN, p.MAKHACHHANG,
               k.HOTEN AS TENKHACHHANG, p.THOIGIANBATDAU, p.TRANGTHAI
        FROM PHIENCHOI p
        INNER JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
        LEFT JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
        WHERE p.TRANGTHAI = N'ĐANG CHƠI'
          AND p.MAMAY IN (
              SELECT MAMAY
              FROM PHIENCHOI
              WHERE TRANGTHAI = N'ĐANG CHƠI'
              GROUP BY MAMAY
              HAVING COUNT(*) > 1
          )
        ORDER BY p.MAMAY, p.THOIGIANBATDAU ASC
    """)
    rows = cursor.fetchall()
    cursor.close()
    return rows


def fix_duplicate_sessions(conn: pyodbc.Connection):
    """
    Với mỗi máy có nhiều phiên ĐANG CHƠI:
      - Giữ lại phiên CŨ NHẤT (MAPHIEN nhỏ nhất)
      - Hủy các phiên còn lại (ĐÃ HỦY)
      - Cập nhật MAYTRAM.TRANGTHAI về TRỐNG nếu không còn phiên ĐANG CHƠI
    """
    cursor = conn.cursor()

    # Lấy danh sách máy có trùng lặp
    cursor.execute("""
        SELECT MAMAY
        FROM PHIENCHOI
        WHERE TRANGTHAI = N'ĐANG CHƠI'
        GROUP BY MAMAY
        HAVING COUNT(*) > 1
    """)
    duplicate_machines = [row[0] for row in cursor.fetchall()]

    if not duplicate_machines:
        print("[OK] Khong co may nao bi trung lap phiên.")
        cursor.close()
        return

    print(f"\n=== Tim thay {len(duplicate_machines)} máy bi trung lap phiên ===\n")

    total_cancelled = 0
    now = datetime.now()

    for mamay in duplicate_machines:
        # Lấy tất cả phiên ĐANG CHƠI trên máy này, sắp xếp theo thời gian
        cursor.execute("""
            SELECT p.MAPHIEN, p.THOIGIANBATDAU, p.MAKHACHHANG, m.TENMAY
            FROM PHIENCHOI p
            INNER JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
            WHERE p.MAMAY = ? AND p.TRANGTHAI = N'ĐANG CHƠI'
            ORDER BY p.THOIGIANBATDAU ASC
        """, (mamay,))
        sessions = cursor.fetchall()

        if not sessions:
            continue

        keep_id = sessions[0][0]          # Giữ phiên cũ nhất
        cancel_ids = [s[0] for s in sessions[1:]]  # Hủy các phiên còn lại
        tenmay = sessions[0][3]

        print(f"  Máy: {tenmay} (MAMAY={mamay})")
        print(f"    ✓ Giữ lại  phiên #{keep_id}")
        for cid in cancel_ids:
            print(f"    ✗ Hủy phiên  #{cid}")

        # Hủy các phiên trùng (giữ nguyên phiên cũ nhất)
        for cid in cancel_ids:
            cursor.execute("""
                UPDATE PHIENCHOI
                SET TRANGTHAI = N'ĐÃ HỦY',
                    THOIGIANKETTHUC = ?
                WHERE MAPHIEN = ?
            """, (now, cid))
            total_cancelled += 1

        # Kiểm tra còn phiên ĐANG CHƠI nào trên máy không
        cursor.execute("""
            SELECT COUNT(*)
            FROM PHIENCHOI
            WHERE MAMAY = ? AND TRANGTHAI = N'ĐANG CHƠI'
        """, (mamay,))
        remaining = cursor.fetchone()[0]

        if remaining == 0:
            cursor.execute("""
                UPDATE MAYTRAM
                SET TRANGTHAI = N'TRỐNG'
                WHERE MAMAY = ?
            """, (mamay,))
            print(f"    → Máy {tenmay} đã được đặt lại TRẠNG THÁI = TRỐNG")
        else:
            print(f"    → Máy {tenmay} vẫn còn {remaining} phiên ĐANG CHƠI (MAPHIEN={keep_id})")

        print()

    conn.commit()
    cursor.close()
    print(f"[XONG] Đã hủy {total_cancelled} phiên trùng lặp trên {len(duplicate_machines)} máy.")


def main():
    print("=== Cleanup: Xóa phiên trùng lặp trên cùng máy trạm ===\n")

    conn = get_connection()
    if not conn:
        sys.exit(1)

    try:
        # Bước 1: Liệt kê trước
        print("--- Các phiên bị trùng lặp ---")
        rows = list_duplicate_sessions(conn)
        if not rows:
            print("[OK] Khong co phiên trùng lặp nao.")
            return

        print(f"Tong so phiên trùng: {len(rows)}")
        for r in rows:
            print(f"  {r[0]} | MAPHIEN={r[2]} | {r[4]} | {r[5]}")

        # Bước 2: Xác nhận trước khi fix
        print("\n--- Bat dau xu ly ---\n")
        fix_duplicate_sessions(conn)

        # Bước 3: Kiểm tra lại
        print("--- Kiem tra lai sau khi fix ---")
        remaining = list_duplicate_sessions(conn)
        if not remaining:
            print("[OK] Da xoa het phiên trùng lặp!")
        else:
            print(f"[CANH BAO] Van con {len(remaining)} phiên trùng:")
            for r in remaining:
                print(f"  {r[0]} | MAPHIEN={r[2]}")

    finally:
        conn.close()


if __name__ == "__main__":
    main()
