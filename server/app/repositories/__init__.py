"""
Repositories Package - Tầng truy xuất dữ liệu
"""
from .base_repository import BaseRepository
from .customer_repository import CustomerRepository
from .computer_repository import ComputerRepository
from .session_repository import SessionRepository
from .invoice_repository import InvoiceRepository
from .service_repository import ServiceRepository, ServiceOrderRepository
from .game_repository import GameRepository, ComputerGameRepository
from .price_repository import PriceRepository
from .promotion_repository import PromotionRepository
from .log_repository import LogRepository

# Async revamp repositories (task 3.2): one repository class + one dataclass
# per table, all using ``Database.acquire`` and ``parameterized``.
from .khachhang_repo import KhachhangRepo, Khachhang
from .maytram_repo import MaytramRepo, Maytram
from .banggia_repo import BanggiaRepo, Banggia
from .phienchoi_repo import PhienchoiRepo, Phienchoi
from .hoadon_repo import HoadonRepo, Hoadon
from .chitiethoadon_repo import ChitiethoadonRepo, Chitiethoadon
from .dichvu_repo import DichvuRepo, Dichvu
from .dondichvu_repo import DondichvuRepo, Dondichvu
from .chitietdondichvu_repo import ChitietdondichvuRepo, Chitietdondichvu
from .nhatkyhethong_repo import NhatkyHethongRepo, Nhatky
from .machine_token_repo import MachineTokenRepo, MachineToken

__all__ = [
    'BaseRepository',
    'CustomerRepository',
    'ComputerRepository',
    'SessionRepository',
    'InvoiceRepository',
    'ServiceRepository',
    'ServiceOrderRepository',
    'GameRepository',
    'ComputerGameRepository',
    'PriceRepository',
    'PromotionRepository',
    'LogRepository',
    # Async revamp repositories
    'KhachhangRepo', 'Khachhang',
    'MaytramRepo', 'Maytram',
    'BanggiaRepo', 'Banggia',
    'PhienchoiRepo', 'Phienchoi',
    'HoadonRepo', 'Hoadon',
    'ChitiethoadonRepo', 'Chitiethoadon',
    'DichvuRepo', 'Dichvu',
    'DondichvuRepo', 'Dondichvu',
    'ChitietdondichvuRepo', 'Chitietdondichvu',
    'NhatkyHethongRepo', 'Nhatky',
    'MachineTokenRepo', 'MachineToken',
]
