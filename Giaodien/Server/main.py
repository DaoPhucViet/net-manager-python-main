import sys
from datetime import datetime
from pathlib import Path

from ui_components.dialog_builder import show_component_dialog


BASE_DIR = Path(__file__).resolve().parent
MAIN_UI = BASE_DIR / "game_cafe_manager.ui"


EXTERNAL_PAGES = {
    "pageWorkstation": "page_workstation.ui",
    "pageCustomer": "page_customer.ui",
    "pagePlaytime": "page_playtime.ui",
    "pagePayment": "page_payment.ui",
    "pageService": "page_service.ui",
    "pageReport": "page_report.ui",
    "pageSystemLog": "page_system_log.ui",
}


def import_qt():
    """Import dung Qt binding cua project: PyQt6."""
    try:
        from PyQt6 import QtCore, QtWidgets, uic
        return "pyqt6", QtCore, QtWidgets, None, uic
    except ImportError as exc:
        raise RuntimeError("Chua cai PyQt6. Hay cai: pip install PyQt6") from exc

QT_BINDING, QtCore, QtWidgets, QUiLoader, uic = import_qt()


COMPONENT_ACTIONS = {
    # Máy trạm - btnAddWorkstation xử lý riêng trong giaodien_bridge.py
    "btnSaveWorkstation": "workstations/add_machine.json",
    "btnEditWorkstation": "workstations/edit_machine.json",
    "btnDeleteWorkstation": "workstations/delete_machine_confirm.json",
    "btnControlDetail": "workstations/machine_detail.json",
    "btnControlLock": "workstations/change_machine_status.json",
    "btnControlUnlock": "workstations/change_machine_status.json",
    "btnControlOpen": "workstations/remote_control.json",
    "btnControlMaintenance": "workstations/change_machine_status.json",
    "btnControlEndSession": "playtime/end_session.json",
    "btnPC01Detail": "workstations/machine_detail.json",
    "btnPC02Detail": "workstations/machine_detail.json",
    "btnPC03Detail": "workstations/machine_detail.json",
    "btnPC04Detail": "workstations/machine_detail.json",
    "btnPC05Detail": "workstations/machine_detail.json",
    "btnPC06Detail": "workstations/machine_detail.json",
    "btnPC07Detail": "workstations/machine_detail.json",
    "btnPC08Detail": "workstations/machine_detail.json",

    # Khách hàng
    "btnCustomerAdd": "customers/add_customer.json",
    "btnSaveCustomer": "customers/add_customer.json",
    "btnCustomerEdit": "customers/edit_customer.json",
    "btnCustomerDelete": "customers/delete_customer_confirm.json",
    "btnCustomerCreateAccount": "customers/add_customer.json",
    "btnCustomerDeposit": "customers/deposit_balance.json",
    "btnCustomerLock": "customers/toggle_lock.json",
    "btnCustomerUnlock": "customers/toggle_lock.json",
    "btnConfirmDeposit": "customers/deposit_balance.json",

    # Phiên chơi
    "btnStartSession": "playtime/start_session.json",
    "btnSaveStartSession": "playtime/start_session.json",
    "btnEndSession": "playtime/end_session.json",
    "btnMoveSession": "playtime/transfer_machine.json",
    "btnConfirmMoveSession": "playtime/transfer_machine.json",
    "btnCancelSession": "playtime/cancel_session_confirm.json",

    # Hóa đơn/thanh toán
    "btnCreateInvoice": "payments/create_session_invoice.json",
    "btnCalculatePayment": "playtime/temporary_billing.json",
    "btnPayInvoice": "payments/confirm_payment.json",
    "btnPreviewInvoice": "payments/invoice_preview.json",
    "btnPrintInvoice": "payments/invoice_preview.json",
    "btnCancelInvoice": "payments/cancel_invoice_confirm.json",

    # Dịch vụ
    "btnAddService": "services/add_service.json",
    "btnSaveService": "services/add_service.json",
    "btnEditService": "services/edit_service.json",
    "btnDeleteService": "services/delete_service_confirm.json",
    "btnUpdateStock": "services/update_stock.json",
    "btnCreateServiceOrder": "services/create_order.json",
    "btnOrderForCustomer": "services/create_order.json",
    "btnAddToSession": "services/create_order.json",
    "btnMarkOrderDelivered": "services/update_order_status.json",
    "btnCancelServiceOrder": "services/update_order_status.json",

    # Game
    "btnAddGame": "games/add_game.json",
    "btnSaveGame": "games/add_game.json",
    "btnEditGame": "games/edit_game.json",
    "btnDeleteGame": "games/delete_game_confirm.json",
    "btnUpdateInstallStatus": "games/update_install_status.json",
    "btnInstallGame": "games/install_game.json",
    "btnUninstallGame": "games/update_install_status.json",
    "btnSaveMachineGame": "games/update_install_status.json",

    # Bảng giá
    "btnAddPrice": "prices/add_price.json",
    "btnSavePrice": "prices/add_price.json",
    "btnSavePrice_Main": "prices/add_price.json",
    "btnSavePriceConfig": "prices/add_price.json",
    "btnDeletePrice": "prices/delete_price_confirm.json",

    # Khuyến mãi
    "btnAddPromotion": "promotions/add_promotion.json",
    "btnSavePromotion": "promotions/add_promotion.json",
    "btnEditPromotion": "promotions/edit_promotion.json",
    "btnDeletePromotion": "promotions/delete_promotion_confirm.json",
    "btnTogglePromotion": "promotions/toggle_promotion_status.json",
    "btnApplyPromotion": "promotions/toggle_promotion_status.json",
    "btnStopPromotion": "promotions/toggle_promotion_status.json",
    "btnCheckPromotionDate": "promotions/check_validity.json",

    # Báo cáo
    "btnViewReport": "reports/overview_report.json",

    # Quản trị
    "btnRefreshSystemLogStandalone": "admin/system_log_filters.json",
    "btnBackupDatabase": "admin/backup_restore.json",
    "btnRestoreDatabase": "admin/backup_restore.json",
    "btnOpenBackupFolder": "admin/backup_restore.json",
}


