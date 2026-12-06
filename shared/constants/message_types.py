"""
Message Types - Enum cho các loại message giao tiếp giữa Client và Server
"""


class MessageType:
    """Loại message trong giao thức socket"""
    
    # ========== Authentication ==========
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    REGISTER = "REGISTER"
    CHANGE_PASSWORD = "CHANGE_PASSWORD"
    
    # ========== Customer ==========
    GET_CUSTOMER = "GET_CUSTOMER"
    GET_CUSTOMER_BALANCE = "GET_CUSTOMER_BALANCE"
    RECHARGE = "RECHARGE"
    UPDATE_CUSTOMER = "UPDATE_CUSTOMER"
    GET_ALL_CUSTOMERS = "GET_ALL_CUSTOMERS"
    
    # ========== Computer ==========
    GET_COMPUTERS = "GET_COMPUTERS"
    GET_COMPUTER = "GET_COMPUTER"
    UPDATE_COMPUTER_STATUS = "UPDATE_COMPUTER_STATUS"
    LOCK_COMPUTER = "LOCK_COMPUTER"
    UNLOCK_COMPUTER = "UNLOCK_COMPUTER"
    
    # ========== Session ==========
    START_SESSION = "START_SESSION"
    END_SESSION = "END_SESSION"
    GET_SESSION = "GET_SESSION"
    GET_ACTIVE_SESSION = "GET_ACTIVE_SESSION"
    GET_SESSION_BY_COMPUTER = "GET_SESSION_BY_COMPUTER"
    GET_SESSIONS_BY_CUSTOMER = "GET_SESSIONS_BY_CUSTOMER"
    
    # ========== Invoice ==========
    CREATE_INVOICE = "CREATE_INVOICE"
    GET_INVOICE = "GET_INVOICE"
    GET_INVOICES = "GET_INVOICES"
    GET_INVOICES_BY_CUSTOMER = "GET_INVOICES_BY_CUSTOMER"
    GET_INVOICES_BY_DATE = "GET_INVOICES_BY_DATE"
    PAY_INVOICE = "PAY_INVOICE"
    CANCEL_INVOICE = "CANCEL_INVOICE"
    
    # ========== Service ==========
    GET_SERVICES = "GET_SERVICES"
    GET_SERVICE = "GET_SERVICE"
    CREATE_ORDER = "CREATE_ORDER"
    GET_ORDERS = "GET_ORDERS"
    GET_ORDER = "GET_ORDER"
    UPDATE_ORDER_STATUS = "UPDATE_ORDER_STATUS"
    
    # ========== Game ==========
    GET_GAMES = "GET_GAMES"
    GET_GAME = "GET_GAME"
    GET_COMPUTER_GAMES = "GET_COMPUTER_GAMES"
    ADD_GAME_TO_COMPUTER = "ADD_GAME_TO_COMPUTER"
    REMOVE_GAME_FROM_COMPUTER = "REMOVE_GAME_FROM_COMPUTER"
    
    # ========== Price ==========
    GET_PRICES = "GET_PRICES"
    GET_PRICE = "GET_PRICE"
    GET_PRICE_BY_TYPE = "GET_PRICE_BY_TYPE"
    
    # ========== Promotion ==========
    GET_PROMOTIONS = "GET_PROMOTIONS"
    GET_ACTIVE_PROMOTIONS = "GET_ACTIVE_PROMOTIONS"
    GET_PROMOTION = "GET_PROMOTION"
    
    # ========== Statistics ==========
    GET_DAILY_REVENUE = "GET_DAILY_REVENUE"
    GET_MONTHLY_REVENUE = "GET_MONTHLY_REVENUE"
    GET_TOP_CUSTOMERS = "GET_TOP_CUSTOMERS"
    GET_TOP_COMPUTERS = "GET_TOP_COMPUTERS"
    GET_STATISTICS = "GET_STATISTICS"
    
    # ========== System ==========
    PING = "PING"
    PONG = "PONG"
    GET_SYSTEM_STATUS = "GET_SYSTEM_STATUS"
    ERROR = "ERROR"
    SUCCESS = "SUCCESS"


class CustomerStatus:
    """Trạng thái khách hàng"""
    ACTIVE = "HOẠT ĐỘNG"
    LOCKED = "KHÓA"


