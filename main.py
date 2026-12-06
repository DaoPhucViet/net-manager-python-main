"""Server process entry point (task 15.1).

Boots the Game Cafe System Revamp server in a single Python process that
hosts:

* the PyQt5 ``Server_Dashboard`` UI on the Qt main thread,
* an ``asyncio`` event loop driven by :class:`qasync.QEventLoop` and
  integrated with the Qt loop so the dashboard and the realtime server
  share one runtime,
* the ``python-socketio`` realtime server mounted on ``aiohttp``,
* every server-side service (``Auth``, ``Session``, ``Billing``,
  ``Lock``, ``Notification``, ``Order``, ``Support``, ``VPN``,
  ``Presence``, ``MachineRegistry``, ``Analytics``).

The function :func:`main` performs the wiring described in the design's
"Process model" section:

1. construct :class:`Database` and every repository / service,
2. build :class:`RealtimeServer` together with the ``/client`` and
   ``/operator`` namespace handlers,
3. show the dashboard :class:`MainWindow`,
4. await ``RealtimeServer.start()`` on the qasync loop,
5. on ``QApplication.aboutToQuit`` cancel every active
   :class:`BillingTimer` and call ``RealtimeServer.stop()``.

Validates: Requirements 4.1, 4.2.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from typing import Any, Optional


# Ensure ``import server`` / ``import shared`` resolve when the module is
# launched directly (``python -m server.main`` or ``python server/main.py``).
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


logger = logging.getLogger("server.main")


def _configure_logging() -> None:
    """Configure a sane root logger if the embedding application did not."""
    if logging.getLogger().handlers:
        return
    logging.basicConfig(
        level=logging.INFO,
        format="[%(asctime)s] %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


# ---------------------------------------------------------------------------
# Application container
# ---------------------------------------------------------------------------
class ServerApplication:
    """Holds every long-lived component built during start-up.

    Splitting construction into a class lets :func:`main` keep the qasync
    boot sequence linear while still giving ``aboutToQuit`` a single
    ``shutdown()`` coroutine to await.
    """

    def __init__(self) -> None:
        # Imports are deferred to ``__init__`` so ``server.main`` can be
        # imported in tooling contexts (linting, ``--help`` output) even
        # when optional dependencies (PyQt5, qasync, socketio) are not
        # available on the host.
        from server.config import ServerConfig
        from server.database.db import Database

        self._ServerConfig = ServerConfig
        self.config = ServerConfig()
        self.db: Database = Database()

        # Components populated by :meth:`build`. Typed as ``Any`` to
        # avoid forcing every optional dependency at module import time.
        self.realtime_server: Any = None
        self.session_manager: Any = None
        self.lock_controller: Any = None
        self.notification_service: Any = None
        self.order_service: Any = None
        self.support_service: Any = None
        self.analytics_engine: Any = None
        self.machine_registry: Any = None
        self.presence_tracker: Any = None
        self.vpn_detector: Any = None
        self.auth_service: Any = None
        self.log_service: Any = None
        self.client_namespace: Any = None
        self.operator_namespace: Any = None
        self.main_window: Any = None

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def build(self) -> None:
        """Construct every repository, service, namespace and the dashboard.

        The order mirrors the dependency graph documented in
        ``design.md``: repositories -> log service -> auth -> presence /
        VPN -> realtime server -> remaining services -> namespaces ->
        session manager -> dashboard.
        """
        # ---- Repositories ------------------------------------------------
        from server.app.repositories import (
            BanggiaRepo,
            ChitietdondichvuRepo,
            ChitiethoadonRepo,
            DichvuRepo,
            DondichvuRepo,
            HoadonRepo,
            KhachhangRepo,
            MachineTokenRepo,
            MaytramRepo,
            NhatkyHethongRepo,
            PhienchoiRepo,
        )

        khachhang_repo = KhachhangRepo(self.db)
        maytram_repo = MaytramRepo(self.db)
        banggia_repo = BanggiaRepo(self.db)
        phienchoi_repo = PhienchoiRepo(self.db)
        hoadon_repo = HoadonRepo(self.db)
        chitiethoadon_repo = ChitiethoadonRepo(self.db)
        dichvu_repo = DichvuRepo(self.db)
        dondichvu_repo = DondichvuRepo(self.db)
        chitietdondichvu_repo = ChitietdondichvuRepo(self.db)
        nhatky_repo = NhatkyHethongRepo(self.db)
        machine_token_repo = MachineTokenRepo(self.db)

        # ---- Foundational services --------------------------------------
        from server.app.services.log_service import LogService
        from server.app.services.auth_service import AuthService

        self.log_service = LogService(nhatky_repo)
        self.auth_service = AuthService(khachhang_repo, machine_token_repo)

        # ---- Realtime server (no namespaces yet) ------------------------
        from server.app.socket.server import RealtimeServer

        self.realtime_server = RealtimeServer(
            host=self.config.rt_host,
            port=int(self.config.rt_port),
        )

        # ---- Presence / VPN / registry ----------------------------------
        from server.app.services.presence_tracker import PresenceTracker
        from server.app.services.vpn_detector import VPNDetector
        from server.app.services.machine_registry import MachineRegistry

        self.presence_tracker = PresenceTracker(self.realtime_server)
        self.vpn_detector = VPNDetector(maytram_repo, self.realtime_server)
        self.machine_registry = MachineRegistry(
            maytram_repo, vpn_detector=self.vpn_detector
        )

        # ---- Notification / Lock / Order / Support / Analytics ----------
        from server.app.services.notification_service import NotificationService
        from server.app.services.lock_controller import LockController
        from server.app.services.order_service import OrderService
        from server.app.services.support_service import SupportService
        from server.app.services.analytics_engine import AnalyticsEngine

        self.notification_service = NotificationService(self.realtime_server)
        # ``LockController`` is built before ``SessionManager`` because
        # the session manager does not depend on it; the operator
        # ``force_logout`` path relies on ``LockController`` having a
        # session-manager reference, which we wire after construction.
        self.lock_controller = LockController(
            self.realtime_server, self.log_service
        )
        self.order_service = OrderService(
            dondichvu_repo,
            chitietdondichvu_repo,
            dichvu_repo,
            phienchoi_repo,
            self.log_service,
        )
        self.support_service = SupportService(self.log_service)
        self.analytics_engine = AnalyticsEngine(self.db, self.config)

        # ---- Session manager (uses every repo) --------------------------
        from server.app.services.session_manager import SessionManager

        self.session_manager = SessionManager(
            khachhang_repo,
            maytram_repo,
            banggia_repo,
            phienchoi_repo,
            hoadon_repo,
            chitiethoadon_repo,
            self.log_service,
            self.realtime_server,
            notification_service=self.notification_service,
        )
        # Resolve the LockController <-> SessionManager cyclic dependency.
        self.lock_controller.set_session_manager(self.session_manager)

        # ---- Namespaces --------------------------------------------------
        from server.app.socket.client_namespace import ClientNamespace
        from server.app.socket.operator_namespace import OperatorNamespace

        self.client_namespace = ClientNamespace(
            auth_service=self.auth_service,
            vpn_detector=self.vpn_detector,
            presence_tracker=self.presence_tracker,
            log_service=self.log_service,
            session_manager=self.session_manager,
            order_service=self.order_service,
            support_service=self.support_service,
            lock_controller=self.lock_controller,
            realtime_server=self.realtime_server,
        )
        self.operator_namespace = OperatorNamespace(
            lock_controller=self.lock_controller,
            notification_service=self.notification_service,
            machine_registry=self.machine_registry,
            log_service=self.log_service,
        )
        self.realtime_server.register_namespaces(
            self.client_namespace, self.operator_namespace
        )

        # ---- Dashboard window -------------------------------------------
        from server.app.views.main_window import MainWindow

        self.main_window = MainWindow()

        # ---- Wire pages into the dashboard sidebar/content stack ------
        self._wire_dashboard_pages()

    # ------------------------------------------------------------------
    # Dashboard page wiring
    # ------------------------------------------------------------------
    def _load_machines_into_page(self, page) -> None:
        """Query MAYTRAM and populate the MachinesPage grid."""
        try:
            import pyodbc
            from server.database.db import _build_connection_string

            conn = pyodbc.connect(_build_connection_string(), timeout=5)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT MAMAY, TENMAY, LOAIMAY, TRANGTHAI, IPMAY FROM MAYTRAM ORDER BY MAMAY"
            )
            rows = cursor.fetchall()
            cursor.close()
            conn.close()

            machines = []
            for row in rows:
                db_status = row[3]
                display_status = db_status if db_status in ("BẢO TRÌ", "KHÓA") else "OFFLINE"
                machines.append({
                    "mamay": row[0],
                    "tenmay": row[1],
                    "loaimay": row[2],
                    "trangthai": display_status,
                    "ipmay": row[4] if len(row) > 4 else None,
                })

            page.set_machines(machines)
        except Exception as exc:
            logger.debug("Failed to load machines: %s", exc)

    def _wire_dashboard_pages(self) -> None:
        """Populate the sidebar and content stack with domain pages.

        Each page is imported lazily so a missing optional dependency
        (e.g. matplotlib for analytics) does not prevent the dashboard
        from opening — the page simply won't appear in the sidebar.
        """
        from PyQt5.QtWidgets import QListWidgetItem, QLabel
        from PyQt5.QtCore import Qt

        sidebar = self.main_window.sidebar
        stack = self.main_window.content_stack

        pages: list[tuple[str, str]] = [
            ("🖥️  Máy trạm", "machines_page"),
            ("🤖  Trợ lý AI", "ai_chat_page"),
            ("👤  Khách hàng", "customers_page"),
            ("⏱️  Phiên chơi", "sessions_page"),
            ("💰  Doanh thu", "revenue_page"),
            ("🍔  Dịch vụ", "services_page"),
            ("📊  Thống kê", "analytics_page"),
            ("📋  Lịch sử", "activity_history_page"),
            ("⚙️  Cấu hình", "configuration_page"),
        ]

        for label, module_name in pages:
            try:
                page_widget = self._create_page(module_name)
                if page_widget is None:
                    continue
                item = QListWidgetItem(label)
                item.setData(Qt.UserRole, stack.count())
                sidebar.addItem(item)
                stack.addWidget(page_widget)
            except Exception as exc:
                logger.debug("Failed to load page %s: %s", module_name, exc)

        # Connect sidebar selection to content stack switching.
        def _on_sidebar_clicked(item: QListWidgetItem) -> None:
            idx = item.data(Qt.UserRole)
            if idx is not None:
                stack.setCurrentIndex(idx)

        sidebar.currentItemChanged.connect(_on_sidebar_clicked)

        # Select the first page by default.
        if sidebar.count() > 0:
            sidebar.setCurrentRow(0)
            stack.setCurrentIndex(0)

    def _create_page(self, module_name: str):
        """Instantiate a page widget by its module name under server.app.views."""
        from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel
        from PyQt5.QtCore import Qt

        try:
            if module_name == "machines_page":
                from server.app.views.machines_page import MachinesPage
                page = MachinesPage()
                # Load machines from DB into the grid
                self._load_machines_into_page(page)
                return page
            elif module_name == "ai_chat_page":
                from server.app.views.ai_chat_page import AIChatPage
                return AIChatPage()
            elif module_name == "customers_page":
                from server.app.views.customers_page import CustomersPage
                return CustomersPage()
            elif module_name == "sessions_page":
                # Sessions page may not exist as a standalone widget yet
                from server.app.views.sessions_page import SessionsPage
                return SessionsPage()
            elif module_name == "revenue_page":
                from server.app.views.revenue_page import RevenuePage
                from server.app.repositories.invoice_repository import InvoiceRepository

                page = RevenuePage()
                invoice_repo = InvoiceRepository()
                revenue_invoice_types = {
                    InvoiceRepository.TYPE_SERVICE,
                    InvoiceRepository.TYPE_RECHARGE,
                }

                def reload_invoices(frm=None, to=None) -> None:
                    if frm is None or to is None:
                        frm, to = page.current_range()
                    try:
                        invoices = invoice_repo.get_revenue_invoices_by_date_range(
                            f"{frm.isoformat()} 00:00:00",
                            f"{to.isoformat()} 23:59:59",
                        )
                        page.set_invoices([
                            invoice for invoice in invoices
                            if invoice.get("LOAIHOADON") in revenue_invoice_types
                        ])
                    except Exception as exc:
                        logger.debug("Failed to load revenue invoices: %s", exc)

                page.rangeChanged.connect(reload_invoices)
                reload_invoices()
                return page
            elif module_name == "services_page":
                from server.app.views.services_page import ServicesPage
                return ServicesPage()
            elif module_name == "analytics_page":
                from server.app.views.analytics_page import AnalyticsPage
                return AnalyticsPage()
            elif module_name == "activity_history_page":
                from server.app.views.activity_history_page import ActivityHistoryPage
                return ActivityHistoryPage()
            elif module_name == "configuration_page":
                from server.app.views.configuration_page import ConfigurationPage
                from server.config import server_config, client_config
                return ConfigurationPage(server_config, client_config)

        except ImportError as exc:
            logger.debug("Import failed for %s: %s", module_name, exc)
        except Exception as exc:
            logger.debug("Failed to create %s: %s", module_name, exc)

        # Fallback: placeholder widget
        placeholder = QWidget()
        layout = QVBoxLayout(placeholder)
        lbl = QLabel(f"Page '{module_name}' is not available")
        lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(lbl)
        return placeholder

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def start(self) -> None:
        """Bring the realtime server up and start the heartbeat watchdog."""
        await self.realtime_server.start()
        # Mark the realtime channel as ``connected`` in the dashboard
        # header so operators see the server is listening.
        try:
            self.main_window.set_realtime_status("connected")
        except Exception:
            logger.debug("set_realtime_status failed", exc_info=True)
        # Spin up the heartbeat watchdog so the 45 s silence timeout is
        # honoured (Req 4.5). Failure to start it is non-fatal — the
        # server still serves requests.
        try:
            self.client_namespace.start_watchdog()
        except Exception:
            logger.debug("client_namespace.start_watchdog failed", exc_info=True)

    async def shutdown(self) -> None:
        """Cancel every active billing timer and tear the realtime server down.

        Called from the ``aboutToQuit`` handler. Each step is wrapped in
        ``try/except`` so a failure in one component never blocks the rest
        of the shutdown sequence.
        """
        # 1) Cancel BillingTimer coroutines so deduction stops cleanly.
        if self.session_manager is not None:
            try:
                # Snapshot the values to a list so cancellation does not
                # mutate the dict we are iterating over.
                timers = list(getattr(self.session_manager, "_timers", {}).values())
            except Exception:
                timers = []
            for timer in timers:
                try:
                    timer.cancel()
                except Exception:
                    logger.debug("BillingTimer.cancel raised", exc_info=True)

        # 2) Stop the Socket.IO / aiohttp listener.
        if self.realtime_server is not None:
            try:
                await self.realtime_server.stop()
            except Exception:
                logger.exception("RealtimeServer.stop raised")

        # 3) Close the database connection pool last so anything still
        #    in flight has a chance to surface its error.
        if self.db is not None:
            try:
                await self.db.close()
            except Exception:
                logger.exception("Database.close raised")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main(argv: Optional[list[str]] = None) -> int:
    """Run the Game Cafe server until the dashboard window is closed.

    Returns the process exit code so callers can ``sys.exit(main())``.
    """
    _configure_logging()

    # ---- Qt application + qasync event loop ---------------------------
    try:
        from PyQt5.QtWidgets import QApplication
    except Exception:
        logger.error(
            "PyQt5 is required to run the server dashboard. Install it via "
            "`pip install -r server/requirements.txt`."
        )
        return 1

    try:
        import qasync
    except Exception:
        logger.error(
            "qasync is required to bridge PyQt5 and asyncio. Install it via "
            "`pip install -r server/requirements.txt`."
        )
        return 1

    args = list(argv if argv is not None else sys.argv)
    app = QApplication.instance() or QApplication(args)
    app.setApplicationName("Game Cafe Manager")

    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)

    application = ServerApplication()
    try:
        application.build()
    except Exception:
        logger.exception("Failed to build server application")
        return 2

    application.main_window.show()

    # Coordinate shutdown: ``aboutToQuit`` only sets the event; the
    # actual cleanup runs inside ``_run`` so it shares the qasync loop.
    quit_event = asyncio.Event()

    def _on_about_to_quit() -> None:
        # ``Event.set`` is thread-safe and idempotent; ``aboutToQuit``
        # may fire more than once if the user closes the window twice.
        try:
            loop.call_soon_threadsafe(quit_event.set)
        except RuntimeError:
            # Loop already closed — nothing left to do.
            quit_event.set()

    app.aboutToQuit.connect(_on_about_to_quit)

    async def _run() -> int:
        try:
            await application.start()
        except Exception:
            logger.exception("RealtimeServer.start raised")
            return 3

        logger.info(
            "Realtime server listening on %s:%s",
            application.config.rt_host,
            application.config.rt_port,
        )
        # Block until the Qt application asks us to quit.
        await quit_event.wait()

        await application.shutdown()
        return 0

    try:
        with loop:
            return loop.run_until_complete(_run())
    finally:
        # ``QApplication.exec`` is implicitly driven by ``qasync``; we
        # do not call it directly. Once ``loop.run_until_complete``
        # returns the application is already winding down.
        pass


if __name__ == "__main__":
    sys.exit(main())