def load_ui(path):
    if not path.exists():
        raise FileNotFoundError(f"Khong tim thay file UI: {path}")

    return uic.loadUi(str(path))


def replace_stacked_pages(window):
    stacked = window.findChild(QtWidgets.QStackedWidget, "stackedWidgetPages")
    if stacked is None:
        return

    current_name = stacked.currentWidget().objectName() if stacked.currentWidget() else ""

    for page_name, ui_name in EXTERNAL_PAGES.items():
        old_page = window.findChild(QtWidgets.QWidget, page_name)
        ui_path = BASE_DIR / ui_name
        if old_page is None or not ui_path.exists():
            continue

        index = stacked.indexOf(old_page)
        if index < 0:
            continue

        loaded_page = load_ui(ui_path)
        new_page = _wrap_page_for_scroll(loaded_page, page_name)
        stacked.removeWidget(old_page)
        old_page.setParent(None)
        old_page.deleteLater()
        stacked.insertWidget(index, new_page)

        if current_name == page_name:
            stacked.setCurrentWidget(new_page)


def _qt_enum(container, nested_name, fallback_name):
    value = container
    try:
        for part in nested_name.split("."):
            value = getattr(value, part)
        return value
    except AttributeError:
        return getattr(container, fallback_name)


def _wrap_page_for_scroll(page, page_name):
    page.setObjectName(f"{page_name}Content")

    hint = page.sizeHint()
    if hint.isValid():
        page.setMinimumSize(max(hint.width(), 1180), max(hint.height(), 720))

    scroll_area = QtWidgets.QScrollArea()
    scroll_area.setObjectName(page_name)
    scroll_area.setWidgetResizable(True)
    scroll_area.setStyleSheet("QScrollArea { border: none; background-color: transparent; }")
    scroll_area.setHorizontalScrollBarPolicy(_qt_enum(QtCore.Qt, "ScrollBarPolicy.ScrollBarAsNeeded", "ScrollBarAsNeeded"))
    scroll_area.setVerticalScrollBarPolicy(_qt_enum(QtCore.Qt, "ScrollBarPolicy.ScrollBarAsNeeded", "ScrollBarAsNeeded"))
    scroll_area.setWidget(page)
    return scroll_area