class CustomerType:
    """Loại khách hàng"""
    NORMAL = "THƯỜNG"
    MEMBER = "THÀNH VIÊN"
    VIP = "VIP"


class ComputerStatus:
    """Trạng thái máy trạm"""
    EMPTY = "TRỐNG"
    IN_USE = "ĐANG SỬ DỤNG"
    MAINTENANCE = "BẢO TRÌ"
    LOCKED = "KHÓA"


class ComputerType:
    """Loại máy trạm"""
    NORMAL = "THƯỜNG"
    VIP = "VIP"


class SessionStatus:
    """Trạng thái phiên chơi"""
    PLAYING = "ĐANG CHƠI"
    ENDED = "ĐÃ KẾT THÚC"
    CANCELLED = "ĐÃ HỦY"


class InvoiceStatus:
    """Trạng thái hóa đơn"""
    UNPAID = "CHƯA THANH TOÁN"
    PAID = "ĐÃ THANH TOÁN"
    CANCELLED = "ĐÃ HỦY"


class InvoiceType:
    """Loại hóa đơn"""
    SESSION_PAYMENT = "THANH TOÁN PHIÊN CHƠI"
    RECHARGE = "NẠP TIỀN"
    SERVICE_PURCHASE = "MUA DỊCH VỤ"


class PaymentMethod:
    """Phương thức thanh toán"""
    CASH = "TIỀN MẶT"
    BANKING = "CHUYỂN KHOẢN"
    E_WALLET = "VÍ ĐIỆN TỬ"
    ACCOUNT_BALANCE = "SỐ DƯ TÀI KHOẢN"


class DetailType:
    """Loại mục chi tiết hóa đơn"""
    TIME_CHARGE = "TIỀN GIỜ"
    SERVICE = "DỊCH VỤ"
    DISCOUNT = "GIẢM GIÁ"
    RECHARGE = "NẠP TIỀN"
    SURCHARGE = "PHỤ THU"


class OrderStatus:
    """Trạng thái đơn dịch vụ"""
    ORDERED = "ĐÃ GỌI"
    DELIVERED = "ĐÃ GIAO"
    PAID = "ĐÃ THANH TOÁN"
    CANCELLED = "ĐÃ HỦY"


class ServiceType:
    """Loại dịch vụ"""
    FOOD = "ĐỒ ĂN"
    DRINK = "NƯỚC UỐNG"
    GAME_CARD = "THẺ GAME"
    OTHER = "KHÁC"


class ServiceStatus:
    """Trạng thái dịch vụ"""
    AVAILABLE = "ĐANG BÁN"
    UNAVAILABLE = "NGỪNG BÁN"


class GameStatus:
    """Trạng thái game"""
    ACTIVE = "HOẠT ĐỘNG"
    INACTIVE = "NGỪNG SỬ DỤNG"


class GameInstallStatus:
    """Trạng thái cài đặt game trên máy"""
    INSTALLED = "ĐÃ CÀI"
    ERROR = "LỖI"
    UPDATING = "ĐANG CẬP NHẬT"
    REMOVED = "ĐÃ GỠ"


class PriceStatus:
    """Trạng thái bảng giá"""
    ACTIVE = "ÁP DỤNG"
    INACTIVE = "NGỪNG ÁP DỤNG"


class DayType:
    """Loại ngày"""
    ALL = "TẤT CẢ"
    WEEKDAY = "NGÀY THƯỜNG"
    WEEKEND = "CUỐI TUẦN"


class PromotionStatus:
    """Trạng thái khuyến mãi"""
    ACTIVE = "ÁP DỤNG"
    EXPIRED = "HẾT HẠN"
    INACTIVE = "NGỪNG ÁP DỤNG"


class PromotionType:
    """Loại khuyến mãi"""
    PERCENT = "PHẦN TRĂM"
    AMOUNT = "SỐ TIỀN"


# =============================================================================
# Realtime protocol message types (game-cafe-system-revamp, Req 4.3, 14.1)
# =============================================================================
#
# The names below are the lowercase strings used as the ``type`` field of
# every :class:`shared.protocol.messages.Message` envelope on the new
# Socket.IO-based realtime channel. Each constant has a corresponding JSON
# Schema in ``shared/protocol/schemas/`` describing its required ``data``
# fields and a row in the design's "Realtime message catalogue".
#
# Direction abbreviations (informational, not enforced here):
#     C2S = client -> server
#     S2C = server -> client
#     S2OP = server -> operator namespace
#
# These constants are deliberately separate from :class:`MessageType` above,
# which uses uppercase identifiers and is preserved for the legacy
# ``shared.protocol.message`` module and existing call sites.


