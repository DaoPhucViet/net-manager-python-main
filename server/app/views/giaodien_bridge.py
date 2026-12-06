"""
Giaodien Bridge - Kết nối Giaodien/Server với Backend
Chỉ xử lý chat khi bấm nút Chat, KHÔNG thay đổi Dashboard
"""
import sys
import os
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass
from pathlib import Path
from datetime import datetime, timedelta
from shared.utils.helpers import to_vietnam_time

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
BTL_ROOT = PROJECT_ROOT
sys.path.insert(0, str(PROJECT_ROOT))

GIAODIEN_SERVER = BTL_ROOT / "Giaodien" / "Server"
GIAODIEN_CLIENT = BTL_ROOT / "Giaodien" / "Client"

print(f"[DEBUG] PROJECT_ROOT: {PROJECT_ROOT}")
print(f"[DEBUG] GIAODIEN_SERVER: {GIAODIEN_SERVER}")


def run_with_backend(server_host: str = "0.0.0.0", server_port: int = 9999):
    """Chạy Giaodien với Backend kết nối."""
    print("=" * 60)
    print("🎮 GAME CAFE MANAGER - SERVER DASHBOARD")
    print("=" * 60)
    
    # Kiem tra database, nhung KHONG dung server socket neu DB chua ket noi.
    # Socket phai van chay de Client qua Radmin VPN co the register va hien runtime tren
    # trang Quan ly may. Cac thao tac can DB se tu bao loi rieng.
    database_available = False
    print("\n📡 Testing database connection...")
    try:
        from server.database.db import get_connection
        conn = get_connection()
        if conn:
            database_available = True
            print("   ✅ Database connected successfully")
            conn.close()
        else:
            print("   ⚠️ Database connection failed - vẫn tiếp tục chạy Socket/UI ở chế độ runtime")
            print("   ⚠️ Hãy kiểm tra DB_DRIVER/DB_SERVER/DB_NAME trong BTL_PY/server/config/.env")
    except Exception as e:
        print(f"   ⚠️ Database error: {e}")
        print("   ⚠️ Vẫn tiếp tục chạy Socket/UI ở chế độ runtime")
    
    # Tạo QApplication
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui import QFont, QColor, QGuiApplication, QPainter, QPen, QBrush
    from PyQt6 import QtCore, QtWidgets
    
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    
    # ==================== SOCKET SERVER ====================
    socket_server = None
    discovery_server = None
    
    print("\n🔌 Starting Socket Server...")
    try:
        from server.app.socket import SocketServer
        
        if server_host != "0.0.0.0":
            print(f"   ⚠️ Server phải bind 0.0.0.0 để nhận Client qua Radmin VPN; đổi {server_host} -> 0.0.0.0")
            server_host = "0.0.0.0"

        socket_server = SocketServer(host=server_host, port=server_port)
        
        if socket_server.start():
            print(f"   ✅ TCP Socket Server started on {server_host}:{server_port}")
            print("   📡 Client máy khác phải kết nối tới IP Radmin VPN của Server, không dùng localhost")
            
            from shared.auto_discovery import DiscoveryServer
            discovery_server = DiscoveryServer(tcp_port=server_port, server_name="Game Cafe Server")
            discovery_server.start()
            print("   ✅ UDP Discovery Server started")
        else:
            print("   ❌ Failed to start Socket Server")
            
    except Exception as e:
        print(f"   ⚠️ Socket Server error: {e}")
    
    # ==================== SERVER CONTROLLER ====================
    controller = None
    try:
        from server.app.controllers.server_controller import ServerController
        controller = ServerController(socket_server=socket_server)
        print("   ✅ Server Controller initialized")
    except ImportError as e:
        print(f"   ⚠️ Server Controller error: {e}")
    
    # ==================== GIAODIEN UI ====================
    print("\n🖥️ Starting Server Dashboard from Giaodien...")
    
    try:
        import importlib.util
        giaodien_main_path = BTL_ROOT / "Giaodien" / "Server" / "main.py"
        print(f"[DEBUG] Loading: {giaodien_main_path}")
        
        sys.path.insert(0, str(GIAODIEN_SERVER))
        
        spec = importlib.util.spec_from_file_location("giaodien_main", giaodien_main_path)
        giaodien_main = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(giaodien_main)
        
        load_ui = giaodien_main.load_ui
        replace_stacked_pages = giaodien_main.replace_stacked_pages
        configure_form_widgets = giaodien_main.configure_form_widgets
        configure_table_widgets = giaodien_main.configure_table_widgets
        connect_navigation = giaodien_main.connect_navigation
        connect_common_actions = giaodien_main.connect_common_actions
        start_clock = giaodien_main.start_clock
        MAIN_UI = giaodien_main.MAIN_UI
        
        window = load_ui(MAIN_UI)
        window.setWindowTitle("GAME CAFE MANAGER - SERVER")
        
        replace_stacked_pages(window)
        configure_form_widgets(window)
        configure_table_widgets(window)
        connect_navigation(window)
        
        # ==================== DYNAMIC AI CHAT SIDEBAR BUTTON & PAGE SETUP ====================
        print("[BRIDGE] Setting up dynamic AI Chat sidebar button and page...")
        try:
            sidebar_layout = window.findChild(QtWidgets.QVBoxLayout, "sidebarLayout")
            if sidebar_layout:
                btn_chat_sidebar = window.findChild(QtWidgets.QPushButton, "btnChatSidebar")
                if btn_chat_sidebar:
                    # Create dynamic QPushButton for AI Chat
                    btn_ai_chat = QtWidgets.QPushButton("🤖 Trợ lý AI")
                    btn_ai_chat.setObjectName("btnAiChatSidebar")
                    btn_ai_chat.setProperty("class", "menuButton")
                    btn_ai_chat.setMinimumHeight(38)
                    btn_ai_chat.setCursor(btn_chat_sidebar.cursor())
                    
                    # Insert in layout right after btnChatSidebar
                    idx = sidebar_layout.indexOf(btn_chat_sidebar)
                    sidebar_layout.insertWidget(idx + 1, btn_ai_chat)
                    print("   ✅ Dynamic AI Chat sidebar button added")
                    
                    # Create AI Chat Page and add to stackedWidget
                    from server.app.views.ai_chat_page import AIChatPage
                    ai_chat_page = AIChatPage(socket_server=socket_server)
                    ai_chat_page.setObjectName("pageAiChat")
                    
                    stacked = window.findChild(QtWidgets.QStackedWidget, "stackedWidgetPages")
                    if stacked:
                        stacked.addWidget(ai_chat_page)
                        print("   ✅ AIChatPage registered in stackedWidgetPages")
                        
                        def on_ai_chat_clicked():
                            stacked.setCurrentWidget(ai_chat_page)
                            
                            # Clear other buttons
                            all_buttons = [
                                "btnHome", "btnChatSidebar", "btnWorkstation", "btnCustomer",
                                "btnPlaytime", "btnService", "btnPayment", "btnReport", "btnSystemLog"
                            ]
                            for btn_name in all_buttons:
                                btn = window.findChild(QtWidgets.QPushButton, btn_name)
                                if btn:
                                    btn.setProperty("active", False)
                                    btn.style().unpolish(btn)
                                    btn.style().polish(btn)
                                    
                            btn_ai_chat.setProperty("active", True)
                            btn_ai_chat.style().unpolish(btn_ai_chat)
                            btn_ai_chat.style().polish(btn_ai_chat)
                            
                        btn_ai_chat.clicked.connect(on_ai_chat_clicked)
                        
                        # Deactivate AI button when other menu buttons are clicked
                        def make_deactivate_handler(orig_btn):
                            def handle_deactivate():
                                btn_ai_chat.setProperty("active", False)
                                btn_ai_chat.style().unpolish(btn_ai_chat)
                                btn_ai_chat.style().polish(btn_ai_chat)
                            return handle_deactivate
                            
                        for btn_name in ["btnHome", "btnChatSidebar", "btnWorkstation", "btnCustomer", "btnPlaytime", "btnService", "btnPayment", "btnReport", "btnSystemLog"]:
                            btn = window.findChild(QtWidgets.QPushButton, btn_name)
                            if btn:
                                btn.clicked.connect(make_deactivate_handler(btn))
        except Exception as e:
            print(f"   ⚠️ Error setting up dynamic AI Chat page: {e}")

        connect_common_actions(window)
        start_clock(window)

        def hide_unused_pages():
            """Ẩn các trang không dùng trong luồng vận hành hiện tại."""
            stacked = window.findChild(QtWidgets.QStackedWidget, "stackedWidgetPages")
            home_button = window.findChild(QtWidgets.QPushButton, "btnHome")
            for button_name in ("btnPlaytime", "btnPayment"):
                button = window.findChild(QtWidgets.QPushButton, button_name)
                if button:
                    button.hide()
                    button.setEnabled(False)

            if not stacked:
                return

            if stacked.currentWidget() and stacked.currentWidget().objectName() in ("pagePlaytime", "pagePayment"):
                home_page = window.findChild(QtWidgets.QWidget, "pageDashboard")
                if home_page:
                    stacked.setCurrentWidget(home_page)
                if home_button:
                    from Giaodien.Server.main import set_active_button
                    set_active_button(window, home_button)

            for page_name in ("pagePlaytime", "pagePayment"):
                page = window.findChild(QtWidgets.QWidget, page_name)
                if page:
                    index = stacked.indexOf(page)
                    if index >= 0:
                        stacked.removeWidget(page)
                    page.hide()
                    page.setParent(None)

        hide_unused_pages()

        # ==================== HOMEPAGE OPERATIONS DASHBOARD SETUP ====================
        print("[BRIDGE] Initializing Homepage Operations Dashboard...")
        try:
            # Trang chủ phục vụ nhân viên quầy: ưu tiên trạng thái máy,
            # đơn dịch vụ, cảnh báo gần tới hạn và hoạt động gần đây.
            for card_name in ["dashStatTotalMachines", "dashStatUsingMachines", "dashStatEmptyMachines", "dashStatMaintenanceMachines", "dashStatRevenueToday", "dashStatPlayingCustomers"]:
                card = window.findChild(QtWidgets.QFrame, card_name)
                if card:
                    card.setVisible(True)

            for frame_name in ["machineMapFrame", "recentServiceFrame", "quickAlertFrame", "activityFrame", "revenueChartFrame"]:
                frame = window.findChild(QtWidgets.QFrame, frame_name)
                if frame:
                    frame.setVisible(True)

            label_updates = {
                "labelDashboardSubtitle": "Bảng vận hành cho nhân viên quầy - theo dõi máy, đơn dịch vụ, cảnh báo và doanh thu trong ngày",
                "labelMachineMapTitle": "Sơ đồ máy trạm trực tiếp",
                "labelRecentServiceTitle": "Đơn dịch vụ gần đây",
                "labelAlertTitle": "Cảnh báo sắp tới hạn",
                "labelActivityTitle": "Hoạt động gần đây",
                "labelRevenueChartTitle": "Tóm tắt ca hôm nay",
                "dashLabelMaintenanceMachines": "Bảo trì / khóa",
            }
            for label_name, text in label_updates.items():
                label = window.findChild(QtWidgets.QLabel, label_name)
                if label:
                    label.setText(text)
                    label.setWordWrap(True)

            table = window.findChild(QtWidgets.QTableWidget, "tableRecentServices")
            if table:
                table.setColumnCount(6)
                table.setHorizontalHeaderLabels(["Máy", "Dịch vụ", "SL", "Trạng thái", "Tổng tiền", "Thời gian"])
                table.setRowCount(0)
                table.setAlternatingRowColors(True)
                table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
                table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)

            dashboard_grid = window.findChild(QtWidgets.QGridLayout, "machineMapGrid")
            if dashboard_grid:
                dashboard_grid.setSpacing(8)
                window.dashboard_grid = dashboard_grid
                print("   ✅ Homepage machine map grid bound to live workstation data")
            else:
                print("   ⚠️ Cannot find machineMapGrid on pageDashboard")
        except Exception as e:
            print(f"   ⚠️ Error setting up Homepage Operations Dashboard layout: {e}")
        
        # ==================== CHAT SYSTEM ====================
        machine_chats = {}  # {machine_id: {'name': machine_name, 'messages': []}}
        current_chat_machine = None
        unread_chat_counts = {}  # {machine_id: unread_count}
        # Trạng thái runtime từ socket. Giữ cả client đã rớt để UI hiển thị "MẤT KẾT NỐI"
        # ngay cả khi máy chưa có/không cập nhật được trong bảng MAYTRAM.
        runtime_clients = {}  # {computer_name: {'computer_id', 'computer_name', 'address', 'online', 'last_seen'}}

        def chat_item_role(offset=0):
            """Return stable Qt item data roles for chat machine id/name."""
            role = QtCore.Qt.ItemDataRole.UserRole
            role_value = getattr(role, "value", None)
            if role_value is None:
                role_value = int(role)
            return role_value + offset

        def _is_chat_page_visible():
            stacked = window.findChild(QtWidgets.QStackedWidget, "stackedWidgetPages")
            if not stacked or not stacked.currentWidget():
                return False
            return stacked.currentWidget().objectName() == "pageChat"

        def _total_unread_chat():
            return sum(int(value or 0) for value in unread_chat_counts.values())

        def _update_chat_badge():
            total = _total_unread_chat()
            sidebar_btn = window.findChild(QtWidgets.QPushButton, "btnChatSidebar")
            header_btn = window.findChild(QtWidgets.QPushButton, "btnChat")
            sidebar_text = "Tin nhắn / Chat"
            header_text = "Chat"
            if total > 0:
                sidebar_text = f"Tin nhắn / Chat ({total})"
                header_text = f"Chat ({total})"

            for button, text in ((sidebar_btn, sidebar_text), (header_btn, header_text)):
                if not button:
                    continue
                button.setText(text)
                button.setToolTip(f"{total} tin nhắn/yêu cầu chưa đọc" if total > 0 else "Không có tin nhắn chưa đọc")
                if total > 0:
                    button.setStyleSheet(
                        "QPushButton { background-color: #F97316; color: #FFFFFF; "
                        "font-weight: 800; border-radius: 8px; padding: 6px 12px; }"
                    )
                else:
                    button.setStyleSheet("")

        def _notify_incoming_chat(machine_name, message):
            text = f"Tin nhắn mới từ {machine_name}: {message}".strip()
            try:
                window.statusBar().showMessage(text[:160], 8000)
            except Exception:
                pass
            try:
                QtWidgets.QApplication.alert(window, 0)
            except Exception:
                pass
        
        def add_chat_message(machine_id, machine_name, sender, message, timestamp=None):
            """Thêm tin nhắn vào chat của một máy"""
            try:
                from datetime import datetime
                if timestamp is None:
                    timestamp = datetime.now().strftime('%H:%M:%S')
                
                if machine_id is not None:
                    try:
                        machine_id = int(machine_id)
                    except (ValueError, TypeError):
                        pass
                
                if machine_id not in machine_chats:
                    machine_chats[machine_id] = {
                        'name': machine_name,
                        'messages': []
                    }
                
                machine_chats[machine_id]['messages'].append({
                    'sender': sender,
                    'message': message,
                    'timestamp': timestamp
                })
                
                if len(machine_chats[machine_id]['messages']) > 50:
                    machine_chats[machine_id]['messages'].pop(0)
                
                if sender in ('client', 'system'):
                    chat_is_open_on_machine = _is_chat_page_visible() and current_chat_machine == machine_id
                    if not chat_is_open_on_machine:
                        unread_chat_counts[machine_id] = int(unread_chat_counts.get(machine_id, 0) or 0) + 1
                        _notify_incoming_chat(machine_chats[machine_id]['name'], message)
                    else:
                        unread_chat_counts.pop(machine_id, None)
                    _update_chat_badge()

                update_chat_list()
                if current_chat_machine == machine_id:
                    update_chat_panel()
                    
            except Exception as e:
                print(f"[ERROR] Add chat message: {e}")
        
        def update_chat_list():
            """Cập nhật danh sách máy có tin nhắn"""
            try:
                chat_page = window.findChild(QtWidgets.QWidget, "pageChat")
                chat_list = None
                if chat_page:
                    chat_list = chat_page.findChild(QtWidgets.QListWidget, "chatMachineList")
                if not chat_list:
                    chat_list = window.findChild(QtWidgets.QListWidget, "chatMachineList")
                if chat_list is None:
                    return
                
                current_selected = chat_list.currentItem()
                current_machine_id = None
                if current_selected:
                    current_machine_id = current_selected.data(chat_item_role())
                    if current_machine_id is not None:
                        try:
                            current_machine_id = int(current_machine_id)
                        except (ValueError, TypeError):
                            pass
                
                chat_list.clear()
                
                # Thêm tất cả máy từ database
                from server.app.repositories.computer_repository import ComputerRepository
                repo = ComputerRepository()
                workstations = repo.get_all()
                
                for ws in workstations:
                    machine_id = ws.get('MAMAY')
                    if machine_id is not None:
                        try:
                            machine_id = int(machine_id)
                        except (ValueError, TypeError):
                            pass
                    
                    machine_name = ws.get('TENMAY', '')
                    status = ws.get('TRANGTHAI', 'TRỐNG')
                    
                    item = QtWidgets.QListWidgetItem()
                    
                    # Icon theo trạng thái
                    if status == 'TRỐNG':
                        status_icon = "🟢"
                    elif status == 'ĐANG SỬ DỤNG':
                        status_icon = "🔴"
                    elif status == 'BẢO TRÌ':
                        status_icon = "🟡"
                    else:
                        status_icon = "⚫"
                    
                    # Tin nhắn gần nhất
                    last_msg = None
                    if machine_id in machine_chats and machine_chats[machine_id]['messages']:
                        msgs = machine_chats[machine_id]['messages']
                        last_msg = msgs[-1]
                    unread_count = int(unread_chat_counts.get(machine_id, 0) or 0)
                    unread_suffix = f"  🔔 {unread_count} mới" if unread_count > 0 else ""
                    
                    if last_msg:
                        sender_icon = "📤" if last_msg['sender'] == 'server' else "📥"
                        display_text = f"{status_icon} {machine_name}{unread_suffix}\n   {sender_icon} {last_msg['message'][:30]}..."
                    else:
                        display_text = f"{status_icon} {machine_name}{unread_suffix}\n   Chưa có tin nhắn"
                    
                    item.setText(display_text)
                    item.setData(chat_item_role(), machine_id)
                    item.setData(chat_item_role(1), machine_name)
                    
                    # Highlight nếu có tin nhắn mới
                    if unread_count > 0:
                        item.setBackground(QColor("#FEF3C7"))
                        item.setForeground(QColor("#92400E"))
                    
                    chat_list.addItem(item)
                    
                    if machine_id == current_machine_id:
                        chat_list.setCurrentItem(item)
                        
            except Exception as e:
                print(f"[ERROR] Update chat list: {e}")
        
        def update_chat_panel():
            """Cập nhật panel chat"""
            try:
                chat_page = window.findChild(QtWidgets.QWidget, "pageChat")
                chat_layout = None
                if chat_page:
                    chat_layout = chat_page.findChild(QtWidgets.QVBoxLayout, "chatMessagesLayout")
                if not chat_layout:
                    chat_layout = window.findChild(QtWidgets.QVBoxLayout, "chatMessagesLayout")
                if chat_layout is None:
                    return
                
                # Xóa tin nhắn cũ (giữ spacer)
                items_to_remove = []
                for i in range(chat_layout.count()):
                    item = chat_layout.itemAt(i)
                    if item.widget() and not isinstance(item.widget(), QtWidgets.QSpacerItem):
                        items_to_remove.append(item.widget())
                
                for widget in items_to_remove:
                    chat_layout.removeWidget(widget)
                    widget.deleteLater()
                
                if current_chat_machine is None or current_chat_machine not in machine_chats:
                    return
                
                chat_data = machine_chats[current_chat_machine]
                for msg in chat_data['messages']:
                    msg_widget = create_message_widget(msg['sender'], msg['message'], msg['timestamp'])
                    chat_layout.addWidget(msg_widget)
                
                # Cuộn xuống cuối
                chat_scroll = None
                if chat_page:
                    chat_scroll = chat_page.findChild(QtWidgets.QScrollArea, "chatScrollArea")
                if not chat_scroll:
                    chat_scroll = window.findChild(QtWidgets.QScrollArea, "chatScrollArea")
                if chat_scroll:
                    chat_scroll.verticalScrollBar().setValue(chat_scroll.verticalScrollBar().maximum())
                    
            except Exception as e:
                print(f"[ERROR] Update chat panel: {e}")
        
        def create_message_widget(sender, message, timestamp):
            """Tạo widget hiển thị tin nhắn"""
            frame = QtWidgets.QFrame()
            frame.setStyleSheet("QFrame { background: transparent; }")
            
            layout = QtWidgets.QHBoxLayout(frame)
            layout.setContentsMargins(10, 5, 10, 5)
            
            if sender == 'server':
                layout.addStretch()
                msg_label = QtWidgets.QLabel()
                msg_label.setText(f"<div style='background: #0369A1; color: white; padding: 12px 18px; border-radius: 18px 18px 4px 18px; max-width: 400px;'><b>Admin</b> <span style='font-size:10px; opacity:0.7;'>[{timestamp}]</span><br/>{message}</div>")
                msg_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight)
                layout.addWidget(msg_label)
            elif sender == 'system':
                layout.addStretch()
                msg_label = QtWidgets.QLabel()
                msg_label.setText(f"<div style='background: #FEF3C7; color: #92400E; padding: 10px 15px; border-radius: 10px; max-width: 500px;'>📢 <b>Hệ thống</b> <span style='font-size:10px; opacity:0.7;'>[{timestamp}]</span><br/>{message}</div>")
                msg_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
                layout.addWidget(msg_label)
                layout.addStretch()
            else:
                msg_label = QtWidgets.QLabel()
                machine_name = machine_chats.get(current_chat_machine, {}).get('name', 'Client')
                msg_label.setText(f"<div style='background: #F3F4F6; color: #1F2937; padding: 12px 18px; border-radius: 18px 18px 18px 4px; max-width: 400px;'><b>{machine_name}</b> <span style='font-size:10px; opacity:0.7;'>[{timestamp}]</span><br/>{message}</div>")
                msg_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignLeft)
                layout.addWidget(msg_label)
                layout.addStretch()
            
            return frame
        
        def on_chat_machine_selected(item):
            """Xử lý khi chọn máy trong danh sách chat"""
            if item is None:
                return
            print(f"[DEBUG] on_chat_machine_selected triggered! Item text: {repr(item.text())}")
            try:
                nonlocal current_chat_machine
                selected_id = item.data(chat_item_role())
                print(f"[DEBUG] UserRole data (selected_id): {repr(selected_id)} (type: {type(selected_id)})")
                if selected_id is not None:
                    try:
                        selected_id = int(selected_id)
                    except (ValueError, TypeError):
                        pass
                
                current_chat_machine = selected_id
                machine_name = item.data(chat_item_role(1)) or 'Unknown'
                print(f"[DEBUG] UserRole+1 data (machine_name): {repr(machine_name)}")
                
                # Bảo đảm máy có trong machine_chats
                if current_chat_machine not in machine_chats:
                    machine_chats[current_chat_machine] = {
                        'name': machine_name,
                        'messages': []
                    }
                
                # Cập nhật header
                chat_page = window.findChild(QtWidgets.QWidget, "pageChat")
                print(f"[DEBUG] Found chat_page for header update: {chat_page}")
                machine_header = None
                if chat_page:
                    machine_header = chat_page.findChild(QtWidgets.QLabel, "chatMachineHeader")
                if not machine_header:
                    machine_header = window.findChild(QtWidgets.QLabel, "chatMachineHeader")
                
                if machine_header:
                    machine_header.setText(f"💬 Chat với: {machine_name}")
                
                unread_chat_counts.pop(current_chat_machine, None)
                _update_chat_badge()
                update_chat_panel()
                
            except Exception as e:
                print(f"[ERROR] Chat machine selected: {e}")
        
        def send_chat_message():
            """Gửi tin nhắn cho client"""
            try:
                from datetime import datetime
                
                if current_chat_machine is None:
                    chat_page = window.findChild(QtWidgets.QWidget, "pageChat")
                    chat_list = chat_page.findChild(QtWidgets.QListWidget, "chatMachineList") if chat_page else None
                    if chat_list is None:
                        chat_list = window.findChild(QtWidgets.QListWidget, "chatMachineList")
                    if chat_list is not None and chat_list.currentItem() is not None:
                        on_chat_machine_selected(chat_list.currentItem())
                    if current_chat_machine is None:
                        return
                
                chat_page = window.findChild(QtWidgets.QWidget, "pageChat")
                chat_input = None
                if chat_page:
                    chat_input = chat_page.findChild(QtWidgets.QLineEdit, "chatInput")
                if not chat_input:
                    chat_input = window.findChild(QtWidgets.QLineEdit, "chatInput")
                
                if chat_input is None:
                    return
                
                message = chat_input.text().strip()
                if not message:
                    return
                
                timestamp = datetime.now().strftime('%H:%M:%S')
                
                # Bảo đảm lấy tên máy an toàn
                machine_data = machine_chats.get(current_chat_machine)
                if not machine_data:
                    return
                machine_name = machine_data['name']
                
                # Thêm vào chat
                add_chat_message(current_chat_machine, machine_name, 'server', message, timestamp)
                chat_input.clear()
                
                # Gửi qua socket theo JSON-line protocol
                if socket_server:
                    client_handler = find_connected_client(current_chat_machine, machine_name)
                    if client_handler:
                        sent = client_handler.send_message({
                            'type': 'server_message',
                            'machine_id': current_chat_machine,
                            'machine_name': machine_name,
                            'message': message,
                            'timestamp': timestamp
                        })
                        if not sent:
                            print(f"[ERROR] Không gửi được tin nhắn tới {machine_name}")
                    else:
                        print(f"[WARN] Máy {machine_name} chưa kết nối socket")
                
            except Exception as e:
                print(f"[ERROR] Send chat: {e}")
        
        def update_chat_list_from_clients():
            """Cập nhật danh sách chat từ clients đang kết nối"""
            try:
                if socket_server:
                    with socket_server.clients_lock:
                        connected_clients = list(socket_server.clients.items())
                    for _, client_handler in connected_clients:
                        machine_id = getattr(client_handler, 'computer_id', None)
                        if machine_id is not None:
                            try:
                                machine_id = int(machine_id)
                            except (ValueError, TypeError):
                                pass
                        machine_name = getattr(client_handler, 'computer_name', None) or f'Machine-{machine_id}'
                        
                        if machine_id and machine_id not in machine_chats:
                            machine_chats[machine_id] = {
                                'name': machine_name,
                                'messages': []
                            }
                    update_chat_list()
                            
            except Exception as e:
                print(f"[ERROR] Update chat from clients: {e}")
        
        def add_client_message(message_data):
            """Thêm tin nhắn từ client"""
            try:
                from datetime import datetime
                
                machine_id = message_data.get('machine_id')
                if machine_id is not None:
                    try:
                        machine_id = int(machine_id)
                    except (ValueError, TypeError):
                        pass
                
                machine_name = message_data.get('machine_name', 'Unknown')
                message = message_data.get('message', '')
                timestamp = message_data.get('timestamp', datetime.now().strftime('%H:%M:%S'))
                
                if machine_id:
                    add_chat_message(machine_id, machine_name, 'client', message, timestamp)
                else:
                    for mid, data in machine_chats.items():
                        if data['name'] == machine_name:
                            add_chat_message(mid, machine_name, 'client', message, timestamp)
                            break
                
            except Exception as e:
                print(f"[ERROR] Add client message: {e}")

        def wire_chat_page(chat_page):
            """Connect chat UI signals once, including pre-built pageChat widgets."""
            try:
                if chat_page is None:
                    return
                if chat_page.property("_serverChatSignalsConnected"):
                    return

                chat_list = chat_page.findChild(QtWidgets.QListWidget, "chatMachineList")
                print(f"[DEBUG] Found chatMachineList on pageChat: {chat_list}")
                if chat_list is not None:
                    def select_current_chat_item():
                        current_item = chat_list.currentItem()
                        if current_item is not None:
                            on_chat_machine_selected(current_item)

                    original_mouse_release = chat_list.mouseReleaseEvent

                    def chat_list_mouse_release(event):
                        original_mouse_release(event)
                        select_current_chat_item()

                    chat_list.itemClicked.connect(on_chat_machine_selected)
                    chat_list.itemPressed.connect(on_chat_machine_selected)
                    chat_list.itemActivated.connect(on_chat_machine_selected)
                    chat_list.currentItemChanged.connect(lambda curr, prev: on_chat_machine_selected(curr) if curr else None)
                    chat_list.itemSelectionChanged.connect(select_current_chat_item)
                    chat_list.mouseReleaseEvent = chat_list_mouse_release
                    print("[DEBUG] Connected all selection signals on chatMachineList")

                chat_input = chat_page.findChild(QtWidgets.QLineEdit, "chatInput")
                print(f"[DEBUG] Found chatInput on pageChat: {chat_input}")
                if chat_input is not None:
                    chat_input.returnPressed.connect(send_chat_message)
                    print("[DEBUG] Connected returnPressed signal on chatInput")

                send_btn = chat_page.findChild(QtWidgets.QPushButton, "btnSendChat")
                print(f"[DEBUG] Found btnSendChat on pageChat: {send_btn}")
                if send_btn is not None:
                    send_btn.clicked.connect(send_chat_message)
                    print("[DEBUG] Connected clicked signal on btnSendChat")

                chat_page.setProperty("_serverChatSignalsConnected", True)
            except Exception as e:
                print(f"[ERROR] Wire chat page: {e}")
        
        def create_chat_page():
            """Tạo trang Chat"""
            try:
                from PyQt6.QtCore import Qt
                
                # Tải UI
                ui_path = GIAODIEN_SERVER / "page_chat.ui"
                if not ui_path.exists():
                    print(f"[ERROR] page_chat.ui not found: {ui_path}")
                    return None
                chat_page = load_ui(ui_path)
                print(f"[DEBUG] Loaded page_chat.ui, object name: {chat_page.objectName()}, pointer: {chat_page}")
                
                # Kết nối sự kiện
                wire_chat_page(chat_page)
                
                # Cập nhật danh sách
                update_chat_list()
                
                return chat_page
                
            except Exception as e:
                print(f"[ERROR] Create chat page: {e}")
                import traceback
                traceback.print_exc()
                return None
        
        # ==================== THAY THẾ TRANG CHAT KHI BẤM NÚT CHAT ====================
        def on_chat_button_clicked():
            """Xử lý khi bấm nút Chat"""
            print("[DEBUG] on_chat_button_clicked invoked")
            try:
                stacked = window.findChild(QtWidgets.QStackedWidget, "stackedWidgetPages")
                if stacked is None:
                    print("[DEBUG] stackedWidgetPages NOT found!")
                    return
                
                # Tìm hoặc tạo page Chat
                chat_page = window.findChild(QtWidgets.QWidget, "pageChat")
                print(f"[DEBUG] Checked pre-existing pageChat in window: {chat_page}")
                
                if chat_page is None:
                    print("[DEBUG] Creating new Chat page...")
                    chat_page = create_chat_page()
                    if chat_page is None:
                        print("[DEBUG] create_chat_page returned None!")
                        return
                    
                    chat_page.setObjectName("pageChat")
                    stacked.addWidget(chat_page)
                    print(f"[DEBUG] Added new Chat page to stacked: {chat_page}")

                wire_chat_page(chat_page)
                
                # Chuyển đến trang Chat
                stacked.setCurrentWidget(chat_page)
                print(f"[DEBUG] Set current stacked widget to: {chat_page}")
                update_chat_list()
                
                # Highlight sidebar menu button
                chat_btn_sidebar = window.findChild(QtWidgets.QPushButton, "btnChatSidebar")
                if chat_btn_sidebar:
                    from Giaodien.Server.main import set_active_button
                    set_active_button(window, chat_btn_sidebar)
                
                print("[DEBUG] Switched to Chat page")
                
            except Exception as e:
                print(f"[ERROR] Chat button clicked: {e}")
                import traceback
                traceback.print_exc()
        
        # Kết nối nút Chat
        chat_button = window.findChild(QtWidgets.QPushButton, "btnChat")
        if chat_button:
            chat_button.clicked.connect(on_chat_button_clicked)
            print("   ✅ Chat button connected")
            
        chat_sidebar_button = window.findChild(QtWidgets.QPushButton, "btnChatSidebar")
        if chat_sidebar_button:
            chat_sidebar_button.clicked.connect(on_chat_button_clicked)
            print("   ✅ Chat sidebar button connected")

        existing_chat_page = window.findChild(QtWidgets.QWidget, "pageChat")
        if existing_chat_page:
            wire_chat_page(existing_chat_page)
        _update_chat_badge()
        
        def _client_runtime_info(client_handler, online=True):
            """Chuẩn hóa thông tin ClientHandler để ghép vào trang Quản lý máy."""
            try:
                address = getattr(client_handler, 'address', None)
                address_text = ''
                if address and len(address) >= 2:
                    address_text = f"{address[0]}:{address[1]}"

                computer_id = getattr(client_handler, 'computer_id', None)
                computer_name = getattr(client_handler, 'computer_name', None)
                if not computer_name:
                    computer_name = f"PC-{int(computer_id):02d}" if computer_id else address_text or 'Unknown'

                return {
                    'computer_id': computer_id,
                    'computer_name': computer_name,
                    'address': address_text,
                    'online': bool(online and getattr(client_handler, 'connected', True)),
                    'last_seen': getattr(client_handler, 'last_seen', None),
                    'authenticated': bool(getattr(client_handler, 'authenticated', False)),
                    'session_id': getattr(client_handler, 'current_session_id', None),
                    'customer_id': getattr(client_handler, 'current_customer_id', None),
                    'customer_name': getattr(client_handler, 'current_customer_name', ''),
                }
            except Exception as exc:
                print(f"[ERROR] Build runtime client info: {exc}")
                return {
                    'computer_id': None,
                    'computer_name': 'Unknown',
                    'address': '',
                    'online': False,
                    'last_seen': None,
                }

        def sync_runtime_clients_from_socket():
            """Đồng bộ snapshot client socket vào runtime_clients."""
            try:
                now = datetime.now()
                stale_seconds = 120
                try:
                    stale_seconds = int(getattr(socket_server, 'disconnect_session_grace_seconds', 120) or 120)
                except Exception:
                    stale_seconds = 120

                for info in runtime_clients.values():
                    if info.get('online'):
                        info['offline_since'] = now
                    info['online'] = False

                if not socket_server:
                    return

                with socket_server.clients_lock:
                    connected_clients = list(socket_server.clients.items())

                for registered_name, client_handler in connected_clients:
                    info = _client_runtime_info(client_handler, online=True)
                    name = info.get('computer_name') or registered_name
                    info['computer_name'] = name
                    info['offline_since'] = None
                    runtime_clients[name] = info

                for name, info in list(runtime_clients.items()):
                    if info.get('online'):
                        continue
                    offline_since = info.get('offline_since')
                    if not offline_since:
                        info['offline_since'] = now
                        continue
                    try:
                        if (now - offline_since).total_seconds() >= stale_seconds:
                            runtime_clients.pop(name, None)
                    except Exception:
                        info['offline_since'] = now
            except Exception as exc:
                print(f"[ERROR] Sync runtime clients: {exc}")

        def find_connected_client(machine_id=None, machine_name=None):
            """Tìm ClientHandler đang online theo id hoặc tên máy."""
            if not socket_server:
                return None
            try:
                with socket_server.clients_lock:
                    connected_clients = list(socket_server.clients.items())
                for registered_name, client_handler in connected_clients:
                    handler_id = getattr(client_handler, 'computer_id', None)
                    handler_name = getattr(client_handler, 'computer_name', None) or registered_name
                    if machine_id is not None and handler_id is not None and str(handler_id) == str(machine_id):
                        return client_handler
                    if machine_name and handler_name == machine_name:
                        return client_handler
                return None
            except Exception as exc:
                print(f"[ERROR] Find connected client: {exc}")
                return None

        def open_chat_for_machine(machine_data):
            """Mở trang chat và tự động chọn máy trạm"""
            try:
                # 1. Chuyển sang trang Chat
                on_chat_button_clicked()
                
                # 2. Tìm machine trong list widget và chọn nó
                chat_list = window.findChild(QtWidgets.QListWidget, "chatMachineList")
                if chat_list is None:
                    return
                
                target_id = machine_data.get('id')
                if target_id is None:
                    return
                
                # Đảm bảo machine có trong machine_chats
                if target_id not in machine_chats:
                    machine_chats[target_id] = {
                        'name': machine_data.get('name', f"PC-{target_id}"),
                        'messages': []
                    }
                update_chat_list()
                
                # Tìm item trong list widget và select
                found_item = None
                for i in range(chat_list.count()):
                    item = chat_list.item(i)
                    if item and str(item.data(chat_item_role())) == str(target_id):
                        found_item = item
                        break
                
                if found_item:
                    chat_list.setCurrentItem(found_item)
                    on_chat_machine_selected(found_item)
                    print(f"[DEBUG] Automatically selected chat for machine: {machine_data.get('name')}")
            except Exception as e:
                print(f"[ERROR] Open chat for machine: {e}")

        # ==================== MACHINE CARD CLICK HANDLER ====================
        def attach_machine_context_menu(widget, machine_data):
            """Attach the workstation action menu to a dashboard/card widget."""
            try:
                widget.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
                widget.customContextMenuRequested.connect(
                    lambda _pos, data=machine_data: on_machine_card_clicked(data)
                )
                widget.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            except Exception as exc:
                print(f"[ERROR] Attach machine context menu: {exc}")

        def on_machine_card_clicked(machine_data):
            """Handle click on machine card"""
            try:
                from PyQt6.QtGui import QAction, QCursor
                from PyQt6.QtWidgets import QMessageBox
                
                menu = QtWidgets.QMenu(window)
                menu.setStyleSheet("""
                    QMenu {
                        background-color: #ffffff;
                        border: 1px solid #d1d5db;
                        border-radius: 8px;
                        padding: 4px;
                    }
                    QMenu::item {
                        padding: 8px 20px;
                        border-radius: 4px;
                    }
                    QMenu::item:selected {
                        background-color: #e0f2fe;
                    }
                """)
                
                machine_name = machine_data['name']
                current_status = machine_data['status']
                
                title = QtWidgets.QLabel(f"<b>🎮 {machine_name}</b>")
                title.setStyleSheet("padding: 8px; color: #1f2937;")
                title_action = QtWidgets.QWidgetAction(menu)
                title_action.setDefaultWidget(title)
                menu.addAction(title_action)
                menu.addSeparator()
                
                # Nhắn tin / Chat
                action_chat = QAction("💬 Nhắn tin / Chat", menu)
                action_chat.triggered.connect(lambda: open_chat_for_machine(machine_data))
                menu.addAction(action_chat)

                action_recharge = QAction("💰 Nạp tiền tài khoản đang chơi", menu)
                action_recharge.triggered.connect(lambda: recharge_machine_customer(machine_data))
                menu.addAction(action_recharge)
                menu.addSeparator()
                
                # Tắt máy
                if current_status != 'BẢO TRÌ':
                    action_shutdown = QAction("⏻ Tắt máy", menu)
                    action_shutdown.triggered.connect(lambda: shutdown_machine(machine_data))
                    menu.addAction(action_shutdown)
                
                # Mở máy
                if current_status in ['TRỐNG', 'KHÓA']:
                    action_poweron = QAction("🔌 Mở máy", menu)
                    action_poweron.triggered.connect(lambda: poweron_machine(machine_data))
                    menu.addAction(action_poweron)
                
                menu.addSeparator()
                
                # Status actions
                if current_status == 'TRỐNG':
                    action_lock = QAction("🔒 Khóa máy", menu)
                    action_lock.triggered.connect(lambda: change_machine_status(machine_data['id'], 'KHÓA'))
                    menu.addAction(action_lock)
                    
                    action_maintenance = QAction("🔧 Bảo trì", menu)
                    action_maintenance.triggered.connect(lambda: change_machine_status(machine_data['id'], 'BẢO TRÌ'))
                    menu.addAction(action_maintenance)
                    
                elif current_status == 'ĐANG SỬ DỤNG':
                    action_lock = QAction("🔒 Khóa máy", menu)
                    action_lock.triggered.connect(lambda: change_machine_status(machine_data['id'], 'KHÓA'))
                    menu.addAction(action_lock)
                    
                    action_maintenance = QAction("🔧 Bảo trì", menu)
                    action_maintenance.triggered.connect(lambda: change_machine_status(machine_data['id'], 'BẢO TRÌ'))
                    menu.addAction(action_maintenance)
                    
                elif current_status == 'KHÓA':
                    action_unlock = QAction("🔓 Mở khóa máy", menu)
                    action_unlock.triggered.connect(lambda: change_machine_status(machine_data['id'], 'TRỐNG'))
                    menu.addAction(action_unlock)
                    
                    action_maintenance = QAction("🔧 Bảo trì", menu)
                    action_maintenance.triggered.connect(lambda: change_machine_status(machine_data['id'], 'BẢO TRÌ'))
                    menu.addAction(action_maintenance)
                    
                elif current_status == 'BẢO TRÌ':
                    action_fix = QAction("✅ Hoàn thành bảo trì", menu)
                    action_fix.triggered.connect(lambda: change_machine_status(machine_data['id'], 'TRỐNG'))
                    menu.addAction(action_fix)
                
                menu.addSeparator()
                action_close = QAction("✕ Đóng", menu)
                action_close.triggered.connect(menu.close)
                menu.addAction(action_close)
                
                menu.exec(QCursor.pos())
                
            except Exception as e:
                print(f"[ERROR] Machine card click: {e}")
        
        def change_machine_status(machine_id, new_status):
            """Change machine status"""
            try:
                from PyQt6.QtWidgets import QMessageBox
                from server.app.repositories.computer_repository import ComputerRepository
                
                if not machine_id:
                    QMessageBox.warning(window, "Máy runtime", "Máy này chưa có MAMAY trong database, không thể đổi trạng thái DB.")
                    return

                repo = ComputerRepository()
                success = repo.update_status(machine_id, new_status)
                
                if success:
                    machine_info = repo.get_by_id(machine_id) or {}
                    machine_name = machine_info.get('TENMAY') or machine_info.get('name')
                    if socket_server and machine_name:
                        if new_status == 'KHÓA':
                            socket_server.lock_computer(
                                machine_name,
                                reason="operator",
                                message="May da bi khoa boi quan ly",
                            )
                        elif new_status == 'TRỐNG':
                            socket_server.unlock_computer(machine_name)
                    QMessageBox.information(window, "Thành công", f"Đã cập nhật trạng thái: {new_status}")
                    load_workstations_to_table()
                else:
                    QMessageBox.warning(window, "Lỗi", "Không thể cập nhật trạng thái")
                    
            except Exception as e:
                print(f"[ERROR] Change status: {e}")
        
        def shutdown_machine(machine_data):
            """Tắt máy từ xa"""
            try:
                from PyQt6.QtWidgets import QMessageBox
                
                machine_name = machine_data['name']
                machine_id = machine_data['id']
                
                reply = QMessageBox.question(
                    window, "Xác nhận tắt máy",
                    f"Tắt máy <b>{machine_name}</b>?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No
                )
                
                if reply == QMessageBox.StandardButton.Yes:
                    if socket_server:
                        client_handler = find_connected_client(machine_id, machine_name)
                        if client_handler:
                            sent = client_handler.send_message({
                                'type': 'shutdown',
                                'machine_id': machine_id,
                                'machine_name': machine_name,
                                'timeout': 5,
                                'reason': 'Server yêu cầu tắt máy'
                            })
                            if sent:
                                QMessageBox.information(window, "Thành công", f"Đã gửi lệnh tắt máy {machine_name}")
                            else:
                                QMessageBox.warning(window, "Lỗi", f"Không thể gửi lệnh tới {machine_name}")
                        else:
                            QMessageBox.warning(window, "Máy chưa kết nối", f"Máy {machine_name} chưa online trên socket")
                    else:
                        QMessageBox.warning(window, "Socket chưa chạy", "Socket Server chưa được khởi động")
                        
            except Exception as e:
                print(f"[ERROR] Shutdown: {e}")
        
        def poweron_machine(machine_data):
            """Mở máy từ xa"""
            try:
                from PyQt6.QtWidgets import QMessageBox
                from server.app.repositories.computer_repository import ComputerRepository
                
                machine_name = machine_data['name']
                machine_id = machine_data['id']
                
                repo = ComputerRepository()
                machine_info = repo.get_by_id(machine_id)
                mac_address = machine_info.get('MAC') if machine_info else None
                
                if mac_address:
                    reply = QMessageBox.question(
                        window, "Xác nhận mở máy",
                        f"Mở máy <b>{machine_name}</b>?\nMAC: {mac_address}",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No
                    )
                    
                    if reply == QMessageBox.StandardButton.Yes:
                        try:
                            import socket
                            mac_bytes = bytes.fromhex(mac_address.replace(':', '').replace('-', ''))
                            magic_packet = b'\xff' * 6 + mac_bytes * 16
                            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                            sock.sendto(magic_packet, ('<broadcast>', 9))
                            sock.close()
                            QMessageBox.information(window, "Thành công", f"Đã gửi Wake-on-LAN tới {machine_name}")
                        except Exception as e:
                            QMessageBox.warning(window, "Lỗi", f"Không thể gửi: {e}")
                else:
                    QMessageBox.information(window, "Thông báo", f"Máy {machine_name} chưa có MAC address")
                        
            except Exception as e:
                print(f"[ERROR] Poweron: {e}")

        def _find_active_session_for_machine(machine_data):
            """Find the live session/customer for a machine card or workstation row."""
            try:
                from server.app.repositories.session_repository import SessionRepository

                repo = SessionRepository()
                machine_id = machine_data.get('id') or machine_data.get('machine_id')
                machine_name = str(machine_data.get('name') or machine_data.get('machine_name') or '').strip()
                client_handler = find_connected_client(machine_id, machine_name)
                if not client_handler or not getattr(client_handler, 'authenticated', False):
                    return {}
                socket_session_id = str(getattr(client_handler, 'current_session_id', '') or '').strip()
                socket_customer_id = str(getattr(client_handler, 'current_customer_id', '') or '').strip()

                if machine_id:
                    try:
                        session = repo.get_active_session_by_computer(int(machine_id))
                        session_id = str(session.get('MAPHIEN') or '').strip() if session else ''
                        customer_id = str(session.get('MAKHACHHANG') or '').strip() if session else ''
                        if session and (
                            (socket_session_id and socket_session_id == session_id)
                            or (socket_customer_id and socket_customer_id == customer_id)
                        ):
                            return session
                    except Exception:
                        pass

                if machine_name:
                    wanted = machine_name.upper()
                    for session in repo.get_active_sessions():
                        session_id = str(session.get('MAPHIEN') or '').strip()
                        customer_id = str(session.get('MAKHACHHANG') or '').strip()
                        if str(session.get('TENMAY') or '').strip().upper() == wanted and (
                            (socket_session_id and socket_session_id == session_id)
                            or (socket_customer_id and socket_customer_id == customer_id)
                        ):
                            return session
            except Exception as exc:
                print(f"[MACHINE] Cannot find active session: {exc}")
            return {}

        def _push_customer_balance_to_client(customer_id: int, new_balance: float):
            """Push refreshed balance/time to the client running this customer's active session."""
            if not socket_server:
                return
            try:
                from server.app.services.session_service import SessionService

                active = SessionService().session_repo.get_active_session_by_customer(customer_id)
                if not active:
                    return

                computer_name = str(active.get('TENMAY') or '').strip()
                if not computer_name:
                    return

                start_time = active.get('THOIGIANBATDAU')
                if isinstance(start_time, str):
                    text = start_time.replace('T', ' ')
                    if '.' in text:
                        text = text.split('.', 1)[0]
                    start_time = datetime.fromisoformat(text)
                elapsed = int(max(0, (datetime.now() - start_time).total_seconds()) // 60) if start_time else 0
                price = float(active.get('DONGIAGIO') or 0)
                used_cost = max(0.0, float(active.get('THANHTIEN') or 0))
                remaining_balance = max(0.0, float(new_balance or 0))
                remaining = int(remaining_balance / (price / 60)) if price > 0 and remaining_balance > 0 else 0

                try:
                    socket_server.send_balance_update(computer_name, float(new_balance or 0))
                except Exception:
                    pass
                try:
                    socket_server.send_to_client(computer_name, {
                        'type': 'playtime_update',
                        'elapsed_minutes': elapsed,
                        'used_cost': used_cost,
                        'remaining_balance': remaining_balance,
                        'remaining_minutes': remaining,
                    })
                except Exception:
                    pass
            except Exception as exc:
                print(f"[MACHINE] Cannot push balance update to client: {exc}")

        def recharge_machine_customer(machine_data):
            """Nạp tiền cho tài khoản đang chơi tại máy được click chuột phải."""
            try:
                from PyQt6.QtWidgets import QMessageBox, QInputDialog
                from server.app.repositories.customer_repository import CustomerRepository
                from server.app.services.customer_service import CustomerService

                machine_name = machine_data.get('name') or machine_data.get('machine_name') or 'Máy trạm'
                session = _find_active_session_for_machine(machine_data)
                customer_id = machine_data.get('customer_id') or session.get('MAKHACHHANG')
                if not customer_id:
                    QMessageBox.warning(
                        window,
                        "Chưa có tài khoản",
                        f"{machine_name} chưa có tài khoản đang chơi nên không thể nạp theo máy."
                    )
                    return

                cust_repo = CustomerRepository()
                customer = cust_repo.get_by_id(customer_id)
                if not customer:
                    QMessageBox.warning(window, "Không tìm thấy", f"Không tìm thấy tài khoản #{customer_id}.")
                    return
                if customer.get('TRANGTHAI') == 'KHÓA':
                    QMessageBox.warning(window, "Tài khoản bị khóa", "Tài khoản đang bị khóa, không thể nạp tiền.")
                    return

                customer_name = (
                    customer.get('TENKHACHHANG')
                    or customer.get('HOTEN')
                    or session.get('TENKHACHHANG')
                    or f"KH#{customer_id}"
                )
                current_balance = float(customer.get('SODU') or 0)
                amount, ok = QInputDialog.getDouble(
                    window,
                    "Nạp tiền theo máy",
                    (
                        f"Nạp cho tài khoản đang chơi tại {machine_name}\n"
                        f"{customer_name} (#{customer_id})\n"
                        f"Số dư hiện tại: {current_balance:,.0f} đ\n\n"
                        "Số tiền nạp:"
                    ),
                    10000,
                    1000,
                    1000000000,
                    0,
                )
                if not ok:
                    return

                result = CustomerService().update_balance(
                    int(customer_id),
                    float(amount),
                    f"TIỀN MẶT - Nạp tại {machine_name}",
                )
                if result.get('status') == 'success':
                    updated_customer = result.get('data') or {}
                    new_balance = float(updated_customer.get('SODU') or (current_balance + amount))
                    _push_customer_balance_to_client(int(customer_id), new_balance)
                    QMessageBox.information(
                        window,
                        "Nạp tiền thành công",
                        f"Đã nạp {amount:,.0f} đ cho {customer_name} tại {machine_name}."
                    )
                    try:
                        load_workstations_to_table()
                    except Exception as exc:
                        print(f"[MACHINE] Cannot refresh workstations after recharge: {exc}")
                    try:
                        refresh_realtime_tables()
                    except Exception as exc:
                        print(f"[MACHINE] Cannot refresh realtime tables after recharge: {exc}")
                    try:
                        reload_customer_table()
                    except Exception:
                        pass
                    try:
                        _set_today_revenue_labels()
                    except Exception:
                        pass
                else:
                    QMessageBox.warning(window, "Nạp tiền thất bại", result.get('message', 'Không thể nạp tiền.'))
            except Exception as e:
                print(f"[ERROR] Recharge machine customer: {e}")
                try:
                    QtWidgets.QMessageBox.warning(window, "Lỗi", f"Không thể nạp tiền theo máy: {e}")
                except Exception:
                    pass
        
        # ==================== LOAD WORKSTATIONS ====================
        def _workstation_sort_key(ws):
            name = str(ws.get('TENMAY') or '')
            digits = ''.join(ch for ch in name if ch.isdigit())
            return (name.rstrip('0123456789'), int(digits) if digits else 0, name)

        def _connection_display(ws):
            socket_known = 'SOCKET_ONLINE' in ws
            online = bool(ws.get('SOCKET_ONLINE'))
            if online:
                return 'ONLINE'
            if socket_known or ws.get('TRANGTHAI') == 'MẤT KẾT NỐI':
                return 'MẤT KẾT NỐI'
            return 'CHƯA KẾT NỐI'

        def _display_status(ws):
            base_status = ws.get('TRANGTHAI') or 'TRỐNG'
            conn_status = _connection_display(ws)
            if conn_status == 'ONLINE':
                return f"{base_status} / ONLINE"
            if conn_status == 'MẤT KẾT NỐI':
                return 'MẤT KẾT NỐI'
            return f"{base_status} / CHƯA KẾT NỐI"

        def _is_workstation_in_use(ws):
            """Máy chỉ được tính là đang dùng khi client online và có phiên active."""
            return (
                _connection_display(ws) == 'ONLINE'
                and ws.get('TRANGTHAI') == 'ĐANG SỬ DỤNG'
            )

        def _has_playing_customer(ws):
            """Khách đang chơi là phiên live có thông tin khách hàng."""
            return (
                _is_workstation_in_use(ws)
                and bool(ws.get('MAKHACHHANG'))
            )

        def _dashboard_money(value):
            try:
                return f"{float(value or 0):,.0f} đ"
            except Exception:
                return f"{value or 0} đ"

        def _load_today_revenue():
            try:
                from server.app.repositories.invoice_repository import InvoiceRepository

                invoice_repo = InvoiceRepository()
                revenue_data = invoice_repo.get_revenue_by_date(datetime.now().strftime('%Y-%m-%d'))
                if not revenue_data:
                    return 0.0
                return float(revenue_data.get('TONGDOANHTHU', revenue_data.get('total', 0)) or 0)
            except Exception as exc:
                print(f"[WARN] Could not get today revenue: {exc}")
                return 0.0

        def _set_today_revenue_labels(today_revenue=None):
            if today_revenue is None:
                today_revenue = _load_today_revenue()
            money_plain = f"{float(today_revenue or 0):,.0f} VNĐ"
            labels = {
                "dashValueRevenueToday": _dashboard_money(today_revenue),
                "valueRevenueToday": money_plain,
                "valueDailyRevenue": money_plain,
            }
            for label_name, value in labels.items():
                label = window.findChild(QtWidgets.QLabel, label_name)
                if label:
                    label.setText(str(value))
            return today_revenue

        def _dashboard_datetime(value):
            if not value:
                return "-"
            try:
                if hasattr(value, "strftime"):
                    return to_vietnam_time(value).strftime("%H:%M")
                text = str(value).replace("T", " ")
                if "." in text:
                    text = text.split(".", 1)[0]
                try:
                    dt = datetime.fromisoformat(text)
                    return to_vietnam_time(dt).strftime("%H:%M")
                except:
                    try:
                        dt = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
                        return to_vietnam_time(dt).strftime("%H:%M")
                    except:
                        pass
                return text[-8:-3] if len(text) >= 16 else text
            except Exception:
                return str(value)

        def _dashboard_parse_datetime(value):
            if not value:
                return None
            if hasattr(value, "timestamp"):
                return to_vietnam_time(value).replace(tzinfo=None)
            try:
                text = str(value).replace("T", " ")
                if "." in text:
                    text = text.split(".", 1)[0]
                dt = datetime.fromisoformat(text)
                return to_vietnam_time(dt).replace(tzinfo=None)
            except Exception:
                try:
                    dt = datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
                    return to_vietnam_time(dt).replace(tzinfo=None)
                except Exception:
                    return None

        def _dashboard_status_pending(status):
            text = str(status or "").upper()
            return any(token in text for token in ["GỌI", "GOI", "CHỜ", "CHO", "PENDING", "ORDER"])

        def _dashboard_item_role(offset=0):
            role = QtCore.Qt.ItemDataRole.UserRole
            role_value = getattr(role, "value", None)
            if role_value is None:
                role_value = int(role)
            return role_value + offset

        def _dashboard_table_item(value, color=None):
            item = QtWidgets.QTableWidgetItem(str(value if value is not None else ""))
            item.setFlags(item.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
            if color:
                item.setForeground(QColor(color))
            return item

        def _set_dashboard_label(name, text, color=None):
            label = window.findChild(QtWidgets.QLabel, name)
            if not label:
                return
            label.setText(str(text))
            label.setWordWrap(True)
            if color:
                label.setStyleSheet(
                    f"background:#F8FBFF;color:{color};border-radius:8px;padding:8px;font-weight:700;"
                )

        def _load_dashboard_service_orders(limit=8):
            try:
                from server.app.repositories.service_repository import ServiceOrderRepository
                repo = ServiceOrderRepository()
                orders = repo.get_all()
                enriched = []
                for order in orders[:limit]:
                    row = dict(order)
                    order_id = row.get("MADONDICHVU")
                    names = []
                    quantity = 0
                    if order_id:
                        try:
                            for detail in repo.get_details(order_id):
                                name = detail.get("TENDICHVU") or f"DV {detail.get('MADICHVU', '')}"
                                qty = int(detail.get("SOLUONG") or 0)
                                quantity += qty
                                names.append(f"{name} x{qty}" if qty else str(name))
                        except Exception as detail_error:
                            print(f"[WARN] Could not get service order details: {detail_error}")
                    row["_ITEM_NAMES"] = ", ".join(names[:2]) + ("..." if len(names) > 2 else "")
                    row["_ITEM_QTY"] = quantity
                    enriched.append(row)
                return enriched
            except Exception as e:
                print(f"[WARN] Could not load dashboard service orders: {e}")
                return []

        def _update_dashboard_recent_services(orders):
            table = window.findChild(QtWidgets.QTableWidget, "tableRecentServices")
            if not table:
                return
            table.setColumnCount(6)
            table.setHorizontalHeaderLabels(["Máy", "Dịch vụ", "SL", "Trạng thái", "Tổng tiền", "Thời gian"])
            table.setRowCount(len(orders))

            status_colors = {
                "ĐÃ GỌI": "#C2410C",
                "ĐÃ GIAO": "#0369A1",
                "ĐÃ THANH TOÁN": "#15803D",
                "ĐÃ HỦY": "#6B7280",
            }
            for row, order in enumerate(orders):
                status = order.get("TRANGTHAI", "")
                color = next((value for key, value in status_colors.items() if key in str(status)), None)
                values = [
                    order.get("TENMAY") or order.get("MAMAY") or "-",
                    order.get("_ITEM_NAMES") or f"Đơn #{order.get('MADONDICHVU', '')}",
                    order.get("_ITEM_QTY") or "-",
                    status or "-",
                    _dashboard_money(order.get("TONGTIEN", 0)),
                    _dashboard_datetime(order.get("THOIGIANGOI")),
                ]
                for col, value in enumerate(values):
                    item = _dashboard_table_item(value, color if col == 3 else None)
                    item.setData(_dashboard_item_role(), order.get("MADONDICHVU"))
                    item.setData(_dashboard_item_role(1), status)
                    item.setData(_dashboard_item_role(2), order.get("_ITEM_NAMES") or "")
                    table.setItem(row, col, item)
            table.resizeColumnsToContents()
            if not table.property("_recentServiceContextConnected"):
                table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
                table.customContextMenuRequested.connect(_show_recent_service_context_menu)
                table.setProperty("_recentServiceContextConnected", True)

        def _recent_service_order_from_row(table, row):
            if not table or row < 0:
                return None, "", ""
            item = table.item(row, 0)
            if not item:
                return None, "", ""
            order_id = item.data(_dashboard_item_role())
            status = item.data(_dashboard_item_role(1)) or ""
            item_names = item.data(_dashboard_item_role(2)) or ""
            try:
                order_id = int(order_id)
            except (TypeError, ValueError):
                order_id = None
            return order_id, str(status), str(item_names)

        def _mark_recent_service_delivered(order_id, item_names=""):
            if not order_id:
                return
            label = f"đơn #{order_id}"
            if item_names:
                label = f"{label} ({item_names})"
            answer = QtWidgets.QMessageBox.question(
                window,
                "Xác nhận giao đơn",
                f"Xác nhận đã giao xong {label} cho khách?",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.Yes,
            )
            if answer != QtWidgets.QMessageBox.StandardButton.Yes:
                return
            try:
                from server.app.services.service_order_service import ServiceOrderService
                result = ServiceOrderService().mark_delivered(order_id)
                if result.get("status") != "success":
                    QtWidgets.QMessageBox.warning(
                        window,
                        "Không cập nhật được",
                        result.get("message", "Không đánh dấu được đơn đã giao."),
                    )
                    return
                window.statusBar().showMessage(f"Đã xác nhận giao xong đơn #{order_id}", 6000)
                load_workstations_to_table()
                refresh_realtime_tables()
                _set_today_revenue_labels()
            except Exception as exc:
                QtWidgets.QMessageBox.warning(window, "Lỗi", f"Không cập nhật được đơn: {exc}")

        def _show_recent_service_context_menu(pos):
            table = window.findChild(QtWidgets.QTableWidget, "tableRecentServices")
            if not table:
                return
            item = table.itemAt(pos)
            if not item:
                return
            row = item.row()
            order_id, status, item_names = _recent_service_order_from_row(table, row)
            if not order_id:
                return

            menu = QtWidgets.QMenu(table)
            action_done = menu.addAction(f"Xác nhận đã giao đơn #{order_id}")
            action_done.setEnabled(_dashboard_status_pending(status))
            if not _dashboard_status_pending(status):
                action_done.setText(f"Đơn #{order_id} không còn đang chờ")

            chosen = menu.exec(table.viewport().mapToGlobal(pos))
            if chosen == action_done and action_done.isEnabled():
                _mark_recent_service_delivered(order_id, item_names)

        def _update_dashboard_alerts(workstations, orders):
            alerts = []
            now = datetime.now()

            for ws in workstations:
                if ws.get("TRANGTHAI") != "ĐANG SỬ DỤNG":
                    continue
                try:
                    balance = float(ws.get("SODUKHACHHANG") or 0)
                    temp_cost = float(ws.get("TIENTAMTINH") or ws.get("TAMTINH") or 0)
                    hourly_rate = float(ws.get("DONGIAGIO") or 0)
                except Exception:
                    continue
                five_min_cost = hourly_rate / 12 if hourly_rate > 0 else 0
                remaining = balance - temp_cost
                if balance > 0 and remaining <= max(five_min_cost, 0):
                    alerts.append((
                        f"{ws.get('TENMAY', 'Máy')} sắp hết tiền, còn khoảng {_dashboard_money(max(remaining, 0))}",
                        "#92400E",
                    ))

            for order in orders:
                if not _dashboard_status_pending(order.get("TRANGTHAI")):
                    continue
                created = _dashboard_parse_datetime(order.get("THOIGIANGOI"))
                age_minutes = int((now - created).total_seconds() // 60) if created else 0
                if age_minutes >= 10:
                    alerts.append((
                        f"Đơn #{order.get('MADONDICHVU')} tại {order.get('TENMAY') or 'máy'} chờ {age_minutes} phút",
                        "#C2410C",
                    ))

            offline = [w for w in workstations if _connection_display(w) == "MẤT KẾT NỐI"]
            if offline:
                names = ", ".join(str(w.get("TENMAY", "")) for w in offline[:3])
                alerts.append((f"{len(offline)} máy mất kết nối: {names}", "#991B1B"))

            if not alerts:
                alerts.append(("Không có cảnh báo sắp tới hạn.", "#15803D"))

            label_names = ["alertPC04", "alertPC03", "alertCustomerBalance", "alertServiceOrder", "alertLowStock"]
            for idx, label_name in enumerate(label_names):
                label = window.findChild(QtWidgets.QLabel, label_name)
                if not label:
                    continue
                if idx < len(alerts):
                    text, color = alerts[idx]
                    _set_dashboard_label(label_name, text, color)
                    label.setVisible(True)
                else:
                    label.setVisible(False)

        def _update_dashboard_activity(workstations, orders):
            # Each entry is (sort_key, display_text)
            events = []

            # Active sessions
            active = [w for w in workstations if w.get("TRANGTHAI") == "ĐANG SỬ DỤNG"]
            for ws in active[:4]:
                customer = ws.get("TENKHACHHANG") or "Khách"
                t = ws.get('THOIGIANBATDAU')
                sort_key = _dashboard_parse_datetime(t) or datetime.min
                events.append((sort_key, f"{_dashboard_datetime(t)} - {customer} đang chơi tại {ws.get('TENMAY', '-')}"))

            # Service orders
            for order in orders[:4]:
                t = order.get('THOIGIANGOI')
                sort_key = _dashboard_parse_datetime(t) or datetime.min
                events.append((sort_key, f"{_dashboard_datetime(t)} - Đơn #{order.get('MADONDICHVU')} {order.get('TRANGTHAI', '')} tại {order.get('TENMAY') or '-'}"))

            # Recharge events from system log (today only)
            try:
                from server.app.repositories.log_repository import LogRepository
                log_repo = LogRepository()
                recharge_logs = log_repo.get_by_action(LogRepository.ACTION_RECHARGE, limit=5)
                log_repo.close()
                for log in recharge_logs:
                    t = log.get('THOIGIAN')
                    sort_key = _dashboard_parse_datetime(t) or datetime.min
                    content = log.get('NOIDUNG') or 'Nạp tiền'
                    events.append((sort_key, f"{_dashboard_datetime(t)} - 💰 {content}"))
            except Exception as _e:
                print(f"[ACTIVITY] Cannot load recharge logs: {_e}")

            # Sort newest first
            events.sort(key=lambda x: x[0], reverse=True)
            lines = [text for _, text in events[:8]]

            if not lines:
                lines = ["Chưa có hoạt động mới trong ca hiện tại."]

            _set_dashboard_label("activityList", "\n".join(lines), "#1F2937")

        def _update_dashboard_shift_summary(workstations, orders, today_revenue):
            pending_orders = sum(1 for order in orders if _dashboard_status_pending(order.get("TRANGTHAI")))
            delivered_orders = sum(1 for order in orders if "GIAO" in str(order.get("TRANGTHAI", "")).upper())
            online_count = sum(1 for ws in workstations if _connection_display(ws) == "ONLINE")
            offline_count = sum(1 for ws in workstations if _connection_display(ws) == "MẤT KẾT NỐI")

            summary = (
                f"Online: {online_count}\n"
                f"Mất kết nối: {offline_count}\n"
                f"Đơn gần đây: {len(orders)}\n"
                f"Đơn đang chờ: {pending_orders}\n"
                f"Đơn đã giao: {delivered_orders}\n"
                f"Doanh thu hôm nay: {_dashboard_money(today_revenue)}"
            )
            _set_dashboard_label("labelRevenueChartFake", summary, "#003B73")

        def _merge_workstations_with_runtime(db_workstations):
            """Ghép dữ liệu MAYTRAM với socket clients để UI luôn thấy máy đang online/offline."""
            sync_runtime_clients_from_socket()
            
            # Lấy thông tin phiên chơi đang hoạt động
            active_sessions = {}
            try:
                from datetime import datetime
                from server.app.repositories.session_repository import SessionRepository
                playtime_repo = SessionRepository()
                sessions = playtime_repo.get_active_sessions()
                for session in sessions:
                    tenmay = session.get('TENMAY') or ''
                    if tenmay:
                        active_sessions[tenmay] = {
                            'MAPHIEN': session.get('MAPHIEN', ''),
                            'MAMAY': session.get('MAMAY', ''),
                            'MAKHACHHANG': session.get('MAKHACHHANG', ''),
                            'TENKHACHHANG': session.get('TENKHACHHANG', ''),
                            'THOIGIANBATDAU': session.get('THOIGIANBATDAU', ''),
                            'THOILUONG': session.get('THOILUONG', ''),
                            'TAMTINH': session.get('TAMTINH', ''),
                            'TIENTAMTINH': session.get('TIENTAMTINH', ''),
                            'THANHTIEN': session.get('THANHTIEN', ''),
                            'DONGIAGIO': session.get('DONGIAGIO', ''),
                            'SODUKHACHHANG': session.get('SODUKHACHHANG', ''),
                        }
            except Exception as e:
                print(f"[WARN] Could not get active sessions: {e}")

            merged = {}
            for raw_ws in db_workstations:
                ws = dict(raw_ws)
                name = str(ws.get('TENMAY') or '').strip()
                if name:
                    merged[name] = ws
                    # Cập nhật thông tin phiên chơi nếu máy đang có phiên hoạt động
                    if name in active_sessions:
                        session_info = active_sessions[name]
                        ws['MAPHIEN'] = session_info.get('MAPHIEN', '')
                        ws['TENKHACHHANG'] = session_info.get('TENKHACHHANG', '')
                        ws['MAKHACHHANG'] = session_info.get('MAKHACHHANG', '')
                        ws['THOIGIANBATDAU'] = session_info.get('THOIGIANBATDAU', '')
                        ws['THOILUONG'] = session_info.get('THOILUONG', '')
                        ws['TAMTINH'] = session_info.get('TAMTINH', '')
                        ws['TIENTAMTINH'] = session_info.get('TIENTAMTINH', '')
                        ws['THANHTIEN'] = session_info.get('THANHTIEN', '')
                        ws['DONGIAGIO'] = session_info.get('DONGIAGIO', '')
                        ws['SODUKHACHHANG'] = session_info.get('SODUKHACHHANG', '')
                        ws['_HAS_ACTIVE_SESSION'] = True

            for name, info in runtime_clients.items():
                if not name:
                    continue
                online = bool(info.get('online'))
                if name in merged:
                    ws = merged[name]
                    ws['SOCKET_ONLINE'] = online
                    ws['SOCKET_COMPUTER_ID'] = info.get('computer_id')
                    ws['SOCKET_AUTHENTICATED'] = bool(info.get('authenticated'))
                    ws['SOCKET_SESSION_ID'] = info.get('session_id')
                    ws['SOCKET_CUSTOMER_ID'] = info.get('customer_id')
                    ws['SOCKET_CUSTOMER_NAME'] = info.get('customer_name')
                    ws['IPMAY'] = info.get('address') or ws.get('IPMAY') or ''
                    ws['LAST_SEEN'] = info.get('last_seen')
                else:
                    merged[name] = {
                        'MAMAY': info.get('computer_id') or '',
                        'TENMAY': name,
                        'LOAIMAY': 'CLIENT',
                        'TRANGTHAI': 'TRỐNG',
                        'VITRI': 'Radmin VPN',
                        'GHICHU': 'Runtime socket client; chưa có trong MAYTRAM',
                        'IPMAY': info.get('address') or '',
                        'SOCKET_ONLINE': online,
                        'SOCKET_COMPUTER_ID': info.get('computer_id'),
                        'SOCKET_AUTHENTICATED': bool(info.get('authenticated')),
                        'SOCKET_SESSION_ID': info.get('session_id'),
                        'SOCKET_CUSTOMER_ID': info.get('customer_id'),
                        'SOCKET_CUSTOMER_NAME': info.get('customer_name'),
                        'LAST_SEEN': info.get('last_seen'),
                        '_runtime_only': True,
                    }

            for ws in merged.values():
                original_status = ws.get('TRANGTHAI') or 'TRỐNG'
                if original_status in ('BẢO TRÌ', 'KHÓA'):
                    continue

                name = str(ws.get('TENMAY') or '').strip()
                session_info = active_sessions.get(name) or {}
                is_online = bool(ws.get('SOCKET_ONLINE'))
                socket_session_id = str(ws.get('SOCKET_SESSION_ID') or '').strip()
                socket_customer_id = str(ws.get('SOCKET_CUSTOMER_ID') or '').strip()
                db_session_id = str(session_info.get('MAPHIEN') or ws.get('MAPHIEN') or '').strip()
                db_customer_id = str(session_info.get('MAKHACHHANG') or ws.get('MAKHACHHANG') or '').strip()
                has_live_logged_in_session = (
                    is_online
                    and bool(ws.get('SOCKET_AUTHENTICATED'))
                    and bool(session_info)
                    and (
                        (socket_session_id and db_session_id and socket_session_id == db_session_id)
                        or (socket_customer_id and db_customer_id and socket_customer_id == db_customer_id)
                    )
                )
                if has_live_logged_in_session:
                    ws['MAPHIEN'] = session_info.get('MAPHIEN', '')
                    ws['TENKHACHHANG'] = session_info.get('TENKHACHHANG', '')
                    ws['MAKHACHHANG'] = session_info.get('MAKHACHHANG', '')
                    ws['THOIGIANBATDAU'] = session_info.get('THOIGIANBATDAU', '')
                    ws['THOILUONG'] = session_info.get('THOILUONG', '')
                    ws['TAMTINH'] = session_info.get('TAMTINH', '')
                    ws['TIENTAMTINH'] = session_info.get('TIENTAMTINH', '')
                    ws['THANHTIEN'] = session_info.get('THANHTIEN', '')
                    ws['DONGIAGIO'] = session_info.get('DONGIAGIO', '')
                    ws['SODUKHACHHANG'] = session_info.get('SODUKHACHHANG', '')
                    ws['_HAS_ACTIVE_SESSION'] = True
                    ws['TRANGTHAI'] = 'ĐANG SỬ DỤNG'
                else:
                    # DB can keep stale MAYTRAM/PHIENCHOI rows after the
                    # server or client was closed. The dashboard is a live
                    # operations view, so a machine only renders in-use after
                    # the current socket has authenticated into that session.
                    ws['TRANGTHAI'] = 'TRỐNG'
                    ws['_HAS_ACTIVE_SESSION'] = False
                    for key in (
                        'TENKHACHHANG',
                        'MAPHIEN',
                        'MAKHACHHANG',
                        'THOIGIANBATDAU',
                        'THOILUONG',
                        'TAMTINH',
                        'TIENTAMTINH',
                        'THANHTIEN',
                        'DONGIAGIO',
                        'SODUKHACHHANG',
                    ):
                        ws[key] = ''

            return sorted(merged.values(), key=_workstation_sort_key)

        def _find_workstation_page_content():
            stacked = window.findChild(QtWidgets.QStackedWidget, "stackedWidgetPages")
            page_content = None
            if stacked:
                scroll_area = stacked.findChild(QtWidgets.QScrollArea, "pageWorkstation")
                if scroll_area:
                    page_content = scroll_area.widget()
            return page_content or window

        def _update_workstation_table(workstations):
            table = window.findChild(QtWidgets.QTableWidget, "tableWorkstations")
            if not table:
                return

            table.setRowCount(len(workstations))
            table.setColumnCount(10)
            headers = [
                "Mã máy", "Tên máy", "Loại máy", "Trạng thái", "Khách đang chơi",
                "Giờ bắt đầu", "Thời lượng", "Tạm tính", "IP", "Thao tác"
            ]
            table.setHorizontalHeaderLabels(headers)

            for row, ws in enumerate(workstations):
                status_text = _display_status(ws)
                connection_text = _connection_display(ws)
                machine_data = {
                    'id': ws.get('MAMAY'),
                    'name': ws.get('TENMAY', ''),
                    'status': ws.get('TRANGTHAI', 'TRỐNG'),
                    'display_status': status_text,
                    'socket_online': connection_text == 'ONLINE',
                    'type': ws.get('LOAIMAY', ''),
                    'position': ws.get('VITRI', ''),
                    'ip': ws.get('IPMAY') or '',
                    'session_id': ws.get('MAPHIEN'),
                    'customer_id': ws.get('MAKHACHHANG'),
                    'customer_name': ws.get('TENKHACHHANG'),
                    'balance': ws.get('SODUKHACHHANG'),
                }
                values = [
                    ws.get('MAMAY', ''),
                    ws.get('TENMAY', ''),
                    ws.get('LOAIMAY', ''),
                    status_text,
                    ws.get('TENKHACHHANG') or '-',
                    ws.get('THOIGIANBATDAU') or '-',
                    ws.get('THOILUONG') or '-',
                    ws.get('TAMTINH') or '-',
                    ws.get('IPMAY') or '-',
                    'Socket online' if connection_text == 'ONLINE' else connection_text,
                ]

                for col, value in enumerate(values):
                    item = QtWidgets.QTableWidgetItem(str(value))
                    item.setFlags(item.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
                    item.setData(_dashboard_item_role(20), machine_data)
                    if connection_text == 'ONLINE':
                        item.setForeground(QColor('#15803D'))
                    elif connection_text == 'MẤT KẾT NỐI':
                        item.setForeground(QColor('#991B1B'))
                    table.setItem(row, col, item)

            table.resizeColumnsToContents()
            if not getattr(table, "_workstationContextConnected", False):
                def show_workstation_context_menu(point):
                    row = table.rowAt(point.y())
                    if row < 0:
                        selected = table.selectionModel().selectedRows()
                        row = selected[0].row() if selected else -1
                    if row < 0:
                        return
                    table.selectRow(row)
                    item = table.item(row, 0)
                    machine_data = item.data(_dashboard_item_role(20)) if item else None
                    if machine_data:
                        on_machine_card_clicked(machine_data)

                table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
                table.customContextMenuRequested.connect(show_workstation_context_menu)
                table._workstationContextConnected = True

            empty_label = window.findChild(QtWidgets.QLabel, "labelWorkstationEmpty")
            if empty_label:
                empty_label.setVisible(len(workstations) == 0)
            loading_label = window.findChild(QtWidgets.QLabel, "labelWorkstationLoading")
            if loading_label:
                loading_label.setVisible(False)

        def _update_workstation_badges(workstations):
            page_content = _find_workstation_page_content()
            grid_layout = page_content.findChild(QtWidgets.QGridLayout, "machineBadgeGrid")
            if not grid_layout:
                grid_layout = window.findChild(QtWidgets.QGridLayout, "machineBadgeGrid")
            if not grid_layout:
                # Tên cũ trong code trước đây, giữ fallback để không vỡ UI nếu file .ui khác.
                grid_layout = page_content.findChild(QtWidgets.QGridLayout, "gridMachineBadges")
            if not grid_layout:
                grid_layout = window.findChild(QtWidgets.QGridLayout, "gridMachineBadges")
            if not grid_layout:
                print("[WARN] Không tìm thấy machineBadgeGrid trong trang Quản lý máy")
                return

            while grid_layout.count():
                child = grid_layout.takeAt(0)
                if child.widget():
                    child.widget().deleteLater()
            
            # DO NOT generate workstation page cards here anymore as requested ("còn ở bên quản lý máy trạm sẽ cho hiển thị danh sach thôi")

        def _update_dashboard_workstation_badges(workstations):
            grid_layout = getattr(window, 'dashboard_grid', None)
            if not grid_layout:
                grid_layout = window.findChild(QtWidgets.QGridLayout, "dashboardMachineBadgeGrid")
            if not grid_layout:
                return

            while grid_layout.count():
                child = grid_layout.takeAt(0)
                if child.widget():
                    child.widget().deleteLater()

            # Ensure container frame itself is visible
            if hasattr(window, 'dashboard_machine_container') and window.dashboard_machine_container:
                window.dashboard_machine_container.show()

            # Fetch active session data to enrich badge cards with balance/time info
            _active_session_map = {}  # TENMAY (upper) -> session dict
            try:
                from server.app.services.session_service import SessionService
                _sess_result = SessionService().get_all_active_sessions()
                for _s in (_sess_result.get('data', []) if _sess_result.get('status') == 'success' else []):
                    _key = str(_s.get('TENMAY') or '').strip().upper()
                    if _key:
                        _active_session_map[_key] = _s
            except Exception:
                pass

            # Fetch customer balances for active sessions
            _cust_sodu_map = {}  # MAKHACHHANG -> SODU
            try:
                from server.app.repositories.customer_repository import CustomerRepository
                for _s in _active_session_map.values():
                    _makh = _s.get('MAKHACHHANG')
                    if _makh and _makh not in _cust_sodu_map:
                        _c = CustomerRepository().get_by_id(_makh)
                        if _c:
                            _cust_sodu_map[_makh] = float(_c.get('SODU') or 0)
            except Exception:
                pass

            status_styles = {
                'TRỐNG': {'bg': '#ffffff', 'border': '#0369A1', 'header': '#E0F2FE', 'text': '#0369A1', 'icon': '🟢'},
                'ĐANG SỬ DỤNG': {'bg': '#ffffff', 'border': '#15803D', 'header': '#DCFCE7', 'text': '#15803D', 'icon': '🔴'},
                'BẢO TRÌ': {'bg': '#ffffff', 'border': '#C2410C', 'header': '#FFEDD5', 'text': '#C2410C', 'icon': '🟡'},
                'KHÓA': {'bg': '#ffffff', 'border': '#6B7280', 'header': '#F3F4F6', 'text': '#6B7280', 'icon': '⚫'},
                'MẤT KẾT NỐI': {'bg': '#ffffff', 'border': '#991B1B', 'header': '#FEE2E2', 'text': '#991B1B', 'icon': '🔌'},
                'CHƯA KẾT NỐI': {'bg': '#ffffff', 'border': '#9CA3AF', 'header': '#F3F4F6', 'text': '#4B5563', 'icon': '⚪'},
            }

            cols = 5
            for idx, ws in enumerate(workstations):
                row = idx // cols
                col = idx % cols

                machine_name = ws.get('TENMAY', '')
                base_status = ws.get('TRANGTHAI', 'TRỐNG')
                connection_text = _connection_display(ws)
                display_status = _display_status(ws)
                loaimay = ws.get('LOAIMAY', 'THƯỜNG')
                ip_text = ws.get('IPMAY') or ''
                vitri = ws.get('VITRI', '')

                style_key = base_status
                if connection_text == 'MẤT KẾT NỐI':
                    style_key = 'MẤT KẾT NỐI'
                elif connection_text == 'CHƯA KẾT NỐI':
                    style_key = 'CHƯA KẾT NỐI'
                style = status_styles.get(style_key, status_styles['TRỐNG'])

                # Gather session time & balance for active machines from session map
                _ws_name_key = str(machine_name or '').strip().upper()
                _sess_data = _active_session_map.get(_ws_name_key, {})
                elapsed_min = int(_sess_data.get('THOIGIANPHUT') or 0)
                price_per_hour = float(_sess_data.get('DONGIAGIO') or 0)
                _makh = _sess_data.get('MAKHACHHANG')
                sodu = _cust_sodu_map.get(_makh, _sess_data.get('SODUKHACHHANG') or 0) if _makh else (_sess_data.get('SODUKHACHHANG') or 0)
                sodu = float(sodu or 0)
                temp_cost = float(_sess_data.get('TIENTAMTINH') or _sess_data.get('TAMTINH') or 0)
                used_cost = max(0.0, float(_sess_data.get('THANHTIEN') or 0))
                if used_cost <= 0:
                    used_cost = max(temp_cost, 0)
                remaining_balance = max(0.0, sodu)

                # Remaining minutes the customer can still afford
                remaining_min = 0
                if price_per_hour > 0 and remaining_balance > 0:
                    remaining_min = int(remaining_balance / (price_per_hour / 60))

                is_active = (base_status == 'ĐANG SỬ DỤNG')
                is_low = is_active and remaining_min <= 15 and remaining_min > 0
                is_critical = is_active and remaining_min <= 5 and remaining_min > 0
                is_out = is_active and remaining_balance <= 0

                # Override card border/header for low-time warning
                card_border = style['border']
                card_header_bg = style['header']
                card_header_color = style['text']
                if is_out:
                    card_border = '#7F1D1D'
                    card_header_bg = '#FEE2E2'
                    card_header_color = '#7F1D1D'
                elif is_critical:
                    card_border = '#C2410C'
                    card_header_bg = '#FFEDD5'
                    card_header_color = '#C2410C'
                elif is_low:
                    card_border = '#B45309'
                    card_header_bg = '#FEF3C7'
                    card_header_color = '#92400E'

                card = QtWidgets.QFrame()
                card_height = 130 if is_active else 96
                card.setFixedSize(150, card_height)
                card.setStyleSheet(
                    f"QFrame {{ background-color: {style['bg']}; border: 2px solid {card_border}; border-radius: 8px; }}"
                )

                card_layout = QtWidgets.QVBoxLayout(card)
                card_layout.setContentsMargins(2, 2, 2, 2)
                card_layout.setSpacing(0)

                # Warning icon prefix
                warn_prefix = ''
                if is_out:
                    warn_prefix = '🚫 '
                elif is_critical:
                    warn_prefix = '⚠️ '
                elif is_low:
                    warn_prefix = '🔔 '

                header = QtWidgets.QLabel()
                header.setText(f"{warn_prefix}{style['icon']} {machine_name}")
                header.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
                header.setStyleSheet(
                    f"QLabel {{ background-color: {card_header_bg}; color: {card_header_color}; "
                    "border-radius: 6px 6px 0 0; padding: 6px 4px; font-size: 12px; font-weight: bold; }}"
                )
                header.setFixedHeight(30)
                card_layout.addWidget(header)

                # Build info lines
                if is_active:
                    elapsed_h = elapsed_min // 60
                    elapsed_m = elapsed_min % 60
                    elapsed_str = f"{elapsed_h:02d}:{elapsed_m:02d}"
                    sodu_str = f"{float(sodu):,.0f}đ"
                    sodu_str = f"{remaining_balance:,.0f}đ"
                    if is_out:
                        time_line = "<span style='color:#7F1D1D;font-weight:bold;'>HẾT TIỀN</span>"
                    elif is_critical:
                        time_line = f"<span style='color:#C2410C;font-weight:bold;'>Còn ~{remaining_min} phút</span>"
                    elif is_low:
                        time_line = f"<span style='color:#92400E;'>Còn ~{remaining_min} phút</span>"
                    else:
                        time_line = f"<span style='color:#374151;'>Còn ~{remaining_min} phút</span>"

                    info_html = (
                        f"<div style='font-size:10px; text-align:center;'>"
                        f"{display_status}<br/>"
                        f"⏱ {elapsed_str} | 💰 {sodu_str}<br/>"
                        f"{time_line}"
                        f"</div>"
                    )
                else:
                    info_html = (
                        "<div style='font-size:10px; color:#374151; text-align:center;'>"
                        f"{loaimay}<br/><b>{display_status}</b><br/>"
                        f"{ip_text or vitri or connection_text}"
                        "</div>"
                    )

                if not is_active:
                    _sess_data = {}
                    _makh = None
                    sodu = 0

                info = QtWidgets.QLabel()
                info.setText(info_html)
                info.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
                info.setStyleSheet("QLabel { background-color: #ffffff; padding: 4px; border-radius: 0 0 6px 6px; }")
                info.setWordWrap(True)
                card_layout.addWidget(info)

                machine_data = {
                    'id': ws.get('MAMAY'),
                    'name': machine_name,
                    'status': base_status,
                    'display_status': display_status,
                    'socket_online': connection_text == 'ONLINE',
                    'type': loaimay,
                    'position': vitri,
                    'ip': ip_text,
                    'session_id': _sess_data.get('MAPHIEN') or ws.get('MAPHIEN'),
                    'customer_id': _makh or ws.get('MAKHACHHANG'),
                    'customer_name': _sess_data.get('TENKHACHHANG') or ws.get('TENKHACHHANG'),
                    'balance': sodu,
                }
                card.setProperty("machineData", machine_data)
                attach_machine_context_menu(card, machine_data)
                attach_machine_context_menu(header, machine_data)
                attach_machine_context_menu(info, machine_data)

                grid_layout.addWidget(card, row, col)
                card.show()

            parent_widget = grid_layout.parentWidget()
            if parent_widget:
                num_rows = (len(workstations) + cols - 1) // cols
                parent_widget.setMinimumHeight(max(120, num_rows * 140))
                parent_widget.updateGeometry()

        def _update_dashboard_counts(workstations):
            total = len(workstations)
            empty_count = sum(1 for w in workstations if w.get('TRANGTHAI') == 'TRỐNG')
            using_count = sum(1 for w in workstations if _is_workstation_in_use(w))
            maint_count = sum(1 for w in workstations if w.get('TRANGTHAI') == 'BẢO TRÌ')
            locked_count = sum(1 for w in workstations if w.get('TRANGTHAI') == 'KHÓA')
            offline_count = sum(1 for w in workstations if _connection_display(w) == 'MẤT KẾT NỐI')
            
            # Đếm khách đang chơi theo phiên live, không theo dữ liệu treo trong DB.
            playing_customers = sum(1 for w in workstations if _has_playing_customer(w))
            
            today_revenue = _load_today_revenue()

            # Tìm page content của workstation page
            page_content = _find_workstation_page_content()

            # Tên labels trong page_workstation.ui:
            # valueTotal, valueEmpty, valueUsing, valueMaintenance, valueLocked
            workstation_label_mapping = {
                "valueTotal": total,
                "valueEmpty": empty_count,
                "valueUsing": using_count,
                "valueMaintenance": maint_count,
                "valueLocked": locked_count,
            }

            # Cập nhật labels trong page workstation
            for label_name, value in workstation_label_mapping.items():
                # Tìm trong page content trước
                label = None
                if page_content:
                    label = page_content.findChild(QtWidgets.QLabel, label_name)
                # Fallback: tìm trong window
                if not label:
                    label = window.findChild(QtWidgets.QLabel, label_name)

                if label:
                    label.setText(str(value))

            # Các labels khác (Dashboard page - chỉ tìm trong window)
            dashboard_label_mapping = {
                "dashValueTotalMachines": total,
                "dashValueUsingMachines": using_count,
                "dashValueEmptyMachines": empty_count,
                "dashValueMaintenanceMachines": f"{maint_count} / {locked_count}",
                "dashValueOfflineMachines": offline_count,
                "valueOfflineWorkstation": offline_count,
                "dashValuePlayingCustomers": playing_customers,
                "dashValueRevenueToday": _dashboard_money(today_revenue),
            }

            for label_name, value in dashboard_label_mapping.items():
                label = window.findChild(QtWidgets.QLabel, label_name)
                if label:
                    label.setText(str(value))

            _set_today_revenue_labels(today_revenue)

            dashboard_orders = _load_dashboard_service_orders()
            _update_dashboard_recent_services(dashboard_orders)
            _update_dashboard_alerts(workstations, dashboard_orders)
            _update_dashboard_activity(workstations, dashboard_orders)
            _update_dashboard_shift_summary(workstations, dashboard_orders, today_revenue)

            print(f"[INFO] Dashboard counts: Total={total}, Empty={empty_count}, Using={using_count}, Maintenance={maint_count}, Locked={locked_count}, Playing={playing_customers}, Revenue={today_revenue}")

        def _update_selected_machine_combo(workstations):
            """Cập nhật combobox chọn máy - GIAODIEN_BRIDGE"""
            try:
                import json
                from datetime import datetime
                log_path = "debug-497b82.log"
                
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "sessionId": "497b82",
                        "timestamp": int(datetime.now().timestamp() * 1000),
                        "location": "giaodien_bridge.py:_update_selected_machine_combo",
                        "message": "Function started",
                        "data": {"workstations_count": len(workstations) if workstations else 0},
                        "runId": "pre-fix"
                    }) + "\n")
                
                # Tìm comboSelectedMachine - thử nhiều cách
                combo = None
                
                # Cách 1: Tìm pageWorkstation trước
                page = window.findChild(QtWidgets.QWidget, "pageWorkstation")
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "sessionId": "497b82",
                        "timestamp": int(datetime.now().timestamp() * 1000),
                        "location": "giaodien_bridge.py:_update_selected_machine_combo",
                        "message": "Page search",
                        "data": {"page_found": page is not None, "page_class": type(page).__name__ if page else None},
                        "runId": "pre-fix"
                    }) + "\n")
                
                if page:
                    combo = page.findChild(QtWidgets.QComboBox, "comboSelectedMachine")
                
                # Cách 2: Tìm tất cả combobox
                all_combos = window.findChildren(QtWidgets.QComboBox)
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "sessionId": "497b82",
                        "timestamp": int(datetime.now().timestamp() * 1000),
                        "location": "giaodien_bridge.py:_update_selected_machine_combo",
                        "message": "All combos search",
                        "data": {"total_combos": len(all_combos), "combo_names": [c.objectName() for c in all_combos]},
                        "runId": "pre-fix"
                    }) + "\n")
                
                for c in all_combos:
                    if c.objectName() == "comboSelectedMachine":
                        combo = c
                        break
                
                if combo is None:
                    print(f"[BRIDGE] comboSelectedMachine is None!")
                    return
                
                # Lưu selection hiện tại TRƯỚC KHI clear
                current_mamay = combo.currentData()
                print(f"[BRIDGE] Saving selection: MAMAY={current_mamay}")
                
                # Clear và thêm items với signals blocked
                combo.blockSignals(True)
                combo.clear()
                
                # Item mặc định
                combo.addItem(">>> CHỌN MÁY <<<", None)
                
                # Thêm máy từ danh sách
                for ws in workstations:
                    name = ws.get('TENMAY') or ws.get('MAMAY', 'Máy')
                    machine_id = ws.get('MAMAY')
                    status = ws.get('TRANGTHAI', 'TRỐNG')
                    icon = '🟢' if status == 'TRỐNG' else '🟡' if status == 'ĐANG SỬ DỤNG' else '🔴'
                    combo.addItem(f"{name} - {icon} {status}", machine_id)
                
                # Khôi phục selection
                restored = False
                if current_mamay:
                    # So sánh theo string để tránh lỗi int vs string
                    current_mamay_str = str(current_mamay)
                    for i in range(combo.count()):
                        item_data = combo.itemData(i)
                        if item_data is not None and str(item_data) == current_mamay_str:
                            combo.setCurrentIndex(i)
                            print(f"[BRIDGE] Restored selection: index={i}, MAMAY={current_mamay}")
                            restored = True
                            break
                
                if not restored:
                    combo.setCurrentIndex(0)
                    print(f"[BRIDGE] Selection not found, reset to index 0")
                
                combo.blockSignals(False)
                
                # Gọi hiển thị chi tiết sau khi populate xong
                if restored:
                    print("[BRIDGE] Triggering machine detail after populate")
                    _show_machine_detail()
                
                print(f"[BRIDGE] Combo populated with {combo.count()} items")
                
            except Exception as e:
                import traceback
                print(f"[BRIDGE] EXCEPTION: {e}")
                traceback.print_exc()

        def load_workstations_to_table():
            """Load trang Quản lý máy từ DB + runtime socket clients.

            Nếu SQL Server/ODBC chưa sẵn sàng, vẫn hiển thị các Client đã register qua
            socket trong runtime_clients để trang Quản lý máy không bị trống.
            """
            db_workstations = []
            try:
                from server.app.repositories.computer_repository import ComputerRepository

                repo = ComputerRepository()
                try:
                    db_workstations = repo.get_with_current_session()
                    # BaseRepository nuốt lỗi query và trả [], nên phải fallback rõ ràng.
                    if not db_workstations:
                        fallback_rows = repo.get_all()
                        if fallback_rows:
                            print("[WARN] get_with_current_session trả rỗng, fallback MAYTRAM.get_all()")
                            db_workstations = fallback_rows
                except Exception:
                    db_workstations = repo.get_all()
            except Exception as e:
                print(f"[WARN] Không đọc được MAYTRAM từ database, dùng runtime socket only: {e}")

            try:
                workstations = _merge_workstations_with_runtime(db_workstations)
                print(f"[DEBUG] Load workstations: {len(workstations)} machines, socket online: {len(socket_server.clients) if socket_server else 0}")

                _update_workstation_table(workstations)
                _update_workstation_badges(workstations)
                _update_dashboard_workstation_badges(workstations)
                _update_dashboard_counts(workstations)
                _update_selected_machine_combo(workstations)

            except Exception as e:
                print(f"[ERROR] Load workstations: {e}")
                import traceback
                traceback.print_exc()

        # Load workstations với delay để đảm bảo page đã load xong
        ws_timer = QtCore.QTimer(window)
        
        def delayed_load():
            load_workstations_to_table()
            ws_timer.timeout.connect(load_workstations_to_table)
            ws_timer.start(5000)
        
        QtCore.QTimer.singleShot(500, delayed_load)

        # ==================== WORKSTATION SEARCH & FILTER ====================
        _all_workstations = []  # Lưu tất cả máy để filter

        def _update_all_workstations_list():
            """Cập nhật danh sách tất cả máy từ DB"""
            nonlocal _all_workstations
            db_workstations = []
            try:
                from server.app.repositories.computer_repository import ComputerRepository
                repo = ComputerRepository()
                try:
                    db_workstations = repo.get_with_current_session()
                    if not db_workstations:
                        db_workstations = repo.get_all()
                except Exception:
                    db_workstations = repo.get_all()
                repo.close()
            except Exception:
                pass

            try:
                _all_workstations = _merge_workstations_with_runtime(db_workstations)
                print(f"[DEBUG] Updated _all_workstations: {len(_all_workstations)} machines")
            except Exception as e:
                print(f"[ERROR] Update workstations list: {e}")

        # Gọi ngay khi khởi tạo
        _update_all_workstations_list()

        def _apply_workstation_filter():
            """Áp dụng filter và hiển thị máy đã lọc"""
            try:
                # Lấy search text
                search_input = window.findChild(QtWidgets.QLineEdit, "lineEditWorkstationSearch")
                search_text = search_input.text().strip().lower() if search_input else ""

                # Lấy filter loại máy
                type_combo = window.findChild(QtWidgets.QComboBox, "comboWorkstationType")
                type_filter = type_combo.currentText() if type_combo else "Tất cả LOAIMAY"

                # Lấy filter trạng thái
                status_combo = window.findChild(QtWidgets.QComboBox, "comboWorkstationStatus")
                status_filter = status_combo.currentText() if status_combo else "Tất cả TRANGTHAI"

                # Lọc danh sách
                filtered = []
                for ws in _all_workstations:
                    # Filter theo loại máy
                    if type_filter != "Tất cả LOAIMAY":
                        if ws.get('LOAIMAY', '') != type_filter:
                            continue

                    # Filter theo trạng thái
                    if status_filter != "Tất cả TRANGTHAI":
                        display_status = _display_status(ws)
                        if status_filter == "TRỐNG" and ws.get('TRANGTHAI') != "TRỐNG":
                            continue
                        if status_filter == "ĐANG SỬ DỤNG" and ws.get('TRANGTHAI') != "ĐANG SỬ DỤNG":
                            continue
                        if status_filter == "BẢO TRÌ" and ws.get('TRANGTHAI') != "BẢO TRÌ":
                            continue
                        if status_filter == "KHÓA" and ws.get('TRANGTHAI') != "KHÓA":
                            continue

                    # Filter theo search text
                    if search_text:
                        tenmay = str(ws.get('TENMAY', '')).lower()
                        mamay = str(ws.get('MAMAY', '')).lower()
                        ipmay = str(ws.get('IPMAY', '') or ws.get('VITRI', '')).lower()
                        khach = str(ws.get('TENKHACHHANG', '')).lower()

                        if search_text not in tenmay and search_text not in mamay and search_text not in ipmay and search_text not in khach:
                            continue

                    filtered.append(ws)

                # Cập nhật bảng và badges
                _update_workstation_table(filtered)
                _update_workstation_badges(filtered)
                _update_dashboard_counts(filtered)

            except Exception as e:
                print(f"[ERROR] Apply filter: {e}")

        # Kết nối sự kiện Search
        search_input = window.findChild(QtWidgets.QLineEdit, "lineEditWorkstationSearch")
        if search_input:
            search_input.textChanged.connect(_apply_workstation_filter)
            print("   ✅ Search input connected")

        # Kết nối sự kiện Filter Loại máy
        type_combo = window.findChild(QtWidgets.QComboBox, "comboWorkstationType")
        if type_combo:
            type_combo.currentIndexChanged.connect(_apply_workstation_filter)
            print("   ✅ Type filter connected")

        # Kết nối sự kiện Filter Trạng thái
        status_combo = window.findChild(QtWidgets.QComboBox, "comboWorkstationStatus")
        if status_combo:
            status_combo.currentIndexChanged.connect(_apply_workstation_filter)
            print("   ✅ Status filter connected")

        # Cập nhật _all_workstations mỗi khi load mới
        _original_load = load_workstations_to_table
        def _load_and_update_list():
            _original_load()
            _update_all_workstations_list()
            _apply_workstation_filter()

        try:
            ws_timer.timeout.disconnect()
        except:
            pass  # Timer chưa có kết nối
        ws_timer.timeout.connect(_load_and_update_list)

        print("   ✅ Workstation search & filter initialized")

        # ==================== WORKSTATION CRUD HANDLERS ====================

        def _safe_connect(button, handler):
            """Kết nối an toàn - disconnect trước khi connect lại"""
            try:
                button.clicked.disconnect()
            except:
                pass  # Chưa có signal connected
            button.clicked.connect(handler)

        def _refresh_workstation_list():
            """Làm mới danh sách máy - Dùng cho nút Làm mới"""
            try:
                # Reset filters
                search_input = window.findChild(QtWidgets.QLineEdit, "lineEditWorkstationSearch")
                if search_input:
                    search_input.setText("")

                type_combo = window.findChild(QtWidgets.QComboBox, "comboWorkstationType")
                if type_combo:
                    type_combo.setCurrentIndex(0)

                status_combo = window.findChild(QtWidgets.QComboBox, "comboWorkstationStatus")
                if status_combo:
                    status_combo.setCurrentIndex(0)

                # Load lại dữ liệu
                _load_and_update_list()
                print("[INFO] Đã làm mới danh sách máy trạm")
            except Exception as e:
                print(f"[ERROR] Refresh workstation: {e}")

        def _on_add_workstation(form_data):
            """Callback khi thêm máy trạm thành công"""
            try:
                from server.app.repositories.computer_repository import ComputerRepository

                mamay = form_data.get("MAMAY", "").strip()
                tenmay = form_data.get("TENMAY", "").strip()
                loaimay = form_data.get("LOAIMAY", "THƯỜNG").strip()
                trangthai = form_data.get("TRANGTHAI", "TRỐNG").strip()
                ipmay = form_data.get("IPMAY", "").strip()
                ghichu = form_data.get("GHICHU", "").strip()

                # Validate
                if not tenmay:
                    return False, "TENMAY không được rỗng"

                repo = ComputerRepository()
                
                # Kiem tra trung TENMAY
                check_ten = repo._execute_query(
                    "SELECT MAMAY FROM MAYTRAM WHERE TENMAY = ?",
                    (tenmay,)
                )
                if check_ten:
                    repo.close()
                    return False, f"Máy '{tenmay}' đã tồn tại trong hệ thống!"
                
                # Kiem tra trung MAMAY neu co nhap
                if mamay:
                    check_id = repo._execute_query(
                        "SELECT MAMAY FROM MAYTRAM WHERE MAMAY = ?",
                        (mamay,)
                    )
                    if check_id:
                        repo.close()
                        return False, f"MAMAY '{mamay}' đã tồn tại!"
                
                # Tao moi
                new_id = repo.create(
                    mamay=mamay if mamay else None,
                    tenmay=tenmay,
                    loaimay=loaimay,
                    vitri=ipmay,
                    ghichu=ghichu
                )
                repo.close()

                if new_id:
                    # Refresh danh sách
                    _load_and_update_list()

                    return True, f"Đã thêm máy '{tenmay}' (MAMAY: {new_id})"
                else:
                    return False, "Không thể tạo máy mới!"

            except Exception as e:
                return False, f"Lỗi: {str(e)}"

        def _show_add_workstation_dialog():
            """Hiển thị dialog thêm máy với callback"""
            from Giaodien.Server.ui_components.dialog_builder import show_component_dialog
            spec_path = "workstations/add_machine.json"

            def add_callback(form_data):
                return _on_add_workstation(form_data)

            try:
                show_component_dialog(
                    window,
                    spec_path,
                    QtCore,
                    QtWidgets,
                    on_success_callback=add_callback
                )
            except Exception as e:
                print(f"[ERROR] Show add workstation dialog: {e}")
                import traceback
                traceback.print_exc()
                QtWidgets.QMessageBox.warning(
                    window,
                    "Lỗi",
                    f"Không thể mở dialog: {str(e)}"
                )

        # Kết nối nút "Làm mới" - override signal cũ
        btn_refresh = window.findChild(QtWidgets.QPushButton, "btnRefreshWorkstation")
        if btn_refresh:
            _safe_connect(btn_refresh, _refresh_workstation_list)
            print("   ✅ btnRefreshWorkstation connected to _refresh_workstation_list")

        # Kết nối nút "Thêm máy" với callback
        btn_add = window.findChild(QtWidgets.QPushButton, "btnAddWorkstation")
        if btn_add:
            _safe_connect(btn_add, _show_add_workstation_dialog)
            print("   ✅ btnAddWorkstation connected")

        print("   ✅ Workstation CRUD handlers initialized")

        # ==================== MACHINE DETAIL ====================

        def _get_selected_machine_id():
            """Lấy MAMAY được chọn từ comboSelectedMachine"""
            combo = window.findChild(QtWidgets.QComboBox, "comboSelectedMachine")
            if combo:
                return combo.currentData()
            return None

        def _get_selected_machine_info():
            """Lấy thông tin máy được chọn"""
            mamay = _get_selected_machine_id()
            if not mamay:
                return None
            for ws in _all_workstations:
                if str(ws.get('MAMAY')) == str(mamay):
                    return ws
            return None

        def _show_machine_detail():
            """Hiển thị chi tiết máy vào các label - TÌM TRONG detailBody"""
            mamay = _get_selected_machine_id()
            print(f"[DETAIL] mamay={mamay}")
            
            machine_info = _get_selected_machine_info()
            print(f"[DETAIL] machine_info found: {machine_info is not None}")
            
            # Tìm detailBody - container chính
            detail_body = window.findChild(QtWidgets.QFrame, "detailBody")
            
            def _find_label(name):
                """Tìm label trong detailBody trước, fallback ra window"""
                if detail_body:
                    lbl = detail_body.findChild(QtWidgets.QLabel, name)
                    if lbl:
                        return lbl
                return window.findChild(QtWidgets.QLabel, name)
            
            def _find_frame(name):
                """Tìm frame trong detailBody trước, fallback ra window"""
                if detail_body:
                    frm = detail_body.findChild(QtWidgets.QFrame, name)
                    if frm:
                        return frm
                return window.findChild(QtWidgets.QFrame, name)
            
            # Trạng thái kết nối (nằm trong connectionStatusFrame)
            lbl_conn_status = _find_label("lblConnectionStatus")
            lbl_conn_icon = _find_label("lblConnectionIcon")
            if lbl_conn_status and lbl_conn_icon and machine_info:
                tenmay = machine_info.get('TENMAY', 'N/A')
                khach = machine_info.get('TENKHACHHANG', '')
                sophien = machine_info.get('MAPHIEN', '')
                
                if sophien and khach:
                    lbl_conn_status.setText(f"{tenmay} - ĐANG SỬ DỤNG")
                    lbl_conn_status.setStyleSheet("color: #15803D; font-size: 14px; font-weight: 700;")
                    lbl_conn_icon.setStyleSheet("color: #22C55E; font-size: 14px;")
                else:
                    lbl_conn_status.setText(f"{tenmay} - TRỐNG")
                    lbl_conn_status.setStyleSheet("color: #1E3A8A; font-size: 14px; font-weight: 700;")
                    lbl_conn_icon.setStyleSheet("color: #3B82F6; font-size: 14px;")
                print(f"[DETAIL] Connection status set: {tenmay}")

            # Tên máy
            lbl_tenmay = _find_label("lblTENMAY")
            if lbl_tenmay and machine_info:
                lbl_tenmay.setText(machine_info.get('TENMAY', '--'))
                lbl_tenmay.setStyleSheet("color: #1E293B; font-size: 32px; font-weight: 800;")
                print(f"[DETAIL] Set TENMAY: {machine_info.get('TENMAY')}")

            # Loại máy
            lbl_loaimay = _find_label("lblLOAIMAY")
            if lbl_loaimay and machine_info:
                lbl_loaimay.setText(machine_info.get('LOAIMAY', '--'))
                print(f"[DETAIL] Set LOAIMAY: {machine_info.get('LOAIMAY')}")

            # Trạng thái
            lbl_trangthai = _find_label("lblTRANGTHAI")
            if lbl_trangthai and machine_info:
                trangthai = machine_info.get('TRANGTHAI', '--')
                lbl_trangthai.setText(trangthai)
                if trangthai == 'TRỐNG':
                    lbl_trangthai.setStyleSheet("color: #0369A1; font-size: 22px; font-weight: 700;")
                elif trangthai == 'ĐANG SỬ DỤNG':
                    lbl_trangthai.setStyleSheet("color: #15803D; font-size: 22px; font-weight: 700;")
                elif trangthai == 'BẢO TRÌ':
                    lbl_trangthai.setStyleSheet("color: #C2410C; font-size: 22px; font-weight: 700;")
                elif trangthai == 'KHÓA':
                    lbl_trangthai.setStyleSheet("color: #4B5563; font-size: 22px; font-weight: 700;")
                print(f"[DETAIL] Set TRANGTHAI: {trangthai}")

            # IP
            lbl_ip = _find_label("lblIP")
            if lbl_ip and machine_info:
                ip = (
                    machine_info.get('IPMAY')
                    or machine_info.get('ip')
                    or machine_info.get('address')
                    or machine_info.get('VITRI')
                    or 'Chưa có'
                )
                lbl_ip.setText(ip)
                print(f"[DETAIL] Set IP: {ip}")

            # Tài khoản đăng nhập
            lbl_khach = _find_label("lblKHACHHANG")
            frame_khach = _find_frame("frameKHACHHANG")
            if lbl_khach and machine_info:
                khach = machine_info.get('TENKHACHHANG', '')
                sophien = machine_info.get('MAPHIEN', '')
                if sophien and khach:
                    lbl_khach.setText(khach)
                    lbl_khach.setStyleSheet("color: #166534; font-size: 24px; font-weight: 800;")
                    if frame_khach:
                        frame_khach.setStyleSheet("background-color: #F0FDF4; border-radius: 10px; border: 2px solid #22C55E;")
                else:
                    lbl_khach.setText("Không có")
                    lbl_khach.setStyleSheet("color: #9CA3AF; font-size: 24px; font-weight: 600;")
                    if frame_khach:
                        frame_khach.setStyleSheet("background-color: #F1F5F9; border-radius: 10px; border: 1px solid #CBD5E1;")
                print(f"[DETAIL] Set KHACHHANG: {khach or 'Không có'}")

            # Thời gian bắt đầu
            lbl_time = _find_label("lblTHOIGIAN")
            if lbl_time and machine_info:
                thoigian = machine_info.get('THOIGIANBATDAU', '')
                lbl_time.setText(thoigian if thoigian else "Không có")
                print(f"[DETAIL] Set THOIGIAN: {thoigian or 'Không có'}")

            # Phí tạm tính
            lbl_phi = _find_label("lblPHI")
            if lbl_phi:
                lbl_phi.setText("--")
                print(f"[DETAIL] Set PHI: --")

            # Ghi chú
            lbl_ghichu = _find_label("lblGHICHU")
            if lbl_ghichu and machine_info:
                ghichu = machine_info.get('GHICHU', '') or 'Không có'
                lbl_ghichu.setText(ghichu)
                print(f"[DETAIL] Set GHICHU: {ghichu}")

            print("[DETAIL] DONE")

        def _on_combo_machine_changed():
            """Xử lý khi chọn máy từ combo"""
            mamay = _get_selected_machine_id()
            print(f"[COMBO] Selection changed - mamay={mamay}")
            if mamay:
                print(f"[COMBO] _all_workstations sample:")
                for ws in _all_workstations[:3]:
                    print(f"  - MAMAY={ws.get('MAMAY')} ({type(ws.get('MAMAY'))}) TENMAY={ws.get('TENMAY')}")
                _show_machine_detail()
            else:
                print("[COMBO] No machine selected (mamay is None)")

        # Kết nối combo chọn máy - dùng activated thay vì currentIndexChanged
        combo_machine = window.findChild(QtWidgets.QComboBox, "comboSelectedMachine")
        if combo_machine:
            try:
                combo_machine.activated.connect(_on_combo_machine_changed)
                print("   ✅ comboSelectedMachine connected via activated")
            except:
                combo_machine.currentIndexChanged.connect(_on_combo_machine_changed)
                print("   ✅ comboSelectedMachine connected via currentIndexChanged")

        print("   ✅ Machine detail initialized")

        # ==================== CUSTOMER PAGE ====================
        def _fmt_money(value):
            try:
                return f"{float(value or 0):,.0f}"
            except Exception:
                return str(value or 0)

        def _fmt_text(value, default=''):
            if value is None:
                return default
            return str(value)

        def load_customers_to_table():
            """Load dữ liệu KHACHHANG thật vào trang Quản lý khách hàng.

            Main UI chỉ load .ui và data mẫu; nếu không đổ dữ liệu ở bridge thì
            database đã kết nối vẫn không hiện khách hàng.
            """
            table = window.findChild(QtWidgets.QTableWidget, "tableCustomers")
            if not table:
                print("[WARN] Không tìm thấy tableCustomers trong UI")
                return

            try:
                from server.app.repositories.customer_repository import CustomerRepository
                customers = CustomerRepository().get_all()
            except Exception as e:
                print(f"[ERROR] Load customers: {e}")
                customers = []

            table.setRowCount(len(customers))
            for row, cust in enumerate(customers):
                # 8 cột: Mã KH, Họ tên, Tài khoản, SĐT, Số dư, Tổng giờ chơi, Ngày tạo, Trạng thái
                
                # Set lại column count và header labels nếu cần (xóa cột Email/Thao tác)
                if table.columnCount() != 8:
                    table.setColumnCount(8)
                    table.setHorizontalHeaderLabels(['Mã KH', 'Họ tên', 'Tài khoản', 'SĐT', 'Số dư', 'Tổng giờ chơi', 'Ngày tạo', 'Trạng thái'])
                
                ngay_tao = cust.get('NGAYTAO', '')
                if hasattr(ngay_tao, 'strftime'):
                    ngay_tao_text = ngay_tao.strftime('%d/%m/%Y')
                elif ngay_tao:
                    # Parse ISO format hoặc các format khác
                    try:
                        from datetime import datetime
                        if 'T' in str(ngay_tao):
                            dt = datetime.fromisoformat(str(ngay_tao).split('.')[0])
                            ngay_tao_text = dt.strftime('%d/%m/%Y')
                        else:
                            ngay_tao_text = str(ngay_tao)[:10]
                    except:
                        ngay_tao_text = str(ngay_tao)[:10]
                else:
                    ngay_tao_text = ''

                values = [
                    cust.get('MAKHACHHANG', ''),
                    cust.get('TENKHACHHANG') or cust.get('HOTEN', ''),
                    cust.get('TENDANGNHAP') or cust.get('TAIKHOAN', ''),
                    cust.get('SDT') or cust.get('SODIENTHOAI', ''),
                    cust.get('SODU', 0),
                    cust.get('TONGGIOCHOI', 0),
                    ngay_tao_text,
                    cust.get('TRANGTHAI', 'HOẠT ĐỘNG'),
                ]
                for col, value in enumerate(values):
                    if col == 4:  # Cột Số dư - format tiền
                        table.setItem(row, col, QtWidgets.QTableWidgetItem(_fmt_money(value)))
                    else:
                        table.setItem(row, col, QtWidgets.QTableWidgetItem(_fmt_text(value)))

            # Set chiều rộng cột đều và đẹp (8 cột)
            col_widths = [75, 150, 120, 120, 110, 110, 115, 95]
            for i, width in enumerate(col_widths):
                table.setColumnWidth(i, width)
            print(f"[DEBUG] Load customers: {len(customers)} customers")

        def update_customer_stats(customers):
            """Cập nhật thẻ thống kê khách hàng"""
            from datetime import datetime
            now = datetime.now()

            total = len(customers)
            active = sum(1 for c in customers if c.get('TRANGTHAI', '').upper() in ['HOẠT ĐỘNG', 'HOATDONG', 'ACTIVE'])
            locked = sum(1 for c in customers if c.get('TRANGTHAI', '').upper() in ['KHOA', 'KHÓA', 'LOCKED'])

            # Tính khách mới trong tháng - theo thời gian thực từ database
            new_this_month = 0
            for c in customers:
                ngay_tao = c.get('NGAYTAO')
                if ngay_tao:
                    try:
                        if hasattr(ngay_tao, 'month'):
                            if ngay_tao.month == now.month and ngay_tao.year == now.year:
                                new_this_month += 1
                        else:
                            ngay_str = str(ngay_tao)
                            if 'T' in ngay_str:
                                dt = datetime.fromisoformat(ngay_str.split('.')[0])
                                if dt.month == now.month and dt.year == now.year:
                                    new_this_month += 1
                            else:
                                dt = datetime.strptime(ngay_str[:10], '%Y-%m-%d')
                                if dt.month == now.month and dt.year == now.year:
                                    new_this_month += 1
                    except:
                        pass

            # Cập nhật các label
            for label_name, value in [
                ('valueTotalCustomers', str(total)),
                ('valueActiveCustomers', str(active)),
                ('valueLockedCustomers', str(locked)),
                ('valueNewCustomers', str(new_this_month)),
            ]:
                label = window.findChild(QtWidgets.QLabel, label_name)
                if label:
                    label.setText(value)

        def filter_customers(keyword=''):
            """Tìm kiếm theo Tên đăng nhập (cột 2), SĐT (cột 3) và lọc theo trạng thái (cột 8)"""
            table = window.findChild(QtWidgets.QTableWidget, "tableCustomers")
            if not table:
                return
            keyword = str(keyword or '').strip().lower()
            combo = window.findChild(QtWidgets.QComboBox, 'comboCustomerStatus')
            status_filter = combo.currentText() if combo else 'Tất cả trạng thái'

            for row in range(table.rowCount()):
                # Lọc theo keyword (Tên đăng nhập/SĐT)
                tai_khoan = table.item(row, 2)
                sdt = table.item(row, 3)
                tai_khoan_text = tai_khoan.text().lower() if tai_khoan else ''
                sdt_text = sdt.text().lower() if sdt else ''
                match_keyword = not keyword or (keyword in tai_khoan_text or keyword in sdt_text)

                # Lọc theo trạng thái (cột 8)
                trang_thai_item = table.item(row, 8)
                trang_thai_text = trang_thai_item.text().upper() if trang_thai_item else ''
                if status_filter == 'HOẠT ĐỘNG':
                    match_status = 'HOẠT ĐỘNG' in trang_thai_text or 'HOATDONG' in trang_thai_text
                elif status_filter == 'KHÓA':
                    match_status = 'KHÓA' in trang_thai_text or 'KHOA' in trang_thai_text
                else:
                    match_status = True

                table.setRowHidden(row, not (match_keyword and match_status))

        # Update stats ngay sau khi load dữ liệu
        def load_and_update():
            load_customers_to_table()
            try:
                from server.app.repositories.customer_repository import CustomerRepository
                customers = CustomerRepository().get_all()
                update_customer_stats(customers)
            except:
                pass

        line_customer_search = window.findChild(QtWidgets.QLineEdit, "lineEditCustomerSearch")
        if line_customer_search:
            line_customer_search.textChanged.connect(filter_customers)

        # Kết nối lọc trạng thái
        combo_status = window.findChild(QtWidgets.QComboBox, "comboCustomerStatus")
        if combo_status:
            combo_status.currentIndexChanged.connect(lambda: filter_customers(line_customer_search.text() if line_customer_search else ''))

        load_and_update()
        customer_timer = QtCore.QTimer(window)
        customer_timer.timeout.connect(load_and_update)
        customer_timer.start(10000)
        
        # ==================== RIGHT-CLICK CONTEXT MENU FOR CUSTOMERS ====================
        def setup_customer_context_menu():
            """Thiết lập menu chuột phải cho bảng khách hàng."""
            table = window.findChild(QtWidgets.QTableWidget, "tableCustomers")
            if not table:
                print("[WARN] Không tìm thấy tableCustomers để setup context menu")
                return
            
            context_menu = QtWidgets.QMenu(table)
            context_menu.setStyleSheet("""
                QMenu {
                    background-color: #ffffff;
                    border: 1px solid #d1d5db;
                    border-radius: 8px;
                    padding: 4px;
                }
                QMenu::item {
                    padding: 8px 24px;
                    color: #1f2937;
                    font-size: 13px;
                }
                QMenu::item:selected {
                    background-color: #e0f2fe;
                    border-radius: 4px;
                }
            """)
            
            # Load customer service
            from server.app.services.customer_service import CustomerService
            customer_service = CustomerService()
            
            def get_selected_customer():
                """Lấy thông tin khách hàng được chọn."""
                selected_rows = table.selectionModel().selectedRows()
                if not selected_rows:
                    return None
                row = selected_rows[0].row()
                # Cột 0 = Mã KH
                makh_item = table.item(row, 0)
                if not makh_item:
                    return None
                try:
                    return int(makh_item.text())
                except:
                    return None
            
            def reload_customer_table():
                """Load lại dữ liệu bảng khách hàng."""
                load_customers_to_table()
                try:
                    from server.app.repositories.customer_repository import CustomerRepository
                    customers = CustomerRepository().get_all()
                    update_customer_stats(customers)
                except:
                    pass
            
            # Lấy thông tin khách hàng
            def get_customer_info(makh):
                try:
                    return customer_service.customer_repo.get_by_id(makh)
                except:
                    return None
            
            # ----- Khóa/Mở tài khoản (1 action) -----
            def action_toggle_lock():
                makh = get_selected_customer()
                if not makh:
                    QtWidgets.QMessageBox.warning(window, "Chưa chọn", "Vui lòng chọn một khách hàng.")
                    return
                
                cust = get_customer_info(makh)
                if not cust:
                    QtWidgets.QMessageBox.critical(window, "Lỗi", "Không tìm thấy khách hàng!")
                    return
                
                is_locked = cust.get('TRANGTHAI') == 'KHÓA'
                action_text = "mở khóa" if is_locked else "khóa"
                icon = "🔓" if is_locked else "🔒"
                
                reply = QtWidgets.QMessageBox.question(
                    window, f"Xác nhận {action_text}",
                    f"Bạn có chắc muốn {action_text} tài khoản khách hàng #{makh}?",
                    QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No
                )
                if reply == QtWidgets.QMessageBox.StandardButton.Yes:
                    if is_locked:
                        result = customer_service.unlock_customer(makh)
                    else:
                        result = customer_service.lock_customer(makh, f"{action_text.title()} từ context menu")
                    
                    if result.get('status') == 'success':
                        QtWidgets.QMessageBox.information(window, "Thành công", result.get('message', f'Đã {action_text} tài khoản!'))
                        reload_customer_table()
                    else:
                        QtWidgets.QMessageBox.critical(window, "Lỗi", result.get('message', f'{action_text.title()} thất bại!'))
            
            # ----- Đổi mật khẩu -----
            def action_change_password():
                makh = get_selected_customer()
                if not makh:
                    QtWidgets.QMessageBox.warning(window, "Chưa chọn", "Vui lòng chọn một khách hàng.")
                    return
                
                cust = get_customer_info(makh)
                if not cust:
                    QtWidgets.QMessageBox.critical(window, "Lỗi", "Không tìm thấy khách hàng!")
                    return
                
                # Lấy SĐT hiện tại
                current_phone = str(cust.get('SDT', '') or cust.get('SODIENTHOAI', '')).strip()
                ten_kh = cust.get('TENKHACHHANG') or cust.get('HOTEN', f'KH{makh}')
                
                # Tạo dialog nhập SĐT + mật khẩu mới
                dialog = QtWidgets.QDialog(window)
                dialog.setWindowTitle(f"Đổi mật khẩu - {ten_kh}")
                dialog.setModal(True)
                dialog.resize(400, 250)
                layout = QtWidgets.QVBoxLayout(dialog)
                layout.setSpacing(12)
                layout.setContentsMargins(20, 20, 20, 20)
                
                title = QtWidgets.QLabel(f"<b>Đổi mật khẩu cho: {ten_kh}</b>")
                layout.addWidget(title)
                
                label_phone = QtWidgets.QLabel("Nhập SĐT để xác minh:")
                layout.addWidget(label_phone)
                edit_phone = QtWidgets.QLineEdit()
                edit_phone.setPlaceholderText("Nhập số điện thoại chính xác")
                layout.addWidget(edit_phone)
                
                label_pass = QtWidgets.QLabel("Mật khẩu mới:")
                layout.addWidget(label_pass)
                edit_pass = QtWidgets.QLineEdit()
                edit_pass.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
                edit_pass.setPlaceholderText("Ít nhất 1 ký tự")
                layout.addWidget(edit_pass)
                
                status_label = QtWidgets.QLabel("")
                status_label.setStyleSheet("color: #e74c3c; font-weight: bold;")
                layout.addWidget(status_label)
                
                btn_layout = QtWidgets.QHBoxLayout()
                btn_layout.addStretch()
                btn_cancel = QtWidgets.QPushButton("Hủy")
                btn_cancel.clicked.connect(dialog.reject)
                btn_ok = QtWidgets.QPushButton("Đổi mật khẩu")
                btn_ok.setProperty("class", "primaryButton")
                
                def do_change():
                    phone = edit_phone.text().strip()
                    new_pass = edit_pass.text().strip()
                    
                    if not phone:
                        status_label.setText("Vui lòng nhập SĐT!")
                        return
                    if phone != current_phone:
                        status_label.setText("SĐT không khớp!")
                        return
                    if len(new_pass) < 1:
                        status_label.setText("Mật khẩu phải ít nhất 4 ký tự!")
                        return
                    
                    result = customer_service.change_password(makh, new_pass, phone)
                    if result.get('status') == 'success':
                        QtWidgets.QMessageBox.information(dialog, "Thành công", result.get('message', 'Đổi mật khẩu thành công!'))
                        dialog.accept()
                    else:
                        status_label.setText(result.get('message', 'Đổi mật khẩu thất bại!'))
                
                btn_ok.clicked.connect(do_change)
                btn_layout.addWidget(btn_cancel)
                btn_layout.addWidget(btn_ok)
                layout.addLayout(btn_layout)
                
                dialog.setStyleSheet("""
                    QDialog { background-color: #ffffff; color: #1f2937; }
                    QLabel { color: #1f2937; }
                    QLineEdit { padding: 10px; border-radius: 6px; border: 1px solid #d1d5db; background: #ffffff; color: #1f2937; }
                    QTextEdit { padding: 10px; border-radius: 6px; border: 1px solid #d1d5db; background: #ffffff; color: #1f2937; }
                    QPushButton { padding: 8px 16px; border-radius: 6px; }
                    .primaryButton { background: #4a90d9; color: white; border: none; }
                """)
                dialog.exec()
            
            # ----- Nạp tiền -----
            def push_customer_balance_to_client(customer_id: int, new_balance: float):
                """Push refreshed balance/time to the client running this customer's active session."""
                if not socket_server:
                    return
                try:
                    from server.app.services.session_service import SessionService
                    active = SessionService().session_repo.get_active_session_by_customer(customer_id)
                    if not active:
                        return

                    computer_name = str(active.get('TENMAY') or '').strip()
                    if not computer_name:
                        return

                    start_time = active.get('THOIGIANBATDAU')
                    if isinstance(start_time, str):
                        text = start_time.replace('T', ' ')
                        if '.' in text:
                            text = text.split('.', 1)[0]
                        start_time = datetime.fromisoformat(text)
                    elapsed = int(max(0, (datetime.now() - start_time).total_seconds()) // 60) if start_time else 0
                    price = float(active.get('DONGIAGIO') or 0)
                    used_cost = max(0.0, float(active.get('THANHTIEN') or 0))
                    remaining_balance = max(0.0, float(new_balance or 0))
                    remaining = int(remaining_balance / (price / 60)) if price > 0 and remaining_balance > 0 else 0

                    try:
                        socket_server.send_balance_update(computer_name, float(new_balance or 0))
                    except Exception:
                        pass
                    try:
                        socket_server.send_to_client(computer_name, {
                            'type': 'playtime_update',
                            'elapsed_minutes': elapsed,
                            'used_cost': used_cost,
                            'remaining_balance': remaining_balance,
                            'remaining_minutes': remaining,
                        })
                    except Exception:
                        pass
                except Exception as exc:
                    print(f"[CUSTOMER] Cannot push balance update to client: {exc}")

            def action_deposit():
                makh = get_selected_customer()
                if not makh:
                    QtWidgets.QMessageBox.warning(window, "Chưa chọn", "Vui lòng chọn một khách hàng.")
                    return
                
                cust = get_customer_info(makh)
                if not cust:
                    QtWidgets.QMessageBox.critical(window, "Lỗi", "Không tìm thấy khách hàng!")
                    return
                
                if cust.get('TRANGTHAI') == 'KHÓA':
                    QtWidgets.QMessageBox.warning(window, "Cảnh báo", "Tài khoản bị khóa, không thể nạp tiền!")
                    return
                
                ten_kh = cust.get('TENKHACHHANG') or cust.get('HOTEN', f'KH{makh}')
                
                dialog = QtWidgets.QDialog(window)
                dialog.setWindowTitle(f"Nạp tiền - {ten_kh}")
                dialog.setModal(True)
                dialog.resize(400, 300)
                layout = QtWidgets.QVBoxLayout(dialog)
                layout.setSpacing(12)
                layout.setContentsMargins(20, 20, 20, 20)
                
                title = QtWidgets.QLabel(f"<b>Nạp tiền cho: {ten_kh}</b>")
                layout.addWidget(title)
                
                label_amount = QtWidgets.QLabel("Số tiền nạp (VNĐ):")
                layout.addWidget(label_amount)
                edit_amount = QtWidgets.QLineEdit()
                edit_amount.setPlaceholderText("VD: 100000")
                layout.addWidget(edit_amount)
                
                label_method = QtWidgets.QLabel("Phương thức:")
                layout.addWidget(label_method)
                combo_method = QtWidgets.QComboBox()
                combo_method.addItems(["TIỀN MẶT", "CHUYỂN KHOẢN", "VÍ ĐIỆN TỬ"])
                layout.addWidget(combo_method)
                
                label_note = QtWidgets.QLabel("Ghi chú:")
                layout.addWidget(label_note)
                edit_note = QtWidgets.QTextEdit()
                edit_note.setMaximumHeight(60)
                layout.addWidget(edit_note)
                
                status_label = QtWidgets.QLabel("")
                status_label.setStyleSheet("color: #e74c3c; font-weight: bold;")
                layout.addWidget(status_label)
                
                btn_layout = QtWidgets.QHBoxLayout()
                btn_layout.addStretch()
                btn_cancel = QtWidgets.QPushButton("Hủy")
                btn_cancel.clicked.connect(dialog.reject)
                btn_ok = QtWidgets.QPushButton("Nạp tiền")
                btn_ok.setProperty("class", "primaryButton")
                
                def do_deposit():
                    amount_str = edit_amount.text().strip()
                    try:
                        amount = float(amount_str.replace(',', '').replace('.', ''))
                    except:
                        status_label.setText("Số tiền không hợp lệ!")
                        return
                    
                    if amount <= 0:
                        status_label.setText("Số tiền phải lớn hơn 0!")
                        return
                    
                    method = combo_method.currentText()
                    note = edit_note.toPlainText().strip() or "Nạp tiền"
                    
                    result = customer_service.update_balance(makh, amount, f"{method} - {note}")
                    if result.get('status') == 'success':
                        updated_customer = result.get('data') or {}
                        new_balance = float(updated_customer.get('SODU') or 0)
                        push_customer_balance_to_client(makh, new_balance)
                        QtWidgets.QMessageBox.information(dialog, "Thành công", result.get('message', 'Nạp tiền thành công!'))
                        dialog.accept()
                        reload_customer_table()
                        try:
                            load_workstations_to_table()
                        except Exception as exc:
                            print(f"[CUSTOMER] Cannot refresh dashboard after deposit: {exc}")
                        try:
                            _set_today_revenue_labels()
                        except Exception as exc:
                            print(f"[CUSTOMER] Cannot refresh revenue labels after deposit: {exc}")
                        try:
                            _refresh_report_summary()
                        except Exception as exc:
                            print(f"[CUSTOMER] Cannot refresh report summary after deposit: {exc}")
                    else:
                        status_label.setText(result.get('message', 'Nạp tiền thất bại!'))
                
                btn_ok.clicked.connect(do_deposit)
                btn_layout.addWidget(btn_cancel)
                btn_layout.addWidget(btn_ok)
                layout.addLayout(btn_layout)
                
                dialog.setStyleSheet("""
                    QDialog { background-color: #ffffff; color: #1f2937; }
                    QLabel { color: #1f2937; }
                    QLineEdit, QComboBox, QTextEdit { padding: 10px; border-radius: 6px; border: 1px solid #d1d5db; background: #ffffff; color: #1f2937; }
                    QPushButton { padding: 8px 16px; border-radius: 6px; }
                    .primaryButton { background: #4a90d9; color: white; border: none; }
                """)
                dialog.exec()
            
            # Thêm các action vào menu
            # Khóa/Mở tài khoản - 1 action duy nhất, text thay đổi theo trạng thái
            def get_toggle_lock_text():
                makh = get_selected_customer()
                if not makh:
                    return "🔒 Khóa/Mở tài khoản"
                cust = get_customer_info(makh)
                if cust and cust.get('TRANGTHAI') == 'KHÓA':
                    return "🔓 Mở khóa tài khoản"
                return "🔒 Khóa tài khoản"
            
            act_toggle = context_menu.addAction(get_toggle_lock_text())
            context_menu.addSeparator()
            act_change_pass = context_menu.addAction("🔑 Đổi mật khẩu")
            context_menu.addSeparator()
            act_deposit = context_menu.addAction("💰 Nạp tiền")
            
            # Kết nối signals
            act_toggle.triggered.connect(action_toggle_lock)
            act_change_pass.triggered.connect(action_change_password)
            act_deposit.triggered.connect(action_deposit)
            
            # Override context menu event của table
            def show_context_menu(point):
                selected_rows = table.selectionModel().selectedRows()
                if selected_rows:
                    # Cập nhật text cho action toggle trước khi hiện menu
                    act_toggle.setText(get_toggle_lock_text())
                    context_menu.exec(table.viewport().mapToGlobal(point))
            
            table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
            table.customContextMenuRequested.connect(show_context_menu)
            
            print("[DEBUG] Context menu đã được thiết lập cho tableCustomers")
        
        setup_customer_context_menu()

        # ==================== REALTIME DB TABLES ====================
        def _table_item(value):
            item = QtWidgets.QTableWidgetItem(_fmt_text(value))
            return item

        def _fmt_datetime(value):
            if hasattr(value, 'strftime'):
                return value.strftime('%d/%m/%Y %H:%M:%S')
            return _fmt_text(value)

        def _selected_first_column_int(table):
            if not table:
                return None
            selected = table.selectionModel().selectedRows() if table.selectionModel() else []
            row = selected[0].row() if selected else table.currentRow()
            if row < 0:
                return None
            item = table.item(row, 0)
            if not item:
                return None
            try:
                return int(item.text())
            except Exception:
                return None

        def _parse_number(value, default=0):
            text = str(value or "").strip()
            if not text:
                return default
            normalized = (
                text.replace("VNĐ", "")
                .replace("VND", "")
                .replace("đ", "")
                .replace(",", "")
                .replace(" ", "")
            )
            if normalized.count(".") == 1 and len(normalized.rsplit(".", 1)[-1]) <= 2:
                pass
            else:
                normalized = normalized.replace(".", "")
            try:
                return float(normalized)
            except Exception:
                return default

        def _service_type_for_db(value):
            text = str(value or "").strip()
            if text in {"DỊCH VỤ KHÁC", "LOAIDICHVU", ""}:
                return "KHÁC"
            return text

        def _set_combo_text(combo, text):
            if not combo:
                return
            target = str(text or "")
            for i in range(combo.count()):
                if combo.itemText(i) == target:
                    combo.setCurrentIndex(i)
                    return
            if target:
                combo.addItem(target)
                combo.setCurrentIndex(combo.count() - 1)

        def _get_selected_service_id():
            return _selected_first_column_int(window.findChild(QtWidgets.QTableWidget, "tableServices"))

        def _get_service_form_values():
            name_input = window.findChild(QtWidgets.QLineEdit, "lineEditTENDICHVU")
            type_combo = window.findChild(QtWidgets.QComboBox, "comboLOAIDICHVU")
            status_combo = window.findChild(QtWidgets.QComboBox, "comboTRANGTHAI_DICHVU")
            price_input = window.findChild(QtWidgets.QLineEdit, "lineEditDONGIA_DICHVU")
            stock_input = window.findChild(QtWidgets.QLineEdit, "lineEditSOLUONGTON")
            id_input = window.findChild(QtWidgets.QLineEdit, "lineEditMADICHVU")
            return {
                "MADICHVU": int(_parse_number(id_input.text(), 0)) if id_input and id_input.text().strip() else None,
                "TENDICHVU": name_input.text().strip() if name_input else "",
                "LOAIDICHVU": _service_type_for_db(type_combo.currentText() if type_combo else ""),
                "DONGIA": _parse_number(price_input.text() if price_input else "", 0),
                "SOLUONGTON": int(_parse_number(stock_input.text() if stock_input else "", 0)),
                "TRANGTHAI": status_combo.currentText().strip() if status_combo else "ĐANG BÁN",
            }

        def _fill_service_form(service):
            id_input = window.findChild(QtWidgets.QLineEdit, "lineEditMADICHVU")
            name_input = window.findChild(QtWidgets.QLineEdit, "lineEditTENDICHVU")
            type_combo = window.findChild(QtWidgets.QComboBox, "comboLOAIDICHVU")
            status_combo = window.findChild(QtWidgets.QComboBox, "comboTRANGTHAI_DICHVU")
            price_input = window.findChild(QtWidgets.QLineEdit, "lineEditDONGIA_DICHVU")
            stock_input = window.findChild(QtWidgets.QLineEdit, "lineEditSOLUONGTON")
            unit_input = window.findChild(QtWidgets.QLineEdit, "lineEditDONVI_DICHVU")
            if id_input:
                id_input.setText(str(service.get("MADICHVU", "")))
            title = window.findChild(QtWidgets.QLabel, "formServiceTitle")
            if title:
                sid = service.get("MADICHVU", "")
                title.setText(f"Sửa dịch vụ #{sid}" if sid else "Tạo dịch vụ mới")
            if name_input:
                name_input.setText(str(service.get("TENDICHVU", "")))
            _set_combo_text(type_combo, service.get("LOAIDICHVU", "KHÁC"))
            _set_combo_text(status_combo, service.get("TRANGTHAI", "ĐANG BÁN"))
            if price_input:
                price_input.setText(str(int(float(service.get("DONGIA") or 0))))
            if stock_input:
                stock_input.setText(str(service.get("SOLUONGTON", 0)))
            if False and unit_input:
                unit_input.setText(str(service.get("DONVI", "")))

        def _clear_service_form():
            for name in ["lineEditMADICHVU", "lineEditTENDICHVU", "lineEditDONGIA_DICHVU", "lineEditSOLUONGTON", "lineEditDONVI_DICHVU"]:
                widget = window.findChild(QtWidgets.QLineEdit, name)
                if widget:
                    widget.clear()
            combo = window.findChild(QtWidgets.QComboBox, "comboLOAIDICHVU")
            if combo and combo.count():
                combo.setCurrentIndex(0)
            status_combo = window.findChild(QtWidgets.QComboBox, "comboTRANGTHAI_DICHVU")
            if status_combo and status_combo.count():
                status_combo.setCurrentIndex(0)

        def _show_service_message(kind, message):
            label = window.findChild(QtWidgets.QLabel, "labelServiceNotice")
            if label:
                label.setText(message)
            if kind == "error":
                QtWidgets.QMessageBox.warning(window, "Lỗi", message)
            elif False and kind == "success":
                QtWidgets.QMessageBox.information(window, "Thành công", message)

        def load_active_sessions_to_table():
            table = window.findChild(QtWidgets.QTableWidget, "tableActiveSessions")
            if not table:
                return
            try:
                from server.app.services.session_service import SessionService
                result = SessionService().get_all_active_sessions()
                sessions = result.get('data', []) if result.get('status') == 'success' else []
            except Exception as e:
                print(f"[ERROR] Load active sessions: {e}")
                sessions = []

            table.setRowCount(len(sessions))
            header3 = table.horizontalHeaderItem(3).text() if table.columnCount() > 3 and table.horizontalHeaderItem(3) else ""
            for row, session in enumerate(sessions):
                duration = session.get('THOIGIANPHUT') or session.get('THOIGIANHIENTAI') or session.get('TONGTHOIGIANPHUT') or 0
                common = [
                    session.get('MAPHIEN', ''),
                    session.get('TENKHACHHANG', ''),
                    session.get('TENMAY', ''),
                ]
                if 'Loại' in header3:
                    values = common + [
                        session.get('LOAIMAY', ''),
                        _fmt_datetime(session.get('THOIGIANBATDAU', '')),
                        f"{duration} phút",
                        _fmt_money(session.get('DONGIAGIO', 0)),
                        _fmt_money(session.get('TIENTAMTINH', 0)),
                        session.get('TRANGTHAI', ''),
                    ]
                else:
                    values = common + [
                        _fmt_datetime(session.get('THOIGIANBATDAU', '')),
                        f"{duration} phút",
                        _fmt_money(session.get('DONGIAGIO', 0)),
                        _fmt_money(session.get('TIENTAMTINH', 0)),
                        session.get('TRANGTHAI', ''),
                        '',
                    ]
                for col, value in enumerate(values[:table.columnCount()]):
                    table.setItem(row, col, _table_item(value))

            combo_session = window.findChild(QtWidgets.QComboBox, "comboOrderSession")
            if combo_session:
                current = combo_session.currentData()
                combo_session.blockSignals(True)
                combo_session.clear()
                combo_session.addItem("Chọn phiên đang chơi", None)
                for session in sessions:
                    combo_session.addItem(
                        f"{session.get('MAPHIEN', '')} - {session.get('TENMAY', '')} - {session.get('TENKHACHHANG', '')}",
                        session.get('MAPHIEN'),
                    )
                if current is not None:
                    for i in range(combo_session.count()):
                        if str(combo_session.itemData(i)) == str(current):
                            combo_session.setCurrentIndex(i)
                            break
                combo_session.blockSignals(False)

        def load_services_to_table():
            table = window.findChild(QtWidgets.QTableWidget, "tableServices")
            if not table:
                return
            try:
                from server.app.repositories.service_repository import ServiceRepository
                services = ServiceRepository().get_all()
            except Exception as e:
                print(f"[ERROR] Load services: {e}")
                services = []

            search = window.findChild(QtWidgets.QLineEdit, "lineEditServiceSearch")
            type_filter = window.findChild(QtWidgets.QComboBox, "comboServiceType")
            keyword = search.text().strip().lower() if search else ""
            selected_type = type_filter.currentText().strip() if type_filter else ""

            filtered_services = []
            for service in services:
                haystack = f"{service.get('MADICHVU', '')} {service.get('TENDICHVU', '')}".lower()
                if keyword and keyword not in haystack:
                    continue
                service_type = str(service.get('LOAIDICHVU', ''))
                if selected_type and not selected_type.startswith("Tất cả"):
                    normalized_filter = "KHÁC" if selected_type == "DỊCH VỤ KHÁC" else selected_type
                    if service_type != normalized_filter:
                        continue
                filtered_services.append(service)

            table.setRowCount(len(filtered_services))
            for row, service in enumerate(filtered_services):
                if table.columnCount() >= 8:
                    values = [
                        service.get('MADICHVU', ''),
                        service.get('TENDICHVU', ''),
                        service.get('LOAIDICHVU', ''),
                        _fmt_money(service.get('DONGIA', 0)),
                        service.get('SOLUONGTON', 0),
                        service.get('DONVI', ''),
                        service.get('TRANGTHAI', ''),
                        '',
                    ]
                else:
                    values = [
                        service.get('MADICHVU', ''),
                        service.get('TENDICHVU', ''),
                        service.get('LOAIDICHVU', ''),
                        _fmt_money(service.get('DONGIA', 0)),
                        service.get('SOLUONGTON', 0),
                        service.get('TRANGTHAI', ''),
                        '',
                    ]
                for col, value in enumerate(values[:table.columnCount()]):
                    table.setItem(row, col, _table_item(value))

            stats = {
                "valueServiceTotal": len(services),
                "valueFood": sum(1 for s in services if s.get('LOAIDICHVU') == 'ĐỒ ĂN'),
                "valueDrink": sum(1 for s in services if s.get('LOAIDICHVU') == 'NƯỚC UỐNG'),
                "valueGameCard": sum(1 for s in services if s.get('LOAIDICHVU') == 'THẺ GAME'),
                "valueLowStock": sum(1 for s in services if int(s.get('SOLUONGTON') or 0) <= 5),
            }
            for label_name, value in stats.items():
                label = window.findChild(QtWidgets.QLabel, label_name)
                if label:
                    label.setText(str(value))

            empty_label = window.findChild(QtWidgets.QLabel, "labelServiceEmpty")
            if empty_label:
                empty_label.setVisible(len(filtered_services) == 0)
            loading_label = window.findChild(QtWidgets.QLabel, "labelServiceLoading")
            if loading_label:
                loading_label.setVisible(False)

            combo = window.findChild(QtWidgets.QComboBox, "comboOrderService")
            if combo:
                current = combo.currentData()
                combo.blockSignals(True)
                combo.clear()
                combo.addItem("Chọn dịch vụ", None)
                for service in services:
                    if service.get('TRANGTHAI') != 'ĐANG BÁN':
                        continue
                    combo.addItem(
                        f"{service.get('TENDICHVU', '')} - {_fmt_money(service.get('DONGIA', 0))}",
                        service.get('MADICHVU'),
                    )
                if current is not None:
                    for i in range(combo.count()):
                        if str(combo.itemData(i)) == str(current):
                            combo.setCurrentIndex(i)
                            break
                combo.blockSignals(False)

        def load_service_order_details(order_id=None):
            table = window.findChild(QtWidgets.QTableWidget, "tableServiceOrderDetails")
            if not table:
                return
            order_id = order_id or _selected_first_column_int(window.findChild(QtWidgets.QTableWidget, "tableServiceOrders"))
            if not order_id:
                table.setRowCount(0)
                return
            try:
                from server.app.repositories.service_repository import ServiceOrderRepository
                details = ServiceOrderRepository().get_details(order_id)
            except Exception as e:
                print(f"[ERROR] Load service order details: {e}")
                details = []

            table.setRowCount(len(details))
            for row, detail in enumerate(details):
                values = [
                    detail.get('MADONDICHVU', order_id),
                    detail.get('MADICHVU', ''),
                    detail.get('TENDICHVU', ''),
                    detail.get('SOLUONG', 0),
                    _fmt_money(detail.get('DONGIA', 0)),
                    _fmt_money(detail.get('THANHTIEN', 0)),
                    detail.get('GHICHU', ''),
                ]
                for col, value in enumerate(values[:table.columnCount()]):
                    table.setItem(row, col, _table_item(value))

        def _service_order_from_table_row(table, row):
            if not table or row < 0:
                return None, ""
            id_item = table.item(row, 0)
            status_item = table.item(row, 6) if table.columnCount() > 6 else None
            if not id_item:
                return None, ""
            order_id = id_item.data(_dashboard_item_role())
            if order_id is None:
                order_id = id_item.text()
            try:
                order_id = int(order_id)
            except (TypeError, ValueError):
                order_id = None
            status = status_item.text() if status_item else ""
            return order_id, status

        def _show_service_order_context_menu(pos):
            table = window.findChild(QtWidgets.QTableWidget, "tableServiceOrders")
            if not table:
                return
            item = table.itemAt(pos)
            if not item:
                return

            row = item.row()
            table.setCurrentCell(row, item.column())
            table.selectRow(row)
            order_id, status = _service_order_from_table_row(table, row)
            if not order_id:
                return
            load_service_order_details(order_id)

            menu = QtWidgets.QMenu(table)
            action_done = menu.addAction(f"Xác nhận đã giao đơn #{order_id}")
            action_done.setEnabled(_dashboard_status_pending(status))
            if not _dashboard_status_pending(status):
                action_done.setText(f"Đơn #{order_id} không còn đang chờ")

            chosen = menu.exec(table.viewport().mapToGlobal(pos))
            if chosen == action_done and action_done.isEnabled():
                _mark_recent_service_delivered(order_id)

        def load_service_orders_to_table():
            table = window.findChild(QtWidgets.QTableWidget, "tableServiceOrders")
            if not table:
                return
            selected_order = _selected_first_column_int(table)
            try:
                from server.app.repositories.service_repository import ServiceOrderRepository
                orders = ServiceOrderRepository().get_all()
            except Exception as e:
                print(f"[ERROR] Load service orders: {e}")
                orders = []

            status_filter = window.findChild(QtWidgets.QComboBox, "comboServiceOrderStatusFilter")
            selected_status = status_filter.currentText().strip() if status_filter else ""
            if selected_status and not selected_status.startswith("Tất cả"):
                orders = [order for order in orders if str(order.get('TRANGTHAI', '')) == selected_status]

            table.setRowCount(len(orders))
            restore_row = -1
            for row, order in enumerate(orders):
                order_id = order.get('MADONDICHVU', '')
                if selected_order is not None and str(order_id) == str(selected_order):
                    restore_row = row
                values = [
                    order_id,
                    order.get('MAPHIEN', ''),
                    order.get('TENKHACHHANG', ''),
                    order.get('TENMAY', ''),
                    _fmt_datetime(order.get('THOIGIANGOI', '')),
                    _fmt_money(order.get('TONGTIEN', 0)),
                    order.get('TRANGTHAI', ''),
                    order.get('TENNHANVIEN', ''),
                    order.get('GHICHU', ''),
                    '',
                ]
                for col, value in enumerate(values[:table.columnCount()]):
                    item = _table_item(value)
                    item.setData(_dashboard_item_role(), order_id)
                    item.setData(_dashboard_item_role(1), order.get('TRANGTHAI', ''))
                    table.setItem(row, col, item)

            if restore_row >= 0:
                table.selectRow(restore_row)
            elif orders:
                table.selectRow(0)
            if not table.property("_serviceOrderContextConnected"):
                table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
                table.customContextMenuRequested.connect(_show_service_order_context_menu)
                table.setProperty("_serviceOrderContextConnected", True)
            load_service_order_details()

        def _selected_service_from_table():
            service_id = _get_selected_service_id()
            if not service_id:
                return None
            try:
                from server.app.repositories.service_repository import ServiceRepository
                return ServiceRepository().get_by_id(service_id)
            except Exception as e:
                print(f"[ERROR] Get selected service: {e}")
                return None

        def _create_service_from_data(data):
            name = str(data.get("TENDICHVU", "")).strip()
            service_type = _service_type_for_db(data.get("LOAIDICHVU"))
            price = _parse_number(data.get("DONGIA"), 0)
            stock = int(_parse_number(data.get("SOLUONGTON"), 0))
            status = str(data.get("TRANGTHAI") or "ĐANG BÁN").strip() or "ĐANG BÁN"

            if not name:
                return False, "Tên dịch vụ không được rỗng."
            if price < 0:
                return False, "Đơn giá không hợp lệ."
            if stock < 0:
                return False, "Số lượng tồn không hợp lệ."

            try:
                from server.app.repositories.service_repository import ServiceRepository
                repo = ServiceRepository()
                service_id = repo.create(name, service_type, price, stock)
                if not service_id:
                    return False, "Không tạo được dịch vụ. Kiểm tra kết nối database."
                if status != "ĐANG BÁN":
                    repo.update(service_id, TRANGTHAI=status)
                refresh_realtime_tables()
                return True, f"Đã thêm dịch vụ #{service_id}."
            except Exception as e:
                return False, f"Lỗi thêm dịch vụ: {e}"

        def _save_service_from_panel():
            data = _get_service_form_values()
            service_id = data.get("MADICHVU")
            if not service_id:
                success, message = _create_service_from_data(data)
                _show_service_message("success" if success else "error", message)
                if success:
                    _clear_service_form()
                return

            if not data.get("TENDICHVU"):
                _show_service_message("error", "Tên dịch vụ không được rỗng.")
                return

            try:
                from server.app.repositories.service_repository import ServiceRepository
                repo = ServiceRepository()
                success = repo.update(
                    service_id,
                    TENDICHVU=data["TENDICHVU"],
                    LOAIDICHVU=data["LOAIDICHVU"],
                    DONGIA=data["DONGIA"],
                    SOLUONGTON=data["SOLUONGTON"],
                    TRANGTHAI=data["TRANGTHAI"],
                )
                if not success:
                    _show_service_message("error", "Không cập nhật được dịch vụ.")
                    return
                refresh_realtime_tables()
                _show_service_message("success", f"Đã lưu dịch vụ #{service_id}.")
            except Exception as e:
                _show_service_message("error", f"Lỗi lưu dịch vụ: {e}")

        def _new_service_from_panel():
            table = window.findChild(QtWidgets.QTableWidget, "tableServices")
            if table:
                table.clearSelection()
            _clear_service_form()
            title = window.findChild(QtWidgets.QLabel, "formServiceTitle")
            if title:
                title.setText("Tạo dịch vụ mới")
            _show_service_message("info", "Nhập thông tin rồi bấm Lưu. Mã DV sẽ tự sinh khi thêm mới.")
            name_input = window.findChild(QtWidgets.QLineEdit, "lineEditTENDICHVU")
            if name_input:
                name_input.setFocus()

        def _open_add_service_dialog():
            try:
                from Giaodien.Server.ui_components.dialog_builder import show_component_dialog

                def add_callback(form_data):
                    return _create_service_from_data(form_data)

                show_component_dialog(
                    window,
                    "services/add_service.json",
                    QtCore,
                    QtWidgets,
                    on_success_callback=add_callback,
                )
            except Exception as e:
                _show_service_message("error", f"Không mở được form thêm dịch vụ: {e}")

        def _edit_selected_service():
            service = _selected_service_from_table()
            if not service:
                _show_service_message("error", "Vui lòng chọn dịch vụ cần sửa.")
                return
            _fill_service_form(service)
            _show_service_message("info", "Đã đưa dịch vụ lên panel bên phải. Sửa thông tin rồi bấm Lưu dịch vụ.")

        def _delete_selected_service():
            service_id = _get_selected_service_id()
            if not service_id:
                _show_service_message("error", "Vui lòng chọn dịch vụ cần xóa.")
                return
            reply = QtWidgets.QMessageBox.question(
                window,
                "Xác nhận xóa",
                f"Xóa dịch vụ #{service_id}? Nếu dịch vụ đã có trong đơn, database có thể không cho xóa.",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No,
            )
            if reply != QtWidgets.QMessageBox.StandardButton.Yes:
                return
            try:
                from server.app.repositories.service_repository import ServiceRepository
                success = ServiceRepository().delete(service_id)
                if not success:
                    _show_service_message("error", "Không xóa được dịch vụ. Dịch vụ có thể đã phát sinh đơn.")
                    return
                _clear_service_form()
                refresh_realtime_tables()
                _show_service_message("success", f"Đã xóa dịch vụ #{service_id}.")
            except Exception as e:
                _show_service_message("error", f"Lỗi xóa dịch vụ: {e}")

        def _update_selected_stock():
            service = _selected_service_from_table()
            if not service:
                _show_service_message("error", "Vui lòng chọn dịch vụ cần cập nhật tồn kho.")
                return
            current = int(service.get("SOLUONGTON") or 0)
            value, ok = QtWidgets.QInputDialog.getInt(
                window,
                "Cập nhật số lượng tồn",
                f"Số lượng tồn mới cho {service.get('TENDICHVU', '')}:",
                current,
                0,
                1000000,
                1,
            )
            if not ok:
                return
            try:
                from server.app.repositories.service_repository import ServiceRepository
                success = ServiceRepository().update(service.get("MADICHVU"), SOLUONGTON=value)
                if not success:
                    _show_service_message("error", "Không cập nhật được số lượng tồn.")
                    return
                refresh_realtime_tables()
                _show_service_message("success", "Đã cập nhật số lượng tồn.")
            except Exception as e:
                _show_service_message("error", f"Lỗi cập nhật tồn kho: {e}")

        def _update_quick_order_amounts():
            service_id = None
            service_combo = window.findChild(QtWidgets.QComboBox, "comboOrderService")
            qty_input = window.findChild(QtWidgets.QLineEdit, "lineEditOrderQuantity")
            unit_input = window.findChild(QtWidgets.QLineEdit, "lineEditOrderUnitPrice")
            total_input = window.findChild(QtWidgets.QLineEdit, "lineEditOrderTotal")
            if service_combo:
                service_id = service_combo.currentData()
            if not service_id:
                if unit_input:
                    unit_input.clear()
                if total_input:
                    total_input.clear()
                return
            try:
                from server.app.repositories.service_repository import ServiceRepository
                service = ServiceRepository().get_by_id(int(service_id))
                price = float(service.get("DONGIA") or 0) if service else 0
            except Exception:
                price = 0
            quantity = int(_parse_number(qty_input.text() if qty_input else "1", 1))
            if quantity <= 0:
                quantity = 1
            if False and unit_input:
                unit_input.setText(_fmt_money(price))
            if total_input:
                total_input.setText(_fmt_money(price * quantity))

        def _create_quick_service_order():
            session_combo = window.findChild(QtWidgets.QComboBox, "comboOrderSession")
            service_combo = window.findChild(QtWidgets.QComboBox, "comboOrderService")
            qty_input = window.findChild(QtWidgets.QLineEdit, "lineEditOrderQuantity")
            status_combo = window.findChild(QtWidgets.QComboBox, "comboOrderStatus")

            session_id = session_combo.currentData() if session_combo else None
            service_id = service_combo.currentData() if service_combo else None
            quantity = int(_parse_number(qty_input.text() if qty_input else "", 0))
            if not session_id:
                _show_service_message("error", "Vui lòng chọn phiên/máy đang chơi.")
                return
            if not service_id:
                _show_service_message("error", "Vui lòng chọn dịch vụ.")
                return
            if quantity <= 0:
                _show_service_message("error", "Số lượng phải lớn hơn 0.")
                return

            try:
                from server.app.services.service_order_service import ServiceOrderService
                from server.app.repositories.service_repository import ServiceOrderRepository
                result = ServiceOrderService().create_order(
                    int(session_id),
                    [{"madichvu": int(service_id), "soluong": quantity}],
                )
                if result.get("status") != "success":
                    _show_service_message("error", result.get("message", "Tạo đơn thất bại."))
                    return
                order_id = result.get("data", {}).get("order_id")
                wanted_status = status_combo.currentText() if status_combo else "ĐÃ GỌI"
                if order_id and wanted_status and wanted_status != "TRANGTHAI đơn" and wanted_status != "ĐÃ GỌI":
                    ServiceOrderRepository().update_status(order_id, wanted_status)
                if qty_input:
                    qty_input.clear()
                refresh_realtime_tables()
                tabs = window.findChild(QtWidgets.QTabWidget, "tabServices")
                if tabs:
                    tabs.setCurrentIndex(1)
                _show_service_message("success", result.get("message", "Đã tạo đơn dịch vụ."))
            except Exception as e:
                _show_service_message("error", f"Lỗi tạo đơn dịch vụ: {e}")

        def _system_log_search_text():
            for widget_name in ("lineEditSystemLogSearch", "lineEditSystemLogSearchStandalone"):
                widget = window.findChild(QtWidgets.QLineEdit, widget_name)
                if widget and widget.text().strip():
                    return widget.text().strip().lower()
            return ""

        def _system_log_value(log, *keys, default=""):
            for key in keys:
                value = log.get(key)
                if value not in (None, ""):
                    return value
            return default

        def _configure_system_log_ui():
            for widget_name in (
                "cardLogToday",
                "cardLogCreate",
                "cardLogUpdate",
                "cardLogDelete",
                "cardLogPayment",
            ):
                widget = window.findChild(QtWidgets.QWidget, widget_name)
                if widget:
                    widget.hide()

            for line_name in ("lineEditSystemLogSearch", "lineEditSystemLogSearchStandalone"):
                line = window.findChild(QtWidgets.QLineEdit, line_name)
                if line:
                    try:
                        line.textChanged.connect(lambda *_: load_system_logs_to_table())
                    except Exception:
                        pass

            btn_export = window.findChild(QtWidgets.QPushButton, "btnExportSystemLog")
            if btn_export:
                try:
                    btn_export.clicked.disconnect()
                except Exception:
                    pass
                btn_export.clicked.connect(_export_system_log_csv)

        def _export_system_log_csv():
            try:
                from server.app.repositories.log_repository import LogRepository
                logs = LogRepository().get_all(limit=1000)
            except Exception as e:
                print(f"[ERROR] Export system log: {e}")
                logs = []

            if not logs:
                QtWidgets.QMessageBox.warning(
                    window, "Xuất nhật ký", "Chưa có nhật ký hệ thống để xuất."
                )
                return

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            default_name = f"nhat_ky_he_thong_{timestamp}.csv"
            desktop = str(Path.home() / "Desktop" / default_name)

            path, selected_filter = QtWidgets.QFileDialog.getSaveFileName(
                window,
                "Lưu nhật ký hệ thống",
                desktop,
                "CSV (*.csv);;Tất cả (*.*)",
            )
            if not path:
                return

            try:
                import csv

                headers = [
                    "MANHATKY", "THOIGIAN", "TENTAIKHOAN", "HANHDONG",
                    "DOITUONG", "MADOITUONG", "NOIDUNG", "DIACHIIP", "KETQUA",
                ]
                with open(path, "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.writer(f)
                    writer.writerow(headers)
                    for log in logs:
                        writer.writerow([
                            log.get("MANHATKY", ""),
                            log.get("THOIGIAN", ""),
                            log.get("TENTAIKHOAN", "") or log.get("TAIKHOAN", ""),
                            log.get("HANHDONG", ""),
                            log.get("DOITUONG", ""),
                            log.get("MADOITUONG", ""),
                            log.get("NOIDUNG", ""),
                            log.get("DIACHIIP", "") or log.get("IP", ""),
                            log.get("KETQUA", "") or log.get("TRANGTHAI", ""),
                        ])

                QtWidgets.QMessageBox.information(
                    window, "Xuất nhật ký",
                    f"Đã lưu {len(logs)} dòng vào:\n{path}",
                )
            except Exception as e:
                QtWidgets.QMessageBox.critical(
                    window, "Lỗi xuất nhật ký",
                    f"Không thể lưu file:\n{e}",
                )

        def load_system_logs_to_table():
            tables = [
                window.findChild(QtWidgets.QTableWidget, "tableSystemLogs"),
                window.findChild(QtWidgets.QTableWidget, "tableSystemLogsStandalone"),
            ]
            try:
                from server.app.repositories.log_repository import LogRepository
                logs = LogRepository().get_all(limit=100)
            except Exception as e:
                print(f"[ERROR] Load system logs: {e}")
                logs = []

            search_text = _system_log_search_text()
            filtered_logs = []
            for log in logs:
                if search_text:
                    haystack = " ".join(str(value or "") for value in log.values()).lower()
                    if search_text not in haystack:
                        continue
                filtered_logs.append(log)

            for table in [t for t in tables if t is not None]:
                table.setRowCount(len(filtered_logs))
                for row, log in enumerate(filtered_logs):
                    account = _system_log_value(log, "TENTAIKHOAN", "TAIKHOAN", "MATAIKHOAN", default="-")
                    ip = _system_log_value(log, "IP", "DIACHIIP", "IPADDRESS", default="")
                    result = _system_log_value(log, "KETQUA", "KET_QUA", "TRANGTHAI", default="OK")
                    if table.columnCount() >= 9:
                        values = [
                            log.get('MANHATKY', ''),
                            _fmt_datetime(log.get('THOIGIAN', '')),
                            account,
                            log.get('HANHDONG', ''),
                            log.get('DOITUONG', ''),
                            log.get('MADOITUONG', ''),
                            log.get('NOIDUNG', ''),
                            ip,
                            result,
                        ]
                    elif table.columnCount() >= 8:
                        values = [
                            log.get('MANHATKY', ''),
                            _fmt_datetime(log.get('THOIGIAN', '')),
                            account,
                            log.get('HANHDONG', ''),
                            log.get('DOITUONG', ''),
                            log.get('NOIDUNG', ''),
                            ip,
                            result,
                        ]
                    else:
                        values = [
                            _fmt_datetime(log.get('THOIGIAN', '')),
                            account,
                            log.get('HANHDONG', ''),
                            log.get('DOITUONG', ''),
                            log.get('NOIDUNG', ''),
                            ip,
                        ]
                    for col, value in enumerate(values[:table.columnCount()]):
                        table.setItem(row, col, _table_item(value))
                table.resizeColumnsToContents()

            empty_label = window.findChild(QtWidgets.QLabel, "labelSystemLogEmpty")
            if empty_label:
                empty_label.setVisible(len(filtered_logs) == 0)
                if search_text:
                    empty_label.setText("Khong co nhat ky phu hop voi bo loc.")
                else:
                    empty_label.setText("Chua co nhat ky he thong.")
            loading_label = window.findChild(QtWidgets.QLabel, "labelSystemLogLoading")
            if loading_label:
                loading_label.setVisible(False)

        def configure_service_management_ui():
            """Rebuild the service page around one quick-edit flow."""
            page = window.findChild(QtWidgets.QWidget, "pageService")
            tables_layout = window.findChild(QtWidgets.QVBoxLayout, "serviceTablesLayout")
            if not page or not tables_layout or window.findChild(QtWidgets.QFrame, "compactServiceEditor"):
                return

            editor = QtWidgets.QFrame(page)
            editor.setObjectName("compactServiceEditor")
            editor.setStyleSheet(
                "QFrame#compactServiceEditor { background:#FFFFFF; border:1px solid #D8E2EF; border-radius:10px; }"
            )
            row = QtWidgets.QHBoxLayout(editor)
            row.setContentsMargins(10, 10, 10, 10)
            row.setSpacing(8)

            def field_box(title, widget, width=None, stretch=0):
                box = QtWidgets.QWidget(editor)
                layout = QtWidgets.QVBoxLayout(box)
                layout.setContentsMargins(0, 0, 0, 0)
                layout.setSpacing(4)
                label = QtWidgets.QLabel(title, box)
                label.setStyleSheet("color:#475569;font-size:11px;font-weight:700;")
                layout.addWidget(label)
                if width:
                    widget.setFixedWidth(width)
                layout.addWidget(widget)
                row.addWidget(box, stretch)

            id_input = window.findChild(QtWidgets.QLineEdit, "lineEditMADICHVU")
            name_input = window.findChild(QtWidgets.QLineEdit, "lineEditTENDICHVU")
            type_combo = window.findChild(QtWidgets.QComboBox, "comboLOAIDICHVU")
            price_input = window.findChild(QtWidgets.QLineEdit, "lineEditDONGIA_DICHVU")
            stock_input = window.findChild(QtWidgets.QLineEdit, "lineEditSOLUONGTON")
            unit_input = window.findChild(QtWidgets.QLineEdit, "lineEditDONVI_DICHVU")

            status_combo = window.findChild(QtWidgets.QComboBox, "comboTRANGTHAI_DICHVU")
            if status_combo is None:
                status_combo = QtWidgets.QComboBox(editor)
                status_combo.setObjectName("comboTRANGTHAI_DICHVU")
            if type_combo:
                type_combo.clear()
                type_combo.addItems(["ĐỒ ĂN", "NƯỚC UỐNG", "THẺ GAME", "KHÁC"])
                status_combo.addItems(["ĐANG BÁN", "NGỪNG BÁN"])

            if status_combo:
                status_combo.clear()
                status_combo.addItems(["ĐANG BÁN", "NGỪNG BÁN"])

            for widget, placeholder in [
                (id_input, "Tự sinh"),
                (name_input, "Tên dịch vụ"),
                (price_input, "Giá bán"),
                (stock_input, "Tồn"),
                (unit_input, "Đơn vị"),
            ]:
                if widget:
                    widget.setPlaceholderText(placeholder)
            if id_input:
                id_input.setReadOnly(True)
                id_input.setStyleSheet("background:#F8FAFC;color:#64748B;")

            if id_input:
                field_box("Mã", id_input, 72)
            if name_input:
                field_box("Tên dịch vụ", name_input, None, 2)
            if type_combo:
                field_box("Loại", type_combo, 150)
            if price_input:
                field_box("Đơn giá", price_input, 120)
            if stock_input:
                field_box("Tồn", stock_input, 86)
            if unit_input:
                field_box("Đơn vị", unit_input, 86)
            field_box("Trạng thái", status_combo, 130)

            action_box = QtWidgets.QWidget(editor)
            action_layout = QtWidgets.QVBoxLayout(action_box)
            action_layout.setContentsMargins(0, 0, 0, 0)
            action_layout.setSpacing(6)
            for btn_name, text in [
                ("btnAddService", "Tạo mới"),
                ("btnSaveService", "Lưu"),
                ("btnDeleteService", "Xóa"),
            ]:
                btn = window.findChild(QtWidgets.QPushButton, btn_name)
                if btn:
                    btn.setText(text)
                    btn.setMinimumWidth(100)
                    action_layout.addWidget(btn)
            notice = window.findChild(QtWidgets.QLabel, "labelServiceNotice")
            if notice:
                notice.setWordWrap(True)
                notice.setText("Chọn dòng để sửa, hoặc bấm Tạo mới rồi Lưu.")
                notice.setMinimumWidth(180)
                action_layout.addWidget(notice)
            row.addWidget(action_box)
            tables_layout.insertWidget(0, editor)

            old_form = window.findChild(QtWidgets.QFrame, "formServicePanel")
            if old_form:
                old_form.hide()
            quick_order = window.findChild(QtWidgets.QFrame, "quickOrderPanel")
            if quick_order:
                quick_order.hide()
            for btn_name in ["btnEditService", "btnUpdateStock", "btnCreateServiceOrder", "btnMarkOrderDelivered", "btnCancelServiceOrder"]:
                btn = window.findChild(QtWidgets.QPushButton, btn_name)
                if btn:
                    btn.hide()

            table = window.findChild(QtWidgets.QTableWidget, "tableServices")
            if table:
                table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
                table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
                table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
                table.setAlternatingRowColors(True)
                table.verticalHeader().setVisible(False)
                table.setColumnHidden(5, True)
                table.setColumnHidden(7, True)
                table.setColumnWidth(0, 70)
                table.setColumnWidth(1, 260)
                table.setColumnWidth(2, 130)
                table.setColumnWidth(3, 120)
                table.setColumnWidth(4, 90)
                table.setColumnWidth(5, 80)
                table.setColumnWidth(6, 120)

            search = window.findChild(QtWidgets.QLineEdit, "lineEditServiceSearch")
            if search:
                search.setPlaceholderText("Tìm theo mã hoặc tên dịch vụ")
            order_filter = window.findChild(QtWidgets.QComboBox, "comboServiceOrderStatusFilter")
            if order_filter:
                order_filter.hide()

            tabs = window.findChild(QtWidgets.QTabWidget, "tabServices")
            if tabs:
                def sync_tab(index=None):
                    current = tabs.currentWidget().objectName() if tabs.currentWidget() else ""
                    is_catalog = current == "tabServiceCatalog"
                    editor.setVisible(is_catalog)
                    if quick_order:
                        quick_order.setVisible(not is_catalog)
                    if order_filter:
                        order_filter.setVisible(not is_catalog)
                    for btn_name in ["btnMarkOrderDelivered", "btnCancelServiceOrder", "btnCreateServiceOrder"]:
                        btn = window.findChild(QtWidgets.QPushButton, btn_name)
                        if btn:
                            btn.setVisible(not is_catalog)
                tabs.currentChanged.connect(sync_tab)
                sync_tab()

        # ==================== PLAYTIME MANAGEMENT ====================
        _playtime_active_sessions = []
        _playtime_history_sessions = []

        def _session_duration_text(minutes):
            try:
                minutes = int(minutes or 0)
            except (TypeError, ValueError):
                minutes = 0
            hours, mins = divmod(max(0, minutes), 60)
            return f"{hours:02d}:{mins:02d} ({minutes} phut)"

        def _parse_session_datetime(value):
            if not value:
                return None
            if isinstance(value, datetime):
                return value
            text = str(value).replace("T", " ").strip()
            if "." in text:
                text = text.split(".", 1)[0]
            for fmt in (None, "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
                try:
                    return datetime.fromisoformat(text) if fmt is None else datetime.strptime(text, fmt)
                except (TypeError, ValueError):
                    continue
            return None

        def _session_minutes_today(session, active=False):
            now = datetime.now()
            day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = day_start + timedelta(days=1)

            start = _parse_session_datetime(session.get("THOIGIANBATDAU"))
            end = now if active else _parse_session_datetime(session.get("THOIGIANKETTHUC"))
            if start and not end and not active:
                minutes = int(session.get("TONGTHOIGIANPHUT") or 0)
                end = start + timedelta(minutes=max(0, minutes))
            if start and end:
                overlap_start = max(start, day_start)
                overlap_end = min(end, day_end, now)
                if overlap_end <= overlap_start:
                    return 0
                return int((overlap_end - overlap_start).total_seconds() // 60)

            fallback_date = end or start
            if fallback_date and fallback_date.date() != now.date():
                return 0
            return int(session.get("THOIGIANPHUT") or session.get("TONGTHOIGIANPHUT") or 0)

        def _session_id_from_table(table):
            if not table:
                return None
            selected = table.selectedIndexes()
            if not selected:
                return None
            item = table.item(selected[0].row(), 0)
            if not item:
                return None
            try:
                return int(str(item.text()).strip())
            except (TypeError, ValueError):
                return None

        def _selected_playtime_session():
            table = window.findChild(QtWidgets.QTableWidget, "tableActiveSessions")
            session_id = _session_id_from_table(table)
            if session_id is None:
                return None
            for session in _playtime_active_sessions:
                try:
                    if int(session.get("MAPHIEN")) == session_id:
                        return session
                except (TypeError, ValueError):
                    continue
            return None

        def _enrich_active_session(session):
            row = dict(session or {})
            machine_id = row.get("MAMAY")
            machine_name = str(row.get("TENMAY") or "").strip()
            row["SOCKET_ONLINE"] = find_connected_client(machine_id, machine_name) is not None
            if not row["SOCKET_ONLINE"]:
                row["TRANGTHAI_HIENTHI"] = "PHIÊN TREO / CHƯA KẾT NỐI"
            else:
                row["TRANGTHAI_HIENTHI"] = row.get("TRANGTHAI", "ĐANG CHƠI")
            sodu = row.get("SODUKHACHHANG", 0)
            try:
                from server.app.repositories.customer_repository import CustomerRepository
                makh = row.get("MAKHACHHANG")
                customer = CustomerRepository().get_by_id(makh) if makh else None
                if customer:
                    sodu = customer.get("SODU", sodu)
            except Exception:
                pass
            try:
                sodu = float(sodu or 0)
            except (TypeError, ValueError):
                sodu = 0.0
            price = float(row.get("DONGIAGIO") or 0)
            charged = max(0.0, float(row.get("THANHTIEN") or 0))
            estimate = max(charged, float(row.get("TIENTAMTINH") or 0))
            row["SODUKHACHHANG"] = sodu
            row["TIENDATRU"] = charged
            row["TIENTAMTINH"] = estimate
            row["PHUTCONLAI"] = int(sodu / (price / 60)) if price > 0 and sodu > 0 else 0
            return row

        def _load_playtime_data():
            active = []
            history = []
            try:
                from server.app.services.session_service import SessionService
                result = SessionService().get_all_active_sessions()
                active = result.get("data", []) if result.get("status") == "success" else []
            except Exception as e:
                print(f"[ERROR] Load active sessions: {e}")
            try:
                from server.app.repositories.session_repository import SessionRepository
                history = SessionRepository().get_ended_sessions(100)
            except Exception as e:
                print(f"[ERROR] Load session history: {e}")
            return [_enrich_active_session(s) for s in active], history

        def _filter_playtime_rows(rows, active_table=True):
            search = window.findChild(QtWidgets.QLineEdit, "lineEditPlaytimeSearch")
            status_combo = window.findChild(QtWidgets.QComboBox, "comboPlaytimeStatus")
            keyword = search.text().strip().lower() if search else ""
            status_index = status_combo.currentIndex() if status_combo else 0
            filtered = []
            for session in rows:
                haystack = " ".join(str(session.get(k, "")) for k in [
                    "MAPHIEN", "TENKHACHHANG", "TENMAY", "TRANGTHAI"
                ]).lower()
                if keyword and keyword not in haystack:
                    continue
                if status_index == 1 and not active_table:
                    continue
                if status_index == 2 and active_table:
                    continue
                filtered.append(session)
            return filtered

        def _update_playtime_detail(session=None):
            title = window.findChild(QtWidgets.QLabel, "sessionDetailTitle")
            subtitle = window.findChild(QtWidgets.QLabel, "sessionDetailSubtitle")
            value_balance = window.findChild(QtWidgets.QLabel, "valueBalance")
            value_price = window.findChild(QtWidgets.QLabel, "valuePricePerHour")
            value_duration = window.findChild(QtWidgets.QLabel, "valueDuration")
            value_cost = window.findChild(QtWidgets.QLabel, "valueEstimatedCost")
            warning = window.findChild(QtWidgets.QLabel, "lowTimeWarning")
            if not session:
                if title:
                    title.setText("PHIEN DANG CHOI")
                if subtitle:
                    subtitle.setText("Chon mot phien de xem chi tiet")
                if value_balance:
                    value_balance.setText("0 VND")
                if value_price:
                    value_price.setText("0d/gio")
                if value_duration:
                    value_duration.setText("00:00")
                if value_cost:
                    value_cost.setText("0 VND")
                if warning:
                    warning.setVisible(False)
                return

            duration = int(session.get("THOIGIANPHUT") or session.get("TONGTHOIGIANPHUT") or 0)
            remaining = int(session.get("PHUTCONLAI") or 0)
            if title:
                title.setText(f"#{session.get('MAPHIEN', '')} - {session.get('TENMAY', '')}")
            if subtitle:
                subtitle.setText(str(session.get("TENKHACHHANG") or "Khach"))
            if value_balance:
                value_balance.setText(_fmt_money(session.get("SODUKHACHHANG", 0)))
            if value_price:
                value_price.setText(f"{_fmt_money(session.get('DONGIAGIO', 0))}/gio")
            if value_duration:
                value_duration.setText(_session_duration_text(duration))
            if value_cost:
                value_cost.setText(
                    f"Tam tinh {_fmt_money(session.get('TIENTAMTINH', 0))} | Da tru {_fmt_money(session.get('TIENDATRU', 0))}"
                )
            if warning:
                warning.setVisible(remaining <= 15)
                warning.setText("Het tien/sap het tien. Neu la phien treo, dung nut Huy phien treo.")

        def _update_playtime_stats(active_sessions, history_sessions):
            live_sessions = [s for s in active_sessions if s.get("SOCKET_ONLINE")]
            active_minutes_today = sum(_session_minutes_today(s, active=True) for s in live_sessions)
            ended_minutes_today = sum(_session_minutes_today(s, active=False) for s in history_sessions)
            values = {
                "valuePlayingSessions": len(live_sessions),
                "valueMachinesUsing": len({s.get("MAMAY") for s in live_sessions if s.get("MAMAY")}),
                "valueTemporaryMoney": _fmt_money(sum(float(s.get("TIENTAMTINH") or 0) for s in live_sessions)),
                "valueEndedSessions": len(history_sessions),
            }
            total_minutes = active_minutes_today + ended_minutes_today
            values["valueTotalHoursToday"] = f"{total_minutes / 60:.1f} gio"
            for name, value in values.items():
                label = window.findChild(QtWidgets.QLabel, name)
                if label:
                    label.setText(str(value))

        def load_active_sessions_to_table():
            nonlocal _playtime_active_sessions, _playtime_history_sessions
            active_table = window.findChild(QtWidgets.QTableWidget, "tableActiveSessions")
            history_table = window.findChild(QtWidgets.QTableWidget, "tableSessionHistory")
            _playtime_active_sessions, _playtime_history_sessions = _load_playtime_data()
            active_rows = _filter_playtime_rows(_playtime_active_sessions, active_table=True)
            history_rows = _filter_playtime_rows(_playtime_history_sessions, active_table=False)

            if active_table:
                active_table.setColumnCount(9)
                active_table.setHorizontalHeaderLabels([
                    "Ma phien", "Khach hang", "May", "Loai may", "Bat dau",
                    "Da choi", "Don gia/gio", "Tam tinh / Da tru", "Trang thai"
                ])
                active_table.setRowCount(len(active_rows))
                for row, session in enumerate(active_rows):
                    duration = session.get("THOIGIANPHUT") or session.get("TONGTHOIGIANPHUT") or 0
                    values = [
                        session.get("MAPHIEN", ""),
                        session.get("TENKHACHHANG", ""),
                        session.get("TENMAY", ""),
                        session.get("LOAIMAY", ""),
                        _fmt_datetime(session.get("THOIGIANBATDAU", "")),
                        _session_duration_text(duration),
                        _fmt_money(session.get("DONGIAGIO", 0)),
                        f"{_fmt_money(session.get('TIENTAMTINH', 0))} / {_fmt_money(session.get('TIENDATRU', 0))}",
                        session.get("TRANGTHAI_HIENTHI") or session.get("TRANGTHAI", ""),
                    ]
                    for col, value in enumerate(values):
                        active_table.setItem(row, col, _table_item(value))
                active_table.resizeColumnsToContents()

            if history_table:
                history_table.setColumnCount(10)
                history_table.setHorizontalHeaderLabels([
                    "Ma phien", "Khach hang", "May", "Bat dau", "Ket thuc",
                    "Thoi luong", "Tien gio", "Dich vu", "Ma HD", "Trang thai"
                ])
                history_table.setRowCount(len(history_rows))
                for row, session in enumerate(history_rows):
                    values = [
                        session.get("MAPHIEN", ""),
                        session.get("TENKHACHHANG", ""),
                        session.get("TENMAY", ""),
                        _fmt_datetime(session.get("THOIGIANBATDAU", "")),
                        _fmt_datetime(session.get("THOIGIANKETTHUC", "")),
                        _session_duration_text(session.get("TONGTHOIGIANPHUT") or 0),
                        _fmt_money(session.get("THANHTIEN", 0)),
                        _fmt_money(session.get("TIENDICHVU", 0)),
                        session.get("MAHOADON", "-"),
                        session.get("TRANGTHAI", ""),
                    ]
                    for col, value in enumerate(values):
                        history_table.setItem(row, col, _table_item(value))
                history_table.resizeColumnsToContents()

            _update_playtime_stats(_playtime_active_sessions, _playtime_history_sessions)
            _update_playtime_detail(_selected_playtime_session())
            empty_label = window.findChild(QtWidgets.QLabel, "labelPlaytimeEmpty")
            if empty_label:
                empty_label.setVisible(len(_playtime_active_sessions) == 0 and len(_playtime_history_sessions) == 0)

            combo_session = window.findChild(QtWidgets.QComboBox, "comboOrderSession")
            if combo_session:
                current = combo_session.currentData()
                combo_session.blockSignals(True)
                combo_session.clear()
                combo_session.addItem("Chon phien dang choi", None)
                for session in _playtime_active_sessions:
                    if not session.get("SOCKET_ONLINE"):
                        continue
                    combo_session.addItem(
                        f"{session.get('MAPHIEN', '')} - {session.get('TENMAY', '')} - {session.get('TENKHACHHANG', '')}",
                        session.get('MAPHIEN'),
                    )
                if current is not None:
                    for i in range(combo_session.count()):
                        if str(combo_session.itemData(i)) == str(current):
                            combo_session.setCurrentIndex(i)
                            break
                combo_session.blockSignals(False)

        def _load_playtime_combos():
            customer_combo = window.findChild(QtWidgets.QComboBox, "comboPlaytimeCustomer")
            machine_combo = window.findChild(QtWidgets.QComboBox, "comboPlaytimeMachine")
            if customer_combo:
                current = customer_combo.currentData()
                customer_combo.blockSignals(True)
                customer_combo.clear()
                customer_combo.addItem("Chon khach hang", None)
                try:
                    from server.app.repositories.customer_repository import CustomerRepository
                    for customer in CustomerRepository().get_all():
                        if str(customer.get("TRANGTHAI", "")).upper() in {"KHOA", "LOCKED"}:
                            continue
                        customer_combo.addItem(
                            f"{customer.get('MAKHACHHANG')} - {customer.get('HOTEN') or customer.get('TENKHACHHANG')} - {_fmt_money(customer.get('SODU', 0))}",
                            customer.get("MAKHACHHANG"),
                        )
                except Exception as e:
                    print(f"[ERROR] Load playtime customers: {e}")
                if current is not None:
                    for i in range(customer_combo.count()):
                        if str(customer_combo.itemData(i)) == str(current):
                            customer_combo.setCurrentIndex(i)
                            break
                customer_combo.blockSignals(False)
            if machine_combo:
                current = machine_combo.currentData()
                machine_combo.blockSignals(True)
                machine_combo.clear()
                machine_combo.addItem("Chon may trong", None)
                try:
                    from server.app.repositories.computer_repository import ComputerRepository
                    for machine in ComputerRepository().get_available():
                        machine_combo.addItem(
                            f"{machine.get('TENMAY')} - {machine.get('LOAIMAY')}",
                            machine.get("MAMAY"),
                        )
                except Exception as e:
                    print(f"[ERROR] Load playtime machines: {e}")
                if current is not None:
                    for i in range(machine_combo.count()):
                        if str(machine_combo.itemData(i)) == str(current):
                            machine_combo.setCurrentIndex(i)
                            break
                machine_combo.blockSignals(False)

        def _start_playtime_session():
            customer_combo = window.findChild(QtWidgets.QComboBox, "comboPlaytimeCustomer")
            machine_combo = window.findChild(QtWidgets.QComboBox, "comboPlaytimeMachine")
            customer_id = customer_combo.currentData() if customer_combo else None
            machine_id = machine_combo.currentData() if machine_combo else None
            if not customer_id or not machine_id:
                QtWidgets.QMessageBox.warning(window, "Chua chon", "Vui long chon khach hang va may trong.")
                return
            from server.app.services.session_service import SessionService
            result = SessionService().start_session(int(machine_id), int(customer_id), socket_server=socket_server)
            if result.get("status") != "success":
                QtWidgets.QMessageBox.warning(window, "Loi", result.get("message", "Khong bat dau duoc phien."))
                return
            load_active_sessions_to_table()
            _load_playtime_combos()
            load_workstations_to_table()
            load_customers_to_table()

        def _notify_client_session_closed(session, reason):
            if not socket_server or not session:
                return
            computer_name = str(session.get("TENMAY") or "").strip()
            if not computer_name:
                return
            try:
                socket_server.force_logout(computer_name, reason)
            except Exception as exc:
                print(f"[PLAYTIME] Cannot notify client session closed: {exc}")

        def _end_selected_playtime_session():
            session = _selected_playtime_session()
            if not session:
                QtWidgets.QMessageBox.warning(window, "Chua chon", "Vui long chon phien dang choi.")
                return
            reply = QtWidgets.QMessageBox.question(
                window,
                "Ket thuc phien",
                f"Ket thuc phien #{session.get('MAPHIEN')} tren {session.get('TENMAY')}?",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
            )
            if reply != QtWidgets.QMessageBox.StandardButton.Yes:
                return
            from server.app.services.session_service import SessionService
            result = SessionService().end_session(int(session.get("MAPHIEN")))
            if result.get("status") != "success":
                QtWidgets.QMessageBox.warning(window, "Loi", result.get("message", "Khong ket thuc duoc phien."))
                return
            _notify_client_session_closed(session, "Phien choi da ket thuc tu server")
            load_active_sessions_to_table()
            _load_playtime_combos()
            load_workstations_to_table()
            load_customers_to_table()

        def _cancel_selected_stale_session():
            session = _selected_playtime_session()
            if not session:
                QtWidgets.QMessageBox.warning(window, "Chua chon", "Vui long chon phien treo/dang choi.")
                return
            reply = QtWidgets.QMessageBox.question(
                window,
                "Huy phien treo",
                f"Huy phien #{session.get('MAPHIEN')} tren {session.get('TENMAY')}? Thao tac nay khong tinh them tien.",
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
            )
            if reply != QtWidgets.QMessageBox.StandardButton.Yes:
                return
            from server.app.services.session_service import SessionService
            result = SessionService().cancel_session(int(session.get("MAPHIEN")), "Huy phien treo tu man Quan ly phien choi")
            if result.get("status") != "success":
                QtWidgets.QMessageBox.warning(window, "Loi", result.get("message", "Khong huy duoc phien."))
                return
            _notify_client_session_closed(session, "Phien treo da duoc huy tu server")
            load_active_sessions_to_table()
            _load_playtime_combos()
            load_workstations_to_table()
            load_customers_to_table()

        def _configure_playtime_management_ui():
            action_layout = window.findChild(QtWidgets.QHBoxLayout, "actionLayout")
            if action_layout and not window.findChild(QtWidgets.QPushButton, "btnCancelStaleSession"):
                btn_cancel_stale = QtWidgets.QPushButton("Huy phien treo")
                btn_cancel_stale.setObjectName("btnCancelStaleSession")
                btn_cancel_stale.setProperty("class", "secondaryButton")
                action_layout.addWidget(btn_cancel_stale)
            for table_name in ["tableActiveSessions", "tableSessionHistory"]:
                table = window.findChild(QtWidgets.QTableWidget, table_name)
                if table:
                    table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
                    table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
                    table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
            active_table = window.findChild(QtWidgets.QTableWidget, "tableActiveSessions")
            if active_table:
                try:
                    active_table.itemSelectionChanged.disconnect()
                except Exception:
                    pass
                active_table.itemSelectionChanged.connect(lambda: _update_playtime_detail(_selected_playtime_session()))
            for name in ["lineEditPlaytimeSearch", "comboPlaytimeStatus"]:
                widget = window.findChild((QtWidgets.QLineEdit if name.startswith("lineEdit") else QtWidgets.QComboBox), name)
                if widget:
                    signal = widget.textChanged if isinstance(widget, QtWidgets.QLineEdit) else widget.currentIndexChanged
                    try:
                        signal.disconnect()
                    except Exception:
                        pass
                    signal.connect(lambda *_: load_active_sessions_to_table())
            buttons = {
                "btnRefreshPlaytime": lambda: (load_active_sessions_to_table(), _load_playtime_combos()),
                "btnStartSession": _load_playtime_combos,
                "btnSaveStartSession": _start_playtime_session,
                "btnEndSession": _end_selected_playtime_session,
                "btnCancelStaleSession": _cancel_selected_stale_session,
            }
            for name, handler in buttons.items():
                btn = window.findChild(QtWidgets.QPushButton, name)
                if btn:
                    _safe_connect(btn, handler)
            _load_playtime_combos()

        def refresh_realtime_tables():
            load_active_sessions_to_table()
            load_services_to_table()
            load_service_orders_to_table()
            load_system_logs_to_table()
            _set_today_revenue_labels()

        def _qdate_widget_to_date(widget, fallback):
            try:
                qdate = widget.date()
                return datetime(qdate.year(), qdate.month(), qdate.day())
            except Exception:
                return fallback

        def _date_input_to_date(qdate_widget_name, line_edit_name, fallback):
            widget = window.findChild(QtWidgets.QDateEdit, qdate_widget_name)
            if widget:
                return _qdate_widget_to_date(widget, fallback)
            line_edit = window.findChild(QtWidgets.QLineEdit, line_edit_name)
            text = line_edit.text().strip() if line_edit else ""
            for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
                try:
                    return datetime.strptime(text, fmt)
                except (TypeError, ValueError):
                    continue
            return fallback

        class _ReportChartWidget(QtWidgets.QWidget):
            def __init__(self, mode="bar", unit="", color="#0066CC", parent=None):
                super().__init__(parent)
                self.mode = mode
                self.unit = unit
                self.color = QColor(color)
                self.data = []
                self.setMinimumHeight(96)

            def set_data(self, data, unit=None):
                self.data = [(str(label), float(value or 0)) for label, value in (data or [])]
                if unit is not None:
                    self.unit = unit
                self.update()

            def _short_value(self, value):
                if self.unit == "VND":
                    if value >= 1000000:
                        return f"{value / 1000000:.1f}tr"
                    if value >= 1000:
                        return f"{value / 1000:.0f}k"
                    return f"{value:.0f}"
                if self.unit == "gio":
                    return f"{value:.1f}h"
                return f"{value:.0f}"

            def paintEvent(self, event):
                painter = QPainter(self)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                rect = self.rect().adjusted(8, 6, -8, -8)
                painter.fillRect(rect, QBrush(QColor("#FFFFFF")))

                values = [v for _, v in self.data if v > 0]
                if not values:
                    painter.setPen(QColor("#64748B"))
                    painter.drawText(rect, QtCore.Qt.AlignmentFlag.AlignCenter, "Chưa có dữ liệu biểu đồ")
                    painter.end()
                    return

                if self.mode == "hbar":
                    self._paint_hbar(painter, rect)
                else:
                    self._paint_vertical(painter, rect)
                painter.end()

            def _paint_vertical(self, painter, rect):
                data = self.data[-14:] if len(self.data) > 14 else self.data
                max_value = max([v for _, v in data] or [1])
                left, right, top, bottom = 44, 12, 14, 24
                chart = rect.adjusted(left, top, -right, -bottom)
                painter.setPen(QPen(QColor("#D8E2EF"), 1))
                painter.drawLine(chart.left(), chart.bottom(), chart.right(), chart.bottom())
                painter.drawLine(chart.left(), chart.top(), chart.left(), chart.bottom())

                n = max(1, len(data))
                slot = chart.width() / n
                bar_w = max(8, min(30, slot * 0.55))
                points = []

                for idx, (label, value) in enumerate(data):
                    x = chart.left() + slot * idx + slot / 2
                    height = 0 if max_value <= 0 else (value / max_value) * chart.height()
                    y = chart.bottom() - height
                    if self.mode == "line":
                        points.append((x, y, label, value))
                    else:
                        bar_rect = QtCore.QRectF(x - bar_w / 2, y, bar_w, max(2, height))
                        painter.setPen(QtCore.Qt.PenStyle.NoPen)
                        painter.setBrush(QBrush(self.color))
                        painter.drawRoundedRect(bar_rect, 3, 3)
                        painter.setPen(QColor("#003B73"))
                        painter.drawText(QtCore.QRectF(x - 35, y - 16, 70, 14), QtCore.Qt.AlignmentFlag.AlignCenter, self._short_value(value))
                    painter.setPen(QColor("#64748B"))
                    painter.drawText(QtCore.QRectF(x - slot / 2, chart.bottom() + 4, slot, 18), QtCore.Qt.AlignmentFlag.AlignCenter, label)

                if self.mode == "line" and points:
                    painter.setPen(QPen(self.color, 2))
                    for idx in range(1, len(points)):
                        painter.drawLine(QtCore.QPointF(points[idx - 1][0], points[idx - 1][1]), QtCore.QPointF(points[idx][0], points[idx][1]))
                    painter.setBrush(QBrush(QColor("#FFFFFF")))
                    for x, y, _label, value in points:
                        painter.setPen(QPen(self.color, 2))
                        painter.drawEllipse(QtCore.QPointF(x, y), 4, 4)
                        painter.setPen(QColor("#003B73"))
                        painter.drawText(QtCore.QRectF(x - 35, y - 18, 70, 14), QtCore.Qt.AlignmentFlag.AlignCenter, self._short_value(value))

                painter.setPen(QColor("#64748B"))
                painter.drawText(QtCore.QRectF(rect.left(), chart.top() - 4, left - 6, 16), QtCore.Qt.AlignmentFlag.AlignRight, self._short_value(max_value))
                painter.drawText(QtCore.QRectF(rect.left(), chart.bottom() - 10, left - 6, 16), QtCore.Qt.AlignmentFlag.AlignRight, "0")

            def _paint_hbar(self, painter, rect):
                data = sorted(self.data, key=lambda item: item[1], reverse=True)[:5]
                max_value = max([v for _, v in data] or [1])
                left, right, top, bottom = 112, 48, 8, 8
                chart = rect.adjusted(left, top, -right, -bottom)
                row_h = max(18, chart.height() / max(1, len(data)))
                for idx, (label, value) in enumerate(data):
                    y = chart.top() + idx * row_h + row_h * 0.2
                    h = max(8, row_h * 0.46)
                    width = 0 if max_value <= 0 else (value / max_value) * chart.width()
                    painter.setPen(QColor("#475569"))
                    label_rect = QtCore.QRectF(rect.left(), y - 3, left - 8, h + 8)
                    painter.drawText(label_rect, QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter, label[:22])
                    painter.setPen(QtCore.Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(self.color))
                    painter.drawRoundedRect(QtCore.QRectF(chart.left(), y, max(2, width), h), 3, 3)
                    painter.setPen(QColor("#003B73"))
                    painter.drawText(QtCore.QRectF(chart.left() + width + 6, y - 2, right + 40, h + 4), QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter, self._short_value(value))

        _report_charts = {}
        _current_report = {
            "title": "Báo cáo thống kê",
            "report_type": "",
            "from_date": "",
            "to_date": "",
            "headers": [],
            "rows": [],
            "generated_at": "",
        }

        def _ensure_report_chart(frame_name, label_name, mode, unit, color):
            if frame_name in _report_charts:
                return _report_charts[frame_name]
            frame = window.findChild(QtWidgets.QFrame, frame_name)
            if not frame:
                return None
            old_label = frame.findChild(QtWidgets.QLabel, label_name)
            if old_label:
                old_label.hide()
            layout = frame.layout()
            if not layout:
                layout = QtWidgets.QVBoxLayout(frame)
                layout.setContentsMargins(10, 8, 10, 8)
            chart = _ReportChartWidget(mode=mode, unit=unit, color=color, parent=frame)
            chart.setObjectName(f"{frame_name}Canvas")
            layout.addWidget(chart, 1)
            _report_charts[frame_name] = chart
            return chart

        def _report_date_bounds():
            now = datetime.now()
            frm = _date_input_to_date(
                "dateEditReportFrom",
                "lineEditDateFrom",
                now.replace(day=1, hour=0, minute=0, second=0, microsecond=0),
            )
            to = _date_input_to_date("dateEditReportTo", "lineEditDateTo", now).replace(
                hour=23, minute=59, second=59, microsecond=0
            )
            return frm, to

        def _date_label(value):
            parsed = _parse_session_datetime(value)
            return parsed.strftime("%d/%m") if parsed else "-"

        def _duration_minutes_for_chart(session):
            start = _parse_session_datetime(session.get("THOIGIANBATDAU"))
            end = _parse_session_datetime(session.get("THOIGIANKETTHUC"))
            active = str(session.get("TRANGTHAI") or "") == "ĐANG CHƠI"
            if active and start:
                return max(0, int((datetime.now() - start).total_seconds() // 60))
            if start and end and end > start:
                return int((end - start).total_seconds() // 60)
            return int(session.get("TONGTHOIGIANPHUT") or session.get("THOIGIANPHUT") or 0)

        def _fill_date_buckets(frm, to):
            buckets = {}
            cursor = frm.replace(hour=0, minute=0, second=0, microsecond=0)
            limit = min(45, max(1, (to.date() - frm.date()).days + 1))
            for _ in range(limit):
                buckets[cursor.date()] = 0.0
                cursor += timedelta(days=1)
            return buckets

        def _refresh_report_charts():
            frm, to = _report_date_bounds()
            start_text = frm.strftime("%Y-%m-%d %H:%M:%S")
            end_text = to.strftime("%Y-%m-%d %H:%M:%S")

            revenue_data = []
            usage_data = []
            service_data = []
            peak_data = []

            try:
                from server.app.repositories.invoice_repository import InvoiceRepository
                buckets = _fill_date_buckets(frm, to)
                for inv in InvoiceRepository().get_revenue_invoices_by_date_range(start_text, end_text):
                    dt = _parse_session_datetime(inv.get("NGAYLAP"))
                    if dt:
                        buckets.setdefault(dt.date(), 0.0)
                        buckets[dt.date()] += float(inv.get("TONGTHANHTOAN") or 0)
                revenue_data = [(day.strftime("%d/%m"), value) for day, value in sorted(buckets.items())]
            except Exception as exc:
                print(f"[REPORT] Cannot build revenue chart: {exc}")

            try:
                from server.app.repositories.session_repository import SessionRepository
                session_repo = SessionRepository()
                sessions = session_repo.get_by_date_range(start_text, end_text)
                if frm.date() <= datetime.now().date() <= to.date():
                    sessions = sessions + session_repo.get_active_sessions()
                buckets = _fill_date_buckets(frm, to)
                seen = set()
                for session in sessions:
                    sid = session.get("MAPHIEN")
                    if sid in seen:
                        continue
                    seen.add(sid)
                    start = _parse_session_datetime(session.get("THOIGIANBATDAU"))
                    if start:
                        buckets.setdefault(start.date(), 0.0)
                        buckets[start.date()] += _duration_minutes_for_chart(session) / 60
                usage_data = [(day.strftime("%d/%m"), value) for day, value in sorted(buckets.items())]
            except Exception as exc:
                print(f"[REPORT] Cannot build usage chart: {exc}")

            try:
                from server.app.repositories.service_repository import ServiceOrderRepository
                order_repo = ServiceOrderRepository()
                totals = {}
                for order in order_repo.get_by_date_range(start_text, end_text):
                    status = str(order.get("TRANGTHAI") or "").upper()
                    if "HỦY" in status or "HUY" in status:
                        continue
                    for detail in order_repo.get_details(order.get("MADONDICHVU")):
                        name = detail.get("TENDICHVU") or f"DV {detail.get('MADICHVU', '')}"
                        totals[name] = totals.get(name, 0.0) + float(detail.get("SOLUONG") or 0)
                service_data = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:5]
            except Exception as exc:
                print(f"[REPORT] Cannot build service chart: {exc}")

            try:
                from server.app.repositories.session_repository import SessionRepository
                buckets = {hour: 0.0 for hour in range(24)}
                for session in SessionRepository().get_by_date_range(start_text, end_text):
                    start = _parse_session_datetime(session.get("THOIGIANBATDAU"))
                    if start:
                        buckets[start.hour] += 1
                peak_data = [(f"{hour:02d}h", buckets[hour]) for hour in range(24) if buckets[hour] > 0]
            except Exception as exc:
                print(f"[REPORT] Cannot build peak-hour chart: {exc}")

            chart_specs = [
                ("chartRevenue", "labelChartRevenue", "bar", "VND", "#0066CC", revenue_data),
                ("chartUsageTime", "labelChartUsageTime", "line", "gio", "#16A34A", usage_data),
                ("chartTopServices", "labelChartTopServices", "hbar", "lan", "#B45309", service_data),
                ("chartPeakHours", "labelChartPeakHours", "bar", "luot", "#7C3AED", peak_data),
            ]
            for frame_name, label_name, mode, unit, color, data in chart_specs:
                chart = _ensure_report_chart(frame_name, label_name, mode, unit, color)
                if chart:
                    chart.set_data(data, unit)

        def _refresh_report_summary():
            now = datetime.now()
            today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            today_end = now.replace(hour=23, minute=59, second=59, microsecond=0)

            daily_revenue = 0.0
            monthly_revenue = 0.0
            machine_minutes = 0
            customer_ids = set()
            top_service = "-"

            try:
                from server.app.repositories.invoice_repository import InvoiceRepository
                invoice_repo = InvoiceRepository()
                daily = invoice_repo.get_revenue_by_date(today_start.strftime("%Y-%m-%d"))
                monthly = invoice_repo.get_revenue_by_date_range(
                    month_start.strftime("%Y-%m-%d %H:%M:%S"),
                    today_end.strftime("%Y-%m-%d %H:%M:%S"),
                )
                daily_revenue = float(daily.get("TONGDOANHTHU") or 0)
                monthly_revenue = float(monthly.get("TONGDOANHTHU") or 0)
            except Exception as exc:
                print(f"[REPORT] Cannot load revenue summary: {exc}")

            try:
                from server.app.repositories.session_repository import SessionRepository
                session_repo = SessionRepository()
                sessions = session_repo.get_by_date_range(
                    today_start.strftime("%Y-%m-%d %H:%M:%S"),
                    today_end.strftime("%Y-%m-%d %H:%M:%S"),
                )
                active = session_repo.get_active_sessions()
                by_id = {}
                for session in sessions + active:
                    sid = session.get("MAPHIEN")
                    if sid is not None:
                        by_id[sid] = session
                for session in by_id.values():
                    active_row = str(session.get("TRANGTHAI") or "") == "ĐANG CHƠI"
                    machine_minutes += _session_minutes_today(session, active=active_row)
                    makh = session.get("MAKHACHHANG")
                    if makh:
                        customer_ids.add(makh)
            except Exception as exc:
                print(f"[REPORT] Cannot load session summary: {exc}")

            try:
                from server.app.services.statistics_service import StatisticsService
                result = StatisticsService().get_service_stats()
                payload = result.get("data", {}) if result.get("status") == "success" else {}
                services = payload.get("services", [])
                if services:
                    first = services[0]
                    qty = first.get("total_orders", 0)
                    top_service = f"{first.get('service_name') or '-'} ({qty})"
            except Exception as exc:
                print(f"[REPORT] Cannot load top service: {exc}")

            labels = {
                "valueDailyRevenue": _fmt_money(daily_revenue) + " VNĐ",
                "valueMonthlyRevenue": _fmt_money(monthly_revenue) + " VNĐ",
                "valueMachineHours": f"{machine_minutes / 60:.1f} giờ",
                "valueCustomerUse": str(len(customer_ids)),
                "valueTopService": top_service,
                "valueRevenueToday": _fmt_money(daily_revenue) + " VNĐ",
                "dashValueRevenueToday": _dashboard_money(daily_revenue),
            }
            for name, value in labels.items():
                label = window.findChild(QtWidgets.QLabel, name)
                if label:
                    label.setText(str(value))
            _refresh_report_charts()

        def _set_report_table(rows, headers=None):
            table = window.findChild(QtWidgets.QTableWidget, "tableReports")
            if not table:
                return
            rows = rows or []
            if headers is None:
                headers = list(rows[0].keys()) if rows and isinstance(rows[0], dict) else []
            if headers:
                table.setColumnCount(len(headers))
                table.setHorizontalHeaderLabels(headers)
            table.setRowCount(len(rows))
            for row_index, row in enumerate(rows):
                for col, key in enumerate(headers):
                    table.setItem(row_index, col, _table_item(row.get(key, "") if isinstance(row, dict) else ""))
            table.resizeColumnsToContents()

        def _report_cell_value(row, key):
            if isinstance(row, dict):
                return "" if row.get(key, "") is None else str(row.get(key, ""))
            return ""

        def _report_to_html(report):
            import html as html_lib

            headers = report.get("headers") or []
            rows = report.get("rows") or []
            meta_rows = [
                ("Loại báo cáo", report.get("report_type") or "-"),
                ("Từ ngày", report.get("from_date") or "-"),
                ("Đến ngày", report.get("to_date") or "-"),
                ("Thời gian xuất", report.get("generated_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            ]
            meta_html = "".join(
                f"<tr><th>{html_lib.escape(label)}</th><td>{html_lib.escape(str(value))}</td></tr>"
                for label, value in meta_rows
            )
            head_html = "".join(f"<th>{html_lib.escape(str(h))}</th>" for h in headers)
            body_html = ""
            for row in rows:
                body_html += "<tr>" + "".join(
                    f"<td>{html_lib.escape(_report_cell_value(row, h))}</td>"
                    for h in headers
                ) + "</tr>"
            if not rows:
                body_html = f"<tr><td colspan=\"{max(1, len(headers))}\">Không có dữ liệu</td></tr>"

            return f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body {{ font-family: Arial, sans-serif; color: #0f172a; }}
    h1 {{ font-size: 20px; margin: 0 0 12px; }}
    table {{ border-collapse: collapse; width: 100%; margin-top: 12px; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 6px 8px; font-size: 12px; }}
    th {{ background: #dbeafe; font-weight: 700; }}
    .meta th {{ width: 150px; text-align: left; background: #eff6ff; }}
  </style>
</head>
<body>
  <h1>{html_lib.escape(report.get("title") or "Báo cáo thống kê")}</h1>
  <table class="meta">{meta_html}</table>
  <table>
    <thead><tr>{head_html}</tr></thead>
    <tbody>{body_html}</tbody>
  </table>
</body>
</html>"""

        def _write_report_csv(path, report):
            import csv

            headers = report.get("headers") or []
            rows = report.get("rows") or []
            with open(path, "w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow([report.get("title") or "Báo cáo thống kê"])
                writer.writerow(["Loại báo cáo", report.get("report_type") or ""])
                writer.writerow(["Từ ngày", report.get("from_date") or ""])
                writer.writerow(["Đến ngày", report.get("to_date") or ""])
                writer.writerow(["Thời gian xuất", report.get("generated_at") or ""])
                writer.writerow([])
                writer.writerow(headers)
                for row in rows:
                    writer.writerow([_report_cell_value(row, h) for h in headers])

        def _write_report_excel(path, report):
            # Excel opens HTML tables saved as .xls without extra dependencies.
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(_report_to_html(report))

        def _ensure_current_report():
            if not _current_report.get("headers"):
                _view_report()
            return bool(_current_report.get("headers"))

        def _export_report_excel():
            if not _ensure_current_report():
                QtWidgets.QMessageBox.warning(window, "Xuất Excel", "Chưa có dữ liệu báo cáo để xuất.")
                return
            default_name = f"bao_cao_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xls"
            path, selected_filter = QtWidgets.QFileDialog.getSaveFileName(
                window,
                "Lưu báo cáo",
                str(Path.home() / "Desktop" / default_name),
                "Excel (*.xls);;CSV (*.csv)",
            )
            if not path:
                return
            try:
                if "CSV" in selected_filter or path.lower().endswith(".csv"):
                    if not path.lower().endswith(".csv"):
                        path += ".csv"
                    _write_report_csv(path, _current_report)
                else:
                    if not path.lower().endswith(".xls"):
                        path += ".xls"
                    _write_report_excel(path, _current_report)
                QtWidgets.QMessageBox.information(window, "Xuất Excel", f"Đã xuất báo cáo:\n{path}")
            except Exception as exc:
                QtWidgets.QMessageBox.warning(window, "Lỗi xuất Excel", str(exc))

        def _print_report():
            if not _ensure_current_report():
                QtWidgets.QMessageBox.warning(window, "In báo cáo", "Chưa có dữ liệu báo cáo để in.")
                return
            try:
                from PyQt6.QtGui import QTextDocument
                from PyQt6.QtPrintSupport import QPrinter, QPrintDialog

                printer = QPrinter(QPrinter.PrinterMode.HighResolution)
                dialog = QPrintDialog(printer, window)
                if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
                    return
                document = QTextDocument()
                document.setHtml(_report_to_html(_current_report))
                print_method = getattr(document, "print", None) or getattr(document, "print_", None)
                print_method(printer)
            except Exception as exc:
                QtWidgets.QMessageBox.warning(window, "Lỗi in báo cáo", str(exc))

        def _view_report():
            nonlocal _current_report
            combo = window.findChild(QtWidgets.QComboBox, "comboReportType")
            now = datetime.now()
            frm = _date_input_to_date(
                "dateEditReportFrom",
                "lineEditDateFrom",
                now.replace(day=1, hour=0, minute=0, second=0, microsecond=0),
            )
            to = _date_input_to_date("dateEditReportTo", "lineEditDateTo", now).replace(
                hour=23, minute=59, second=59, microsecond=0
            )
            report_type = combo.currentText().lower() if combo else "doanh thu"

            rows = []
            headers = []
            try:
                if "doanh" in report_type:
                    from server.app.repositories.invoice_repository import InvoiceRepository
                    invoices = InvoiceRepository().get_revenue_invoices_by_date_range(
                        frm.strftime("%Y-%m-%d %H:%M:%S"),
                        to.strftime("%Y-%m-%d %H:%M:%S"),
                    )
                    headers = ["Ngày", "Mã HĐ", "Khách hàng", "Loại", "Thanh toán", "Tổng tiền"]
                    rows = [{
                        "Ngày": _fmt_datetime(inv.get("NGAYLAP")),
                        "Mã HĐ": inv.get("MAHOADON", ""),
                        "Khách hàng": inv.get("TENKHACHHANG", ""),
                        "Loại": inv.get("LOAIHOADON", ""),
                        "Thanh toán": inv.get("PHUONGTHUCTHANHTOAN", ""),
                        "Tổng tiền": _fmt_money(inv.get("TONGTHANHTOAN", 0)),
                    } for inv in invoices]
                elif "thời gian" in report_type or "sử dụng máy" in report_type:
                    from server.app.repositories.session_repository import SessionRepository
                    sessions = SessionRepository().get_by_date_range(
                        frm.strftime("%Y-%m-%d %H:%M:%S"),
                        to.strftime("%Y-%m-%d %H:%M:%S"),
                    )
                    headers = ["Mã phiên", "Máy", "Khách hàng", "Bắt đầu", "Kết thúc", "Phút", "Tiền"]
                    rows = [{
                        "Mã phiên": s.get("MAPHIEN", ""),
                        "Máy": s.get("TENMAY", ""),
                        "Khách hàng": s.get("TENKHACHHANG", ""),
                        "Bắt đầu": _fmt_datetime(s.get("THOIGIANBATDAU")),
                        "Kết thúc": _fmt_datetime(s.get("THOIGIANKETTHUC")),
                        "Phút": s.get("TONGTHOIGIANPHUT", 0),
                        "Tiền": _fmt_money(s.get("THANHTIEN", 0)),
                    } for s in sessions]
                elif "dịch" in report_type:
                    from server.app.services.statistics_service import StatisticsService
                    result = StatisticsService().get_service_stats()
                    services = (result.get("data") or {}).get("services", []) if result.get("status") == "success" else []
                    headers = ["Dịch vụ", "Loại", "Số lượng", "Doanh thu", "Tồn"]
                    rows = [{
                        "Dịch vụ": s.get("service_name", ""),
                        "Loại": s.get("service_type", ""),
                        "Số lượng": s.get("total_orders", 0),
                        "Doanh thu": _fmt_money(s.get("total_revenue", 0)),
                        "Tồn": s.get("stock", 0),
                    } for s in services]
                else:
                    from server.app.repositories.session_repository import SessionRepository
                    sessions = SessionRepository().get_by_date_range(
                        frm.strftime("%Y-%m-%d %H:%M:%S"),
                        to.strftime("%Y-%m-%d %H:%M:%S"),
                    )
                    customer_ids = {s.get("MAKHACHHANG") for s in sessions if s.get("MAKHACHHANG")}
                    headers = ["Chỉ số", "Giá trị"]
                    rows = [
                        {"Chỉ số": "Số phiên", "Giá trị": len(sessions)},
                        {"Chỉ số": "Số khách sử dụng", "Giá trị": len(customer_ids)},
                        {"Chỉ số": "Tổng giờ", "Giá trị": f"{sum(int(s.get('TONGTHOIGIANPHUT') or 0) for s in sessions) / 60:.1f}"},
                    ]
            except Exception as exc:
                print(f"[REPORT] Cannot build report: {exc}")
                rows = [{"Lỗi": str(exc)}]
                headers = ["Lỗi"]

            _set_report_table(rows, headers)
            _current_report = {
                "title": "Báo cáo thống kê",
                "report_type": combo.currentText() if combo else "Doanh thu",
                "from_date": frm.strftime("%Y-%m-%d"),
                "to_date": to.strftime("%Y-%m-%d"),
                "headers": list(headers or []),
                "rows": list(rows or []),
                "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            _refresh_report_summary()

        def _configure_report_management_ui():
            from_edit = window.findChild(QtWidgets.QDateEdit, "dateEditReportFrom")
            to_edit = window.findChild(QtWidgets.QDateEdit, "dateEditReportTo")
            if from_edit and to_edit:
                today = QtCore.QDate.currentDate()
                from_edit.setDate(QtCore.QDate(today.year(), today.month(), 1))
                to_edit.setDate(today)
            line_from = window.findChild(QtWidgets.QLineEdit, "lineEditDateFrom")
            line_to = window.findChild(QtWidgets.QLineEdit, "lineEditDateTo")
            if line_from and not line_from.text().strip():
                line_from.setText(datetime.now().replace(day=1).strftime("%Y-%m-%d"))
            if line_to and not line_to.text().strip():
                line_to.setText(datetime.now().strftime("%Y-%m-%d"))
            btn_view = window.findChild(QtWidgets.QPushButton, "btnViewReport")
            if btn_view:
                _safe_connect(btn_view, _view_report)
            btn_refresh_report = window.findChild(QtWidgets.QPushButton, "btnRefreshReport")
            if btn_refresh_report:
                _safe_connect(btn_refresh_report, _view_report)
            btn_export_excel = window.findChild(QtWidgets.QPushButton, "btnExportExcel")
            if btn_export_excel:
                _safe_connect(btn_export_excel, _export_report_excel)
            btn_print_report = window.findChild(QtWidgets.QPushButton, "btnPrintReport")
            if btn_print_report:
                _safe_connect(btn_print_report, _print_report)
            _refresh_report_summary()

        _configure_playtime_management_ui()
        configure_service_management_ui()
        _configure_system_log_ui()
        _configure_report_management_ui()

        service_orders_table = window.findChild(QtWidgets.QTableWidget, "tableServiceOrders")
        if service_orders_table:
            try:
                service_orders_table.itemSelectionChanged.connect(lambda: load_service_order_details())
            except Exception:
                pass

        service_table = window.findChild(QtWidgets.QTableWidget, "tableServices")
        if service_table:
            try:
                service_table.itemSelectionChanged.connect(lambda: _fill_service_form(_selected_service_from_table() or {}))
            except Exception:
                pass

        service_search = window.findChild(QtWidgets.QLineEdit, "lineEditServiceSearch")
        if service_search:
            service_search.textChanged.connect(lambda: load_services_to_table())

        service_type_filter = window.findChild(QtWidgets.QComboBox, "comboServiceType")
        if service_type_filter:
            service_type_filter.currentIndexChanged.connect(lambda: load_services_to_table())

        order_status_filter = window.findChild(QtWidgets.QComboBox, "comboServiceOrderStatusFilter")
        if order_status_filter:
            order_status_filter.currentIndexChanged.connect(lambda: load_service_orders_to_table())

        service_combo = window.findChild(QtWidgets.QComboBox, "comboOrderService")
        if service_combo:
            service_combo.currentIndexChanged.connect(lambda: _update_quick_order_amounts())

        quantity_input = window.findChild(QtWidgets.QLineEdit, "lineEditOrderQuantity")
        if quantity_input:
            quantity_input.textChanged.connect(lambda: _update_quick_order_amounts())

        btn_refresh_service = window.findChild(QtWidgets.QPushButton, "btnRefreshService")
        if btn_refresh_service:
            _safe_connect(btn_refresh_service, refresh_realtime_tables)

        btn_add_service = window.findChild(QtWidgets.QPushButton, "btnAddService")
        if btn_add_service:
            _safe_connect(btn_add_service, _new_service_from_panel)

        btn_save_service = window.findChild(QtWidgets.QPushButton, "btnSaveService")
        if btn_save_service:
            _safe_connect(btn_save_service, _save_service_from_panel)

        btn_edit_service = window.findChild(QtWidgets.QPushButton, "btnEditService")
        if btn_edit_service:
            _safe_connect(btn_edit_service, _edit_selected_service)

        btn_delete_service = window.findChild(QtWidgets.QPushButton, "btnDeleteService")
        if btn_delete_service:
            _safe_connect(btn_delete_service, _delete_selected_service)

        btn_update_stock = window.findChild(QtWidgets.QPushButton, "btnUpdateStock")
        if btn_update_stock:
            _safe_connect(btn_update_stock, _update_selected_stock)

        btn_create_order = window.findChild(QtWidgets.QPushButton, "btnCreateServiceOrder")
        if btn_create_order:
            _safe_connect(btn_create_order, _create_quick_service_order)

        btn_add_to_session = window.findChild(QtWidgets.QPushButton, "btnAddToSession")
        if btn_add_to_session:
            _safe_connect(btn_add_to_session, _create_quick_service_order)

        def _mark_selected_order_delivered():
            order_id = _selected_first_column_int(window.findChild(QtWidgets.QTableWidget, "tableServiceOrders"))
            if not order_id:
                QtWidgets.QMessageBox.warning(window, "Chưa chọn", "Vui lòng chọn đơn dịch vụ.")
                return
            from server.app.services.service_order_service import ServiceOrderService
            result = ServiceOrderService().mark_delivered(order_id)
            if result.get('status') != 'success':
                QtWidgets.QMessageBox.warning(window, "Lỗi", result.get('message', 'Không cập nhật được đơn.'))
            else:
                _set_today_revenue_labels()
            refresh_realtime_tables()

        def _cancel_selected_order():
            order_id = _selected_first_column_int(window.findChild(QtWidgets.QTableWidget, "tableServiceOrders"))
            if not order_id:
                QtWidgets.QMessageBox.warning(window, "Chưa chọn", "Vui lòng chọn đơn dịch vụ.")
                return
            from server.app.services.service_order_service import ServiceOrderService
            result = ServiceOrderService().cancel_order(order_id, "Hủy từ Server UI")
            if result.get('status') != 'success':
                QtWidgets.QMessageBox.warning(window, "Lỗi", result.get('message', 'Không hủy được đơn.'))
            refresh_realtime_tables()

        btn_mark_delivered = window.findChild(QtWidgets.QPushButton, "btnMarkOrderDelivered")
        if btn_mark_delivered:
            _safe_connect(btn_mark_delivered, _mark_selected_order_delivered)
        btn_cancel_order = window.findChild(QtWidgets.QPushButton, "btnCancelServiceOrder")
        if btn_cancel_order:
            _safe_connect(btn_cancel_order, _cancel_selected_order)

        realtime_timer = QtCore.QTimer(window)
        realtime_timer.timeout.connect(refresh_realtime_tables)
        realtime_timer.start(7000)
        QtCore.QTimer.singleShot(1000, refresh_realtime_tables)

        # ==================== PLAYTIME PUSH TO TCP CLIENTS ====================
        def _push_playtime_to_all_clients():
            """Push playtime_update + low_time_warning to all connected TCP clients."""
            if not socket_server:
                return
            try:
                from server.app.services.session_service import SessionService
                result = SessionService().get_all_active_sessions()
                sessions = result.get('data', []) if result.get('status') == 'success' else []
            except Exception:
                return

            # Build a quick map of computer_name -> session info
            session_map = {}
            for sess in sessions:
                tenmay = str(sess.get('TENMAY') or '').strip().upper()
                if tenmay:
                    session_map[tenmay] = sess

            for client in list(getattr(socket_server, 'clients', {}).values()):
                cname = str(getattr(client, 'computer_name', '')).strip().upper()
                if not cname or cname not in session_map:
                    continue
                sess = session_map[cname]
                _makh = sess.get('MAKHACHHANG')

                # Calculate elapsed time in minutes from THOIGIANBATDAU
                try:
                    start_time = _dashboard_parse_datetime(sess.get('THOIGIANBATDAU'))
                    if start_time:
                        elapsed = int((datetime.now() - start_time).total_seconds() / 60)
                    else:
                        elapsed = 0
                except Exception:
                    elapsed = 0

                # Get price from session or default
                price = 0.0
                try:
                    price = float(sess.get('DONGIA') or 0.0)
                except Exception:
                    pass

                # Get current cost based on elapsed time and price per hour
                expected_cost = (elapsed * price / 60)

                # Retrieve already paid cost (accumulated THANHTIEN in the database)
                already_paid = 0.0
                try:
                    already_paid = float(sess.get('THANHTIEN') or 0.0)
                except Exception:
                    pass

                delta_cost = expected_cost - already_paid
                used_cost = already_paid
                sodu = 0.0

                try:
                    from server.app.repositories.customer_repository import CustomerRepository
                    customer_repo = CustomerRepository()
                    cust = customer_repo.get_by_id(_makh) if _makh else None
                    sodu = float(cust.get('SODU', 0.0)) if cust else 0.0

                    charge_now = min(delta_cost, max(sodu, 0.0))
                    if _makh and charge_now > 0:
                        if customer_repo.deduct_balance(_makh, charge_now):
                            sodu = max(0.0, sodu - charge_now)
                            used_cost += charge_now
                            from server.app.repositories.session_repository import SessionRepository
                            SessionRepository().update_running_charge(
                                sess.get('MAPHIEN'),
                                elapsed,
                                used_cost,
                            )
                    customer_repo.close()
                except Exception as exc:
                    print(f"[PLAYTIME] Cannot apply realtime charge: {exc}")

                remaining_balance = max(0.0, sodu)
                remaining = int(remaining_balance / (price / 60)) if price > 0 and remaining_balance > 0 else 0

                try:
                    client.send_message({
                        'type': 'playtime_update',
                        'elapsed_minutes': elapsed,
                        'used_cost': used_cost,
                        'remaining_balance': remaining_balance,
                        'remaining_minutes': remaining,
                    })
                except Exception:
                    pass

                if 0 < remaining <= 15:
                    try:
                        client.send_message({
                            'type': 'low_time_warning',
                            'remaining_minutes': remaining,
                            'remaining_balance': remaining_balance,
                        })
                    except Exception:
                        pass

        playtime_push_timer = QtCore.QTimer(window)
        playtime_push_timer.timeout.connect(_push_playtime_to_all_clients)
        playtime_push_timer.start(30000)  # every 30 seconds
        
        # ==================== SOCKET/UI EVENT HANDLERS ====================
        if controller:
            def refresh_after_client_event(computer_name):
                print(f"[SOCKET] Refresh Quản lý máy: {computer_name}")
                load_workstations_to_table()
                update_chat_list_from_clients()
                refresh_realtime_tables()

            def handle_controller_message(computer_name, data):
                try:
                    msg_type = str(data.get('type', '')).lower()
                    if msg_type in ['client_message', 'request', 'chat', 'send_message', 'support_request', 'support']:
                        add_client_message({
                            'type': msg_type,
                            'machine_id': data.get('machine_id') or data.get('computer_id'),
                            'machine_name': data.get('machine_name') or data.get('computer_name') or computer_name,
                            'message': data.get('message') or data.get('request') or data.get('body') or data.get('content') or '',
                            'timestamp': data.get('timestamp', '')
                        })
                    elif msg_type == 'recharge':
                        try:
                            amount = float(data.get('amount') or 0)
                        except Exception:
                            amount = 0
                        machine_id = data.get('machine_id') or data.get('computer_id')
                        machine_name = data.get('machine_name') or data.get('computer_name') or computer_name
                        session = _find_active_session_for_machine({'id': machine_id, 'name': machine_name})
                        customer_id = data.get('customer_id') or session.get('MAKHACHHANG')
                        cust_name = ""
                        try:
                            from server.app.repositories.customer_repository import CustomerRepository
                            cust_repo = CustomerRepository()
                            cust = cust_repo.get_by_id(customer_id) if customer_id else None
                            if cust:
                                cust_name = cust.get('TENKHACHHANG') or cust.get('HOTEN') or ''
                            cust_repo.close()
                        except Exception as e:
                            print(f"[ERROR] Fetching customer name for recharge: {e}")
                        if not cust_name:
                            cust_name = session.get('TENKHACHHANG') or ''

                        if cust_name:
                            desc = (
                                f"{machine_name}: khách {cust_name} (#{customer_id}) "
                                f"yêu cầu nạp {amount:,.0f} VNĐ."
                            )
                        elif customer_id:
                            desc = (
                                f"{machine_name}: khách hàng #{customer_id} "
                                f"yêu cầu nạp {amount:,.0f} VNĐ."
                            )
                        else:
                            desc = (
                                f"{machine_name}: có yêu cầu nạp {amount:,.0f} VNĐ "
                                "nhưng chưa xác định được tài khoản đang chơi."
                            )

                        # Add a system message in the chat
                        add_chat_message(machine_id, machine_name, 'system', desc, data.get('timestamp'))

                    if msg_type in ['login', 'logout', 'order_service', 'order', 'chat', 'client_message', 'send_message', 'support_request', 'support', 'recharge']:
                        refresh_realtime_tables()
                        load_workstations_to_table()
                except Exception as e:
                    print(f"[ERROR] Handle controller message: {e}")

            controller.client_connected.connect(refresh_after_client_event)
            controller.client_disconnected.connect(refresh_after_client_event)
            controller.message_received.connect(handle_controller_message)
        
        # Timer cập nhật chat list
        chat_timer = QtCore.QTimer(window)
        chat_timer.timeout.connect(update_chat_list_from_clients)
        chat_timer.start(3000)
        update_chat_list_from_clients()
        
        print("   ✅ Server Dashboard is running!")
        
    except Exception as e:
        print(f"   ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    # Cleanup
    def cleanup():
        print("\n🛑 Shutting down...")
        if discovery_server:
            try:
                discovery_server.stop()
            except:
                pass
        if socket_server:
            socket_server.stop()
    
    import signal
    def signal_handler(sig, frame):
        cleanup()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    print("\n" + "=" * 60)
    print("🎮 Server đang chạy. Nhấn Ctrl+C để dừng.")
    print("=" * 60)
    
    window.show()
    exec_app = getattr(app, "exec", None) or app.exec_
    return exec_app()


if __name__ == "__main__":
    sys.exit(run_with_backend())