def configure_table_widgets(root):
    for table in root.findChildren(QtWidgets.QTableWidget):
        table.setAlternatingRowColors(True)
        table.setWordWrap(False)
        table.setShowGrid(True)
        table.setMinimumHeight(max(table.minimumHeight(), 190))

        view = QtWidgets.QAbstractItemView
        table.setSelectionBehavior(_qt_enum(view, "SelectionBehavior.SelectRows", "SelectRows"))
        table.setSelectionMode(_qt_enum(view, "SelectionMode.SingleSelection", "SingleSelection"))
        table.setEditTriggers(_qt_enum(view, "EditTrigger.NoEditTriggers", "NoEditTriggers"))
        table.setHorizontalScrollMode(_qt_enum(view, "ScrollMode.ScrollPerPixel", "ScrollPerPixel"))
        table.setVerticalScrollMode(_qt_enum(view, "ScrollMode.ScrollPerPixel", "ScrollPerPixel"))

        vertical_header = table.verticalHeader()
        vertical_header.setVisible(False)
        vertical_header.setDefaultSectionSize(40)
        vertical_header.setMinimumSectionSize(34)

        horizontal_header = table.horizontalHeader()
        horizontal_header.setDefaultSectionSize(150)
        horizontal_header.setMinimumSectionSize(95)
        horizontal_header.setStretchLastSection(True)
        horizontal_header.setSectionsMovable(False)
        horizontal_header.setSectionResizeMode(
            _qt_enum(QtWidgets.QHeaderView, "ResizeMode.Interactive", "Interactive")
        )

        table.setStyleSheet(
            table.styleSheet()
            + """
QTableWidget::item {
    padding: 8px 10px;
    min-height: 24px;
}
QTableWidget::item:selected {
    color: #003B73;
}
"""
        )


def _set_min_height(widget, height):
    widget.setMinimumHeight(max(widget.minimumHeight(), height))


def _set_layout_spacing(layout, spacing):
    if layout is not None and layout.spacing() < spacing:
        layout.setSpacing(spacing)


def _set_layout_margins(layout, margin):
    if layout is None:
        return

    margins = layout.contentsMargins()
    left = max(margins.left(), margin)
    top = max(margins.top(), margin)
    right = max(margins.right(), margin)
    bottom = max(margins.bottom(), margin)
    layout.setContentsMargins(left, top, right, bottom)


def configure_form_widgets(root):
    for widget in root.findChildren(QtWidgets.QLineEdit):
        _set_min_height(widget, 42)

    for widget in root.findChildren(QtWidgets.QComboBox):
        _set_min_height(widget, 42)
        widget.setMinimumContentsLength(max(widget.minimumContentsLength(), 10))

    for class_name in ("QDateEdit", "QDateTimeEdit"):
        date_class = getattr(QtWidgets, class_name, None)
        if date_class is None:
            continue
        for widget in root.findChildren(date_class):
            _set_min_height(widget, 42)

    for widget in root.findChildren(QtWidgets.QTextEdit):
        _set_min_height(widget, 92)

    for button in root.findChildren(QtWidgets.QPushButton):
        _set_min_height(button, 40)

    for label in root.findChildren(QtWidgets.QLabel):
        if label.property("class") in {"notice", "sectionTitle", "cardTitle"}:
            label.setWordWrap(True)

    panel_tokens = ("form", "panel", "invoice", "session", "config", "backup", "filter", "control")
    for frame in root.findChildren(QtWidgets.QFrame):
        name = frame.objectName().lower()
        if any(token in name for token in panel_tokens):
            _set_layout_spacing(frame.layout(), 12)
            _set_layout_margins(frame.layout(), 14)

    layout_tokens = ("form", "button", "filter", "panel", "quick", "invoice", "session", "control", "config", "backup")
    for layout in root.findChildren(QtWidgets.QLayout):
        name = layout.objectName().lower()
        if any(token in name for token in layout_tokens):
            _set_layout_spacing(layout, 10)


def set_active_button(window, active_button):
    buttons = [
        "btnHome",
        "btnChatSidebar",
        "btnWorkstation",
        "btnCustomer",
        "btnPlaytime",
        "btnService",
        "btnPayment",
        "btnReport",
        "btnSystemLog",
    ]

    for button_name in buttons:
        button = window.findChild(QtWidgets.QPushButton, button_name)
        if button is None:
            continue
        button.setProperty("active", button is active_button)
        button.style().unpolish(button)
        button.style().polish(button)