class RealtimeMessageType:
    """String constants for every realtime protocol message type.

    Mirrors the "Realtime message catalogue" subsection of the design
    document one-to-one. Use these constants instead of bare strings so
    that mistyped message names fail at import rather than at runtime.
    """

    # --- Connection lifecycle (Req 4.7, 8.1, 8.2, 8.3, 4.5) ---
    REGISTER = "register"                    # C2S
    CONNECTED_ACK = "connected_ack"          # S2C
    HEARTBEAT = "heartbeat"                  # C2S

    # --- Authentication (Req 7.1, 7.2, 7.3, 7.4) ---
    LOGIN_REQUEST = "login_request"          # C2S
    LOGIN_RESPONSE = "login_response"        # S2C

    # --- Realtime billing / balance (Req 6.3-6.5, 7.5) ---
    PLAYTIME_UPDATE = "playtime_update"      # S2C
    BALANCE_UPDATE = "balance_update"        # S2C
    LOW_TIME_WARNING = "low_time_warning"    # S2C

    # --- Notifications & remote commands (Req 5.x, 6.1, 6.2) ---
    NOTIFICATION = "notification"            # S2C
    LOCK = "lock"                            # S2C
    UNLOCK = "unlock"                        # S2C
    FORCE_LOGOUT = "force_logout"            # S2C
    FORCE_FULLSCREEN = "force_fullscreen"    # S2C
    COMMAND_ACK = "command_ack"              # C2S

    # --- Order & support (Req 7.6, 7.7) ---
    ORDER_REQUEST = "order_request"          # C2S
    ORDER_RESPONSE = "order_response"        # S2C
    SUPPORT_REQUEST = "support_request"      # C2S
    SUPPORT_ACK = "support_ack"              # S2C

    # --- Logout / session end (Req 7.8) ---
    LOGOUT_REQUEST = "logout_request"        # C2S
    LOGOUT_RESPONSE = "logout_response"      # S2C

    # --- Operator-only events (Req 8.3, 8.5, 8.6) ---
    PENDING_REGISTRATION = "pending_registration"  # S2OP
    MACHINE_STATUS = "machine_status"              # S2OP


# Tuple of every realtime message type, in the same order they appear in
# the design's catalogue. Used by the codec to build the per-type
# JSON-Schema validator cache and by tests that need to exhaustively
# enumerate the protocol surface.
MESSAGE_TYPES: tuple[str, ...] = (
    RealtimeMessageType.REGISTER,
    RealtimeMessageType.CONNECTED_ACK,
    RealtimeMessageType.HEARTBEAT,
    RealtimeMessageType.LOGIN_REQUEST,
    RealtimeMessageType.LOGIN_RESPONSE,
    RealtimeMessageType.PLAYTIME_UPDATE,
    RealtimeMessageType.BALANCE_UPDATE,
    RealtimeMessageType.LOW_TIME_WARNING,
    RealtimeMessageType.NOTIFICATION,
    RealtimeMessageType.LOCK,
    RealtimeMessageType.UNLOCK,
    RealtimeMessageType.FORCE_LOGOUT,
    RealtimeMessageType.FORCE_FULLSCREEN,
    RealtimeMessageType.COMMAND_ACK,
    RealtimeMessageType.ORDER_REQUEST,
    RealtimeMessageType.ORDER_RESPONSE,
    RealtimeMessageType.SUPPORT_REQUEST,
    RealtimeMessageType.SUPPORT_ACK,
    RealtimeMessageType.LOGOUT_REQUEST,
    RealtimeMessageType.LOGOUT_RESPONSE,
    RealtimeMessageType.PENDING_REGISTRATION,
    RealtimeMessageType.MACHINE_STATUS,
)


# Frozen set form for O(1) ``in`` membership checks in the codec hot path.
MESSAGE_TYPES_SET: frozenset[str] = frozenset(MESSAGE_TYPES)
