"""
Helpers - Các hàm tiện ích dùng chung
"""
import uuid
import hashlib
import re
from datetime import datetime, date, timezone, timedelta
from typing import Optional


def to_vietnam_time(dt: Optional[datetime]) -> Optional[datetime]:
    """
    Chuyển đổi một datetime (naive hoặc aware) sang múi giờ Việt Nam (UTC+7)
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        # Nếu naive, giả định là giờ UTC từ database gửi về
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone(timedelta(hours=7)))



def format_currency(amount: float, symbol: str = "₫") -> str:
    """
    Format số tiền thành chuỗi VNĐ
    Ví dụ: 50000 -> "50.000₫"
    """
    if amount is None:
        return f"0{symbol}"
    
    # Định dạng số với dấu chấm phân cách
    formatted = "{:,.0f}".format(amount).replace(",", ".")
    return f"{formatted}{symbol}"


def format_datetime(dt: Optional[datetime], format_str: str = "%d/%m/%Y %H:%M:%S") -> str:
    """
    Format datetime thành chuỗi
    Ví dụ: 2024-01-01 12:30:00 -> "01/01/2024 12:30:00"
    """
    if dt is None:
        return ""
    return dt.strftime(format_str)


def format_date(dt: Optional[datetime]) -> str:
    """Format date thành chuỗi dd/mm/yyyy"""
    if dt is None:
        return ""
    return dt.strftime("%d/%m/%Y")


def format_time(dt: Optional[datetime]) -> str:
    """Format time thành chuỗi HH:mm:ss"""
    if dt is None:
        return ""
    return dt.strftime("%H:%M:%S")


def format_duration(minutes: int) -> str:
    """
    Format số phút thành chuỗi thời gian
    Ví dụ: 90 -> "1 giờ 30 phút"
           65 -> "1 giờ 5 phút"
    """
    if minutes <= 0:
        return "0 phút"
    
    hours = minutes // 60
    mins = minutes % 60
    
    parts = []
    if hours > 0:
        parts.append(f"{hours} giờ")
    if mins > 0 or hours == 0:
        parts.append(f"{mins} phút")
    
    return " ".join(parts)


def format_duration_hms(seconds: int) -> str:
    """
    Format số giây thành HH:MM:SS
    Ví dụ: 3661 -> "01:01:01"
    """
    if seconds < 0:
        seconds = 0
    
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def is_weekend(dt: Optional[datetime] = None) -> bool:
    """Kiểm tra ngày có phải cuối tuần không (thứ 7, CN)"""
    if dt is None:
        dt = datetime.now()
    
    # weekday(): Monday=0, Sunday=6
    return dt.weekday() >= 5


def get_day_type(dt: Optional[datetime] = None) -> str:
    """
    Lấy loại ngày
    Trả về: "CUỐI TUẦN" hoặc "NGÀY THƯỜNG"
    """
    return "CUỐI TUẦN" if is_weekend(dt) else "NGÀY THƯỜNG"


def generate_uuid() -> str:
    """Tạo UUID string"""
    return str(uuid.uuid4())


def validate_phone(phone: str) -> bool:
    """
    Kiểm tra số điện thoại hợp lệ (Việt Nam)
    Các format hợp lệ: 0912345678, 09.123.456.78, +84912345678
    """
    if not phone:
        return False
    
    # Remove spaces, dots, dashes
    cleaned = re.sub(r'[\s.\-]', '', phone)
    
    # Check if starts with 0 or +84
    if cleaned.startswith('+84'):
        cleaned = '0' + cleaned[3:]
    
    if not cleaned.startswith('0'):
        return False
    
    # Check length (10 or 11 digits)
    if len(cleaned) not in (10, 11):
        return False
    
    # Check if all digits
    if not cleaned.isdigit():
        return False
    
    return True


def validate_username(username: str) -> bool:
    """
    Kiểm tra username hợp lệ
    - Từ 3-50 ký tự
    - Chỉ chứa chữ cái, số, dấu gạch dưới
    """
    if not username or len(username) < 3 or len(username) > 50:
        return False
    
    pattern = r'^[a-zA-Z0-9_]+$'
    return bool(re.match(pattern, username))


def validate_password(password: str) -> tuple:
    """
    Kiểm tra password hợp lệ
    Trả về: (is_valid, error_message)
    """
    if not password:
        return False, "Mật khẩu không được để trống"
    
    if len(password) < 1:
        return False, "Mật khẩu phải có ít nhất 1 ký tự"
    
    if len(password) > 50:
        return False, "Mật khẩu không được quá 50 ký tự"
    
    return True, ""


def hash_password(password: str) -> str:
    """
    Hash password sử dụng SHA-256
    NOTE: Trong production nên sử dụng bcrypt hoặc argon2
    """
    return hashlib.sha256(password.encode()).hexdigest()


def verify_password(password: str, hashed: str) -> bool:
    """Kiểm tra password có khớp với hash không"""
    return hash_password(password) == hashed


def get_time_range_key(start_time: datetime, end_time: datetime = None) -> str:
    """
    Tạo key cho time range (để cache hoặc grouping)
    Format: "HH:MM-HH:MM"
    """
    if end_time is None:
        end_time = datetime.now()
    
    return f"{start_time.strftime('%H:%M')}-{end_time.strftime('%H:%M')}"


def calculate_minutes_between(start: datetime, end: datetime = None) -> int:
    """Tính số phút giữa 2 thời điểm"""
    if end is None:
        end = datetime.now()
    
    delta = end - start
    return int(delta.total_seconds() // 60)


def round_up_to_quarter(minutes: int) -> int:
    """
    Làm tròn số phút lên quarter gần nhất (15 phút)
    Ví dụ: 7 -> 15, 17 -> 30, 32 -> 45
    """
    if minutes <= 0:
        return 0
    return ((minutes + 14) // 15) * 15


def get_current_time_str() -> str:
    """Lấy thời gian hiện tại dạng string"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def parse_date(date_str: str, format_str: str = "%d/%m/%Y") -> Optional[datetime]:
    """Parse date string thành datetime"""
    try:
        return datetime.strptime(date_str, format_str)
    except (ValueError, TypeError):
        return None