def connect_navigation(window):
    stacked = window.findChild(QtWidgets.QStackedWidget, "stackedWidgetPages")
    if stacked is None:
        return

    routes = {
        "btnHome": "pageDashboard",
        "btnWorkstation": "pageWorkstation",
        "btnCustomer": "pageCustomer",
        "btnPlaytime": "pagePlaytime",
        "btnService": "pageService",
        "btnPayment": "pagePayment",
        "btnReport": "pageReport",
        "btnSystemLog": "pageSystemLog",
    }

    def make_handler(button, page_name):
        def handler():
            page = window.findChild(QtWidgets.QWidget, page_name)
            if page is None:
                QtWidgets.QMessageBox.warning(
                    window,
                    "Chua co trang",
                    f"Khong tim thay trang {page_name} trong game_cafe_manager.ui.",
                )
                return
            stacked.setCurrentWidget(page)
            set_active_button(window, button)

        return handler

    for button_name, page_name in routes.items():
        button = window.findChild(QtWidgets.QPushButton, button_name)
        if button is not None:
            button.clicked.connect(make_handler(button, page_name))

    home_button = window.findChild(QtWidgets.QPushButton, "btnHome")
    if home_button is not None:
        set_active_button(window, home_button)

    settings_button = window.findChild(QtWidgets.QPushButton, "btnSettings")
    # Admin button is removed, so settings button click is disabled or redirected
    if settings_button is not None:
        pass


