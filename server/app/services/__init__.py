"""
Services Package - Tầng business logic
"""
from .base_service import BaseService
from .auth_service import AuthService, CustomerAuthResult
from .computer_service import ComputerService
from .customer_service import CustomerService
from .session_service import SessionService
from .billing_service import BillingService
from .service_order_service import ServiceOrderService
from .promotion_service import PromotionService
from .statistics_service import StatisticsService
from .log_service import LogService
from .vpn_detector import VPNDetector
from .machine_registry import MachineRegistry
from .order_service import (
    OrderService,
    OrderItem,
    OrderLineResult,
    OrderCreateResult,
)
from .support_service import SupportService
from .analytics_engine import (
    AnalyticsEngine,
    DepositStat,
    ItemStat,
    MachineStat,
    ServiceStat,
)

__all__ = [
    'BaseService',
    'AuthService',
    'CustomerAuthResult',
    'ComputerService',
    'CustomerService',
    'SessionService',
    'BillingService',
    'ServiceOrderService',
    'PromotionService',
    'StatisticsService',
    'LogService',
    'VPNDetector',
    'MachineRegistry',
    'OrderService',
    'OrderItem',
    'OrderLineResult',
    'OrderCreateResult',
    'SupportService',
    'AnalyticsEngine',
    'DepositStat',
    'ItemStat',
    'MachineStat',
    'ServiceStat',
]