def connect_common_actions(window):
    # Nút Refresh đã được xóa khỏi header
    pass

    # ========== ẨN các nút trong trang Khách hàng ==========
    customer_buttons = [
        'btnCustomerEdit',
        'btnCustomerDelete',
        'btnCustomerAccount',
        'btnCustomerDeposit',
        'btnCustomerCreateAccount',
        'btnCustomerLock',
        'btnCustomerUnlock',
    ]
    for btn_name in customer_buttons:
        btn = window.findChild(QtWidgets.QPushButton, btn_name)
        if btn:
            btn.setVisible(False)

    # ========== ẨN panel nạp tiền nhanh ==========
    quick_deposit = window.findChild(QtWidgets.QFrame, "quickDepositPanel")
    if quick_deposit:
        quick_deposit.setVisible(False)

    def show_not_connected():
        QtWidgets.QMessageBox.information(
            window,
            "Chua ket noi backend",
            "Day la ban chay thu giao dien. Cac thao tac CRUD can duoc noi voi backend/API.",
        )

    for name, spec_path in COMPONENT_ACTIONS.items():
        button = window.findChild(QtWidgets.QPushButton, name)
        if button is not None:
            button.clicked.connect(
                lambda checked=False, path=spec_path: show_component_dialog(
                    window, path, QtCore, QtWidgets
                )
            )

    # Xử lý đặc biệt cho btnCustomerAdd - thêm callback để lưu vào database
    def handle_add_customer():
        from ui_components.dialog_builder import show_component_dialog

        def add_customer_callback(form_data):
            """Callback để thêm khách hàng vào database"""
            try:
                # Import database và helpers
                PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
                sys.path.insert(0, str(PROJECT_ROOT))
                sys.path.insert(0, str(PROJECT_ROOT / "BTL_PY"))
                
                from server.database.db import get_connection
                from shared.utils.helpers import hash_password
                
                conn = get_connection()
                if conn is None:
                    return False, "Không thể kết nối database!"
                    
                cursor = conn.cursor()
                
                # Check trùng SDT
                sdt = form_data.get('SODIENTHOAI', '')
                cursor.execute("SELECT MAKHACHHANG FROM KHACHHANG WHERE SODIENTHOAI = ?", (sdt,))
                if cursor.fetchone():
                    conn.close()
                    return False, "Số điện thoại đã được đăng ký!"
                
                # Tạo mã KH tự động - MAKHACHHANG có thể là int hoặc varchar
                try:
                    # Thử với MAKHACHHANG là int
                    cursor.execute("SELECT MAX(MAKHACHHANG) FROM KHACHHANG")
                    max_id = cursor.fetchone()[0] or 0
                    makh = f"KH{max_id + 1:03d}"
                except:
                    # Fallback: MAKHACHHANG là varchar
                    cursor.execute("SELECT MAX(CAST(SUBSTRING(MAKHACHHANG, 3, 10) AS INT)) FROM KHACHHANG WHERE MAKHACHHANG LIKE 'KH%'")
                    max_id = cursor.fetchone()[0] or 0
                    makh = f"KH{max_id + 1:03d}"
                
                # Insert - SODU mặc định 0 (LOAIKHACH sẽ dùng DEFAULT của database)
                matkhau_hash = hash_password(form_data.get('MATKHAU', ''))
                trangthai = form_data.get('TRANGTHAI', 'HOẠT ĐỘNG')
                
                cursor.execute("""
                    INSERT INTO KHACHHANG (HOTEN, TENDANGNHAP, MATKHAU, SODIENTHOAI, SODU, TRANGTHAI, NGAYTAO)
                    VALUES (?, ?, ?, ?, 0, ?, GETDATE())
                """, (form_data.get('HOTEN', ''), form_data.get('TENDANGNHAP', ''), matkhau_hash, sdt, trangthai))
                
                # Lấy ID vừa được tạo (SCOPE_IDENTITY trả về decimal, cần convert)
                cursor.execute("SELECT CAST(SCOPE_IDENTITY() AS INT)")
                new_id = cursor.fetchone()[0]
                if new_id is None:
                    # Fallback: lấy max ID + 1
                    cursor.execute("SELECT ISNULL(MAX(MAKHACHHANG), 0) + 1 FROM KHACHHANG")
                    new_id = cursor.fetchone()[0]
                makh = f"KH{new_id:03d}"
                
                conn.commit()
                conn.close()
                
                return True, f"Thêm khách hàng {makh} thành công!"
                
            except Exception as e:
                error_msg = str(e)
                print(f"[DEBUG] Exception: {error_msg}")
                if "UNIQUE" in error_msg:
                    return False, "Mã khách hàng hoặc tài khoản đã tồn tại!"
                return False, f"Lỗi: {error_msg}"
        
        # Gọi dialog với callback
        show_component_dialog(
            window, 
            "customers/add_customer.json", 
            QtCore, 
            QtWidgets,
            on_success_callback=add_customer_callback
        )
    
    # Kết nối btnCustomerAdd với handler có callback
    btn_customer_add = window.findChild(QtWidgets.QPushButton, 'btnCustomerAdd')
    if btn_customer_add is not None:
        btn_customer_add.clicked.disconnect()  # Xóa handler cũ
        btn_customer_add.clicked.connect(handle_add_customer)
        print("[DEBUG] btnCustomerAdd: Connected with database callback")

    fallback_action_names = [
        "btnClearCustomerForm",
        # "btnRefreshWorkstation",  # Đã xử lý trong giaodien_bridge.py
        "btnRefreshCustomer",
        "btnRefreshService",
        "btnRefreshGame",
        "btnRefreshPromotion",
        "btnRefreshPrice",
        "btnExportWorkstation",
        "btnExportExcel",
        "btnPrintReport",
        "btnExportSystemLog",
    ]

    for name in fallback_action_names:
        button = window.findChild(QtWidgets.QPushButton, name)
        if button is not None:
            button.clicked.connect(show_not_connected)


def start_clock(window):
    label = window.findChild(QtWidgets.QLabel, "labelCurrentDateTime")
    if label is None:
        return None

    def update_time():
        label.setText(datetime.now().strftime("%d/%m/%Y %H:%M:%S"))

    timer = QtCore.QTimer(window)
    timer.timeout.connect(update_time)
    timer.start(1000)
    update_time()
    return timer


def main():
    if "--client" in sys.argv:
        from client.app import main as run_client

        client_args = [arg for arg in sys.argv if arg != "--client"]
        return run_client(client_args)

    app = QtWidgets.QApplication(sys.argv)
    window = load_ui(MAIN_UI)
    window.setWindowTitle("GAME CAFE MANAGER - Chay thu giao dien")

    replace_stacked_pages(window)
    configure_form_widgets(window)
    configure_table_widgets(window)
    connect_navigation(window)
    connect_common_actions(window)
    start_clock(window)

    window.show()
    exec_app = getattr(app, "exec", None) or app.exec_
    return exec_app()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
        QtWidgets.QMessageBox.critical(None, "Loi chay ung dung", str(exc))
        raise
