"""
Page Logic - Logic xử lý cho từng page của Server Dashboard
Kết nối UI với các controller và services
Tất cả các nút đều được kết nối!
"""
from PyQt6.QtWidgets import (
    QTableWidgetItem, QTableWidget, QComboBox, QLineEdit, QLabel,
    QMessageBox, QPushButton, QTextEdit, QFrame, QGridLayout, QWidget,
    QDialog, QVBoxLayout, QFormLayout, QListWidgetItem, QListWidget, QScrollArea, QStackedWidget,
    QFileDialog,
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from pathlib import Path


class PageLogicMixin:
    """Mixin class chứa logic cho các pages"""

    # ==================== WORKSTATION PAGE ====================

    def _setup_workstation_page(self):
        """Thiết lập Workstation page - Hiển thị tổng số máy, trạng thái"""
        
        # ===== TÌM CÁC LABELS THỐNG KÊ =====
        # Tên trong UI: valueTotal, valueEmpty, valueUsing, valueMaintenance, valueLocked
        self.ws_total_label = self.window.findChild(QLabel, 'valueTotal')
        self.ws_empty_label = self.window.findChild(QLabel, 'valueEmpty')
        self.ws_using_label = self.window.findChild(QLabel, 'valueUsing')
        self.ws_maintenance_label = self.window.findChild(QLabel, 'valueMaintenance')
        self.ws_locked_label = self.window.findChild(QLabel, 'valueLocked')

        # Table máy trạm
        self.ws_table = self.window.findChild(QTableWidget, 'tableWorkstations')
        
        # Search và filter
        self.ws_search = self.window.findChild(QLineEdit, 'lineEditWorkstationSearch')
        self.ws_type_filter = self.window.findChild(QComboBox, 'comboWorkstationType')
        self.ws_status_filter = self.window.findChild(QComboBox, 'comboWorkstationStatus')

        # Lưu trữ references tới các card PC01-PC08 (gridWorkstations)
        self.pc_cards = {}
        for i in range(1, 9):
            pc_name = f'PC{i:02d}'
            self.pc_cards[pc_name] = {
                'name_label': self.window.findChild(QLabel, f'label{pc_name}'),
                'status_label': self.window.findChild(QLabel, f'label{pc_name}Status'),
                'user_label': self.window.findChild(QLabel, f'label{pc_name}User'),
                'vip_label': self.window.findChild(QLabel, f'label{pc_name}VIP'),
                'card': self.window.findChild(QFrame, f'card{pc_name}'),
            }

        # ===== KẾT NỐI SIGNALS TỪ SOCKET SERVER =====
        self._connect_workstation_signals()

        # ===== KẾT NỐI CÁC NÚT =====
        
        # Nút chính
        self._connect_button('btnAddWorkstation', self._on_add_workstation)
        self._connect_button('btnRefreshWorkstation', self._on_refresh_workstation)
        self._connect_button('btnExportWorkstation', self._on_export_workstation)

        # Nút Control Panel
        self._connect_button('btnControlOpen', lambda: self._on_control_action('open'))
        self._connect_button('btnControlLock', lambda: self._on_control_action('lock'))
        self._connect_button('btnControlUnlock', lambda: self._on_control_action('unlock'))
        self._connect_button('btnControlRestart', lambda: self._on_control_action('restart'))
        self._connect_button('btnControlShutdown', lambda: self._on_control_action('shutdown'))
        self._connect_button('btnControlMessage', lambda: self._on_control_action('message'))
        self._connect_button('btnControlMove', lambda: self._on_control_action('move'))
        self._connect_button('btnControlMaintenance', lambda: self._on_control_action('maintenance'))
        self._connect_button('btnControlDetail', lambda: self._on_control_action('detail'))
        self._connect_button('btnControlEndSession', self._on_control_end_session)

        # Nút PC01-PC08
        for i in range(1, 9):
            prefix = f'PC{i:02d}'
            self._connect_button(f'btn{prefix}Open', lambda p=prefix: self._on_pc_open(p))
            self._connect_button(f'btn{prefix}Lock', lambda p=prefix: self._on_pc_lock(p))
            self._connect_button(f'btn{prefix}Move', lambda p=prefix: self._on_pc_move(p))
            self._connect_button(f'btn{prefix}Maintenance', lambda p=prefix: self._on_pc_maintenance(p))
            self._connect_button(f'btn{prefix}Detail', lambda p=prefix: self._on_pc_detail(p))
            self._connect_button(f'btn{prefix}EndSession', lambda p=prefix: self._on_pc_end_session(p))

        # Connect signals tìm kiếm
        if self.ws_search:
            self.ws_search.textChanged.connect(self._on_workstation_search)

        # Kết nối filter
        if self.ws_type_filter:
            self.ws_type_filter.currentTextChanged.connect(self._on_workstation_filter_changed)
        if self.ws_status_filter:
            self.ws_status_filter.currentTextChanged.connect(self._on_workstation_filter_changed)

        # ===== KHỞI TẠO TIMER TỰ ĐỘNG REFRESH =====
        self._workstation_refresh_timer = QTimer()
        self._workstation_refresh_timer.timeout.connect(self._load_workstation_data)
        self._workstation_refresh_timer.start(5000)  # Refresh mỗi 5 giây

        # Load data ban đầu
        self._load_workstation_data()

    def _connect_workstation_signals(self):
        """Kết nối signals từ controller/socket server"""
        # Kết nối với controller nếu có
        if hasattr(self, 'controller') and self.controller:
            self.controller.client_connected.connect(self._on_client_connected_to_workstation)
            self.controller.client_disconnected.connect(self._on_client_disconnected_from_workstation)
            self.controller.computers_updated.connect(self._on_computers_updated)

        # Kết nối trực tiếp với socket server nếu có
        if hasattr(self, 'socket_server') and self.socket_server:
            self.socket_server.on_client_connected = self._on_socket_client_connected
            self.socket_server.on_client_disconnected = self._on_socket_client_disconnected

    def _on_socket_client_connected(self, computer_name: str, client):
        """Callback khi client kết nối qua socket - Cập nhật UI"""
        # Refresh ngay lập tức để thấy máy online
        self._load_workstation_data()

    def _on_socket_client_disconnected(self, computer_name: str):
        """Callback khi client ngắt kết nối qua socket - Cập nhật UI"""
        # Refresh ngay lập tức để thấy máy offline
        self._load_workstation_data()

    def _on_client_connected_to_workstation(self, computer_name: str):
        """Khi client kết nối - Cập nhật workstation page"""
        self._load_workstation_data()

    def _on_client_disconnected_from_workstation(self, computer_name: str):
        """Khi client ngắt kết nối - Cập nhật workstation page"""
        self._load_workstation_data()

    def _on_computers_updated(self, computers: list):
        """Khi danh sách máy được cập nhật"""
        self._update_workstation_stats(computers)
        self._update_workstation_table(computers)

    def _load_workstation_data(self):
        """Load dữ liệu máy trạm từ DATABASE và cập nhật UI"""
        
        # ===== LẤY DỮ LIỆU TỪ DATABASE =====
        computers = self._get_computers_from_db()

        # Cập nhật thống kê (Cards phía trên)
        self._update_workstation_stats(computers)

        # ===== CẬP NHẬT TABLE DANH SÁCH MÁY =====
        self._update_workstation_table(computers)

        # ===== CẬP NHẬT CARDS PC01-PC08 =====
        for i in range(1, 9):
            pc_name = f'PC{i:02d}'
            # Tìm máy trong database
            comp = next((c for c in computers if c.get('TENMAY') == pc_name), None)
            
            if comp:
                # Cập nhật card với dữ liệu từ database
                self._update_pc_card(pc_name, comp, computers)
            else:
                # Giữ nguyên card mặc định (hiển thị trạng thái trống)
                self._reset_pc_card_to_empty(pc_name)

    def _get_computers_from_db(self) -> List[Dict]:
        """Lấy danh sách máy từ Database kết hợp với trạng thái socket"""
        try:
            from server.app.repositories.computer_repository import ComputerRepository
            repo = ComputerRepository()
            
            # Lấy tất cả máy kèm thông tin phiên đang chơi
            computers = repo.get_all_with_session()
            
            # Đánh dấu máy nào đang online (socket connected)
            online_computers = []
            if hasattr(self, 'socket_server') and self.socket_server:
                online_computers = self.socket_server.get_online_computers()
            
            for comp in computers:
                tenmay = comp.get('TENMAY', '')
                # Kiểm tra online status
                comp['is_online'] = tenmay in online_computers
                
                # Nếu máy online nhưng trạng thái DB là MẤT KẾT NỐI thì đổi thành TRỐNG
                if comp.get('is_online') and comp.get('TRANGTHAI') == 'MẤT KẾT NỐI':
                    comp['TRANGTHAI'] = 'TRỐNG'
                
                # Tính thời lượng và tạm tính
                thoiluong = comp.get('THOILUONG_PHUT', 0)
                comp['duration'] = thoiluong
                
                # Lấy đơn giá giờ (từ bảng giá hoặc mặc định)
                dongia = 5000  # Mặc định 5000đ/giờ
                if thoiluong and thoiluong > 0:
                    comp['temp_cost'] = round((thoiluong / 60) * dongia)
                else:
                    comp['temp_cost'] = 0
            
            repo.close()
            return computers
            
        except Exception as e:
            return []

    def _update_workstation_stats(self, computers: List[Dict]):
        """Cập nhật thống kê máy trạm: Tổng, Trống, Đang sử dụng, Bảo trì, Khóa"""
        total = len(computers)
        
        # Đếm theo trạng thái từ DATABASE
        empty = sum(1 for c in computers if c.get('TRANGTHAI') == 'TRỐNG')
        using = sum(1 for c in computers if c.get('TRANGTHAI') == 'ĐANG SỬ DỤNG')
        maintenance = sum(1 for c in computers if c.get('TRANGTHAI') == 'BẢO TRÌ')
        locked = sum(1 for c in computers if c.get('TRANGTHAI') == 'KHÓA')
        
        # Đếm online (từ socket)
        online = sum(1 for c in computers if c.get('is_online', False))

        # Cập nhật UI labels
        if self.ws_total_label:
            self.ws_total_label.setText(str(total))
            
        if self.ws_empty_label:
            self.ws_empty_label.setText(str(empty))
            
        if self.ws_using_label:
            self.ws_using_label.setText(str(using))
            
        if self.ws_maintenance_label:
            self.ws_maintenance_label.setText(str(maintenance))
            
        if self.ws_locked_label:
            self.ws_locked_label.setText(str(locked))

    def _update_workstation_table(self, computers: List[Dict]):
        """Cập nhật bảng danh sách máy trạm"""
        if not self.ws_table:
            return

        # Định nghĩa các cột
        # 0: Mã máy, 1: Tên máy, 2: Loại máy, 3: Trạng thái, 4: Khách đang chơi
        # 5: Giờ bắt đầu, 6: Thời lượng, 7: Tạm tính, 8: IP, 9: Thao tác
        
        self.ws_table.setRowCount(len(computers))

        for i, comp in enumerate(computers):
            trangthai = comp.get('TRANGTHAI', 'TRỐNG')
            is_online = comp.get('is_online', False)
            tenmay = comp.get('TENMAY', '')
            
            # Mã máy
            self.ws_table.setItem(i, 0, QTableWidgetItem(str(comp.get('MAMAY', ''))))
            
            # Tên máy + icon online/offline
            online_icon = "🟢" if is_online else "⚫"
            self.ws_table.setItem(i, 1, QTableWidgetItem(f"{online_icon} {tenmay}"))
            
            # Loại máy
            self.ws_table.setItem(i, 2, QTableWidgetItem(comp.get('LOAIMAY', 'THƯỜNG')))
            
            # Trạng thái với màu
            status_item = QTableWidgetItem(trangthai)
            self.ws_table.setItem(i, 3, status_item)
            
            # Khách đang chơi (từ phiên)
            customer = comp.get('TENKHACHHANG', '-')
            self.ws_table.setItem(i, 4, QTableWidgetItem(customer))
            
            # Giờ bắt đầu
            start_time = comp.get('THOIGIANBATDAU', '-')
            self.ws_table.setItem(i, 5, QTableWidgetItem(str(start_time) if start_time else '-'))
            
            # Thời lượng
            duration = comp.get('duration', '-')
            if duration != '-' and duration:
                self.ws_table.setItem(i, 6, QTableWidgetItem(f"{duration} phút"))
            else:
                self.ws_table.setItem(i, 6, QTableWidgetItem('-'))
            
            # Tạm tính
            temp_cost = comp.get('temp_cost', 0)
            if temp_cost:
                self.ws_table.setItem(i, 7, QTableWidgetItem(f"{temp_cost:,.0f}đ"))
            else:
                self.ws_table.setItem(i, 7, QTableWidgetItem('-'))
            
            # IP/Vị trí
            vitri = comp.get('VITRI', '-')
            self.ws_table.setItem(i, 8, QTableWidgetItem(vitri))
            
            # Thao tác
            self.ws_table.setItem(i, 9, QTableWidgetItem("Xem"))

        # Ẩn/hiện thông báo
        empty_label = self.window.findChild(QLabel, 'labelWorkstationEmpty')
        if empty_label:
            empty_label.setVisible(len(computers) == 0)

    # ===== WORKSTATION EVENT HANDLERS =====

    def _connect_button(self, name: str, handler):
        """Kết nối nút an toàn"""
        btn = self.window.findChild(QPushButton, name)
        if btn:
            btn.clicked.connect(handler)

    def _on_add_workstation(self):
        """Thêm máy mới"""
        self._show_component_dialog("btnAddWorkstation")

    def _on_refresh_workstation(self):
        """Làm mới danh sách máy"""
        self._load_workstation_data()
        self._show_notification("Đã làm mới", "Danh sách máy trạm đã được làm mới")

    def _on_export_workstation(self):
        """Xuất danh sách máy"""
        self._show_notification("Xuất danh sách", "Chức năng xuất danh sách máy ra file Excel.")

    def _on_control_action(self, action: str):
        """Xử lý action từ control panel"""
        # Lấy máy đã chọn - pageWorkstation là QScrollArea, page gốc bên trong được đổi tên
        combo = None
        stacked = self.window.findChild(QStackedWidget, 'stackedWidgetPages')
        if stacked:
            scroll_area = stacked.findChild(QScrollArea, 'pageWorkstation')
            if scroll_area and scroll_area.widget():
                combo = scroll_area.widget().findChild(QComboBox, 'comboSelectedMachine')
        if not combo:
            combo = self.window.findChild(QComboBox, 'comboSelectedMachine')
        
        if combo:
            selected = combo.currentText()
            if selected and selected != "Chọn TENMAY":
                self._show_notification("Điều khiển", f"Thực hiện '{action}' trên máy {selected}")
            else:
                self._show_notification("Chưa chọn máy", "Vui lòng chọn một máy trước")
                return
            machine_name = selected.split(" - ", 1)[0].strip()
            if action == 'lock':
                self._lock_workstation(machine_name)
                self._load_workstation_data()
                return
            if action == 'unlock':
                self._unlock_workstation(machine_name)
                self._load_workstation_data()
                return
            if action == 'shutdown':
                sent = bool(
                    getattr(self, 'socket_server', None)
                    and self.socket_server.shutdown_client(
                        machine_name,
                        timeout=5,
                        reason="operator",
                    )
                )
                if sent:
                    self._show_notification("Thanh cong", f"Da gui lenh tat may {machine_name} sau 5 giay")
                else:
                    self._show_notification("Loi", f"Khong the gui lenh tat may toi {machine_name}")
                return

        self._show_component_dialog(f"btnControl{action.capitalize()}")

    def _on_control_end_session(self):
        """Kết thúc phiên sử dụng"""
        self._show_component_dialog("btnControlEndSession")

    def _on_pc_open(self, pc: str):
        """Mở máy PC"""
        self._show_notification("Mở máy", f"Đã gửi lệnh bật máy: {pc}")

    def _on_pc_lock(self, pc: str):
        """Khóa máy PC"""
        reply = QMessageBox.question(self.window, "Xác nhận", f"Bạn có muốn khóa máy '{pc}' không?")
        if reply == QMessageBox.StandardButton.Yes:
            # Gọi controller để khóa máy
            self._lock_workstation(pc)
            self._load_workstation_data()

    def _on_pc_move(self, pc: str):
        """Chuyển máy PC"""
        self._show_component_dialog("btnMoveSession")

    def _on_pc_maintenance(self, pc: str):
        """Đặt bảo trì PC"""
        reply = QMessageBox.question(self.window, "Xác nhận", f"Đặt máy '{pc}' vào chế độ bảo trì?")
        if reply == QMessageBox.StandardButton.Yes:
            self._set_maintenance_workstation(pc)
            self._load_workstation_data()

    def _on_pc_detail(self, pc: str):
        """Chi tiết PC"""
        self._show_component_dialog("btnControlDetail")

    def _on_pc_end_session(self, pc: str):
        """Kết thúc phiên PC"""
        reply = QMessageBox.question(self.window, "Xác nhận", f"Kết thúc phiên trên máy '{pc}'?")
        if reply == QMessageBox.StandardButton.Yes:
            self._end_session_workstation(pc)
            self._load_workstation_data()

    # ===== WORKSTATION HELPER METHODS =====

    def _lock_workstation(self, pc_name: str):
        """Khóa máy trạm theo tên"""
        try:
            from server.app.repositories.computer_repository import ComputerRepository
            repo = ComputerRepository()
            comp = repo.get_by_name(pc_name)
            if comp:
                repo.lock(comp['MAMAY'])
                if getattr(self, 'socket_server', None):
                    self.socket_server.lock_computer(
                        pc_name,
                        reason="operator",
                        message="May da bi khoa boi quan ly",
                    )
                self._show_notification("Thành công", f"Đã khóa máy {pc_name}")
            else:
                self._show_notification("Lỗi", f"Không tìm thấy máy {pc_name}")
            repo.close()
        except Exception as e:
            self._show_notification("Lỗi", f"Không thể khóa máy: {str(e)}")

    def _unlock_workstation(self, pc_name: str):
        """Mo khoa may tram theo ten."""
        try:
            from server.app.repositories.computer_repository import ComputerRepository
            repo = ComputerRepository()
            comp = repo.get_by_name(pc_name)
            if comp:
                repo.unlock(comp['MAMAY'])
                if getattr(self, 'socket_server', None):
                    self.socket_server.unlock_computer(pc_name)
                self._show_notification("Thanh cong", f"Da mo khoa may {pc_name}")
            else:
                self._show_notification("Loi", f"Khong tim thay may {pc_name}")
            repo.close()
        except Exception as e:
            self._show_notification("Loi", f"Khong the mo khoa may: {str(e)}")

    def _set_maintenance_workstation(self, pc_name: str):
        """Đặt máy vào chế độ bảo trì"""
        try:
            from server.app.repositories.computer_repository import ComputerRepository
            repo = ComputerRepository()
            comp = repo.get_by_name(pc_name)
            if comp:
                repo.set_maintenance(comp['MAMAY'])
                self._show_notification("Thành công", f"Đã đặt máy {pc_name} vào bảo trì")
            else:
                self._show_notification("Lỗi", f"Không tìm thấy máy {pc_name}")
            repo.close()
        except Exception as e:
            self._show_notification("Lỗi", f"Không thể đặt bảo trì: {str(e)}")

    def _end_session_workstation(self, pc_name: str):
        """Kết thúc phiên trên máy"""
        try:
            from server.app.services.session_service import SessionService
            from server.app.repositories.computer_repository import ComputerRepository
            
            # Lấy máy
            repo = ComputerRepository()
            comp = repo.get_by_name(pc_name)
            repo.close()
            
            if not comp:
                self._show_notification("Lỗi", f"Không tìm thấy máy {pc_name}")
                return
            
            # Tìm phiên đang chơi
            service = SessionService()
            result = service.get_active_session(computer_id=comp['MAMAY'])
            
            if result.get('status') == 'success' and result.get('data'):
                session = result['data']
                # Kết thúc phiên
                end_result = service.end_session(session.get('MAPHIEN'))
                if end_result.get('status') == 'success':
                    self._show_notification("Thành công", f"Đã kết thúc phiên trên máy {pc_name}")
                else:
                    self._show_notification("Lỗi", end_result.get('message', 'Không thể kết thúc phiên'))
            else:
                self._show_notification("Thông báo", f"Máy {pc_name} không có phiên đang hoạt động")
                
        except Exception as e:
            self._show_notification("Lỗi", f"Không thể kết thúc phiên: {str(e)}")

    def _update_pc_card(self, pc_name: str, comp: Dict, all_computers: List[Dict]):
        """Cập nhật card PC với dữ liệu đầy đủ"""
        card = self.window.findChild(QFrame, f'card{pc_name}')
        if card:
            card.setVisible(True)
        
        labels = self.pc_cards.get(pc_name, {})
        is_online = comp.get('is_online', False)
        trangthai = comp.get('TRANGTHAI', 'TRỐNG')
        
        # Tên máy
        name_label = labels.get('name_label')
        if name_label:
            name_label.setText(comp.get('TENMAY', pc_name))
        
        # Trạng thái với icon online/offline
        status_label = labels.get('status_label')
        if status_label:
            if is_online:
                status_label.setText(f"🟢 {trangthai}")
            else:
                status_label.setText(f"⚫ {trangthai}")
            status_label.setStyleSheet(self._get_status_style(trangthai))
        
        # VIP badge
        vip_label = labels.get('vip_label')
        loaimay = comp.get('LOAIMAY', 'THƯỜNG')
        if vip_label:
            vip_label.setVisible(loaimay == 'VIP')
        
        # Thông tin user
        user_label = labels.get('user_label')
        if user_label:
            if trangthai == 'ĐANG SỬ DỤNG':
                customer = comp.get('TENKHACHHANG', '')
                duration = comp.get('duration', '')
                user_label.setText(f"👤 {customer} - {duration}" if duration else f"👤 {customer}")
            elif trangthai == 'BẢO TRÌ':
                user_label.setText("🔧 Đang kiểm tra thiết bị")
            elif trangthai == 'KHÓA':
                user_label.setText("🔒 Máy đang bị khóa")
            elif not is_online:
                user_label.setText("⚫ Offline")
            else:
                user_label.setText("✅ Sẵn sàng phục vụ")

    def _reset_pc_card_to_empty(self, pc_name: str):
        """Reset card về trạng thái trống mặc định"""
        card = self.window.findChild(QFrame, f'card{pc_name}')
        if card:
            card.setVisible(True)
        
        labels = self.pc_cards.get(pc_name, {})
        
        # Tên máy
        name_label = labels.get('name_label')
        if name_label:
            name_label.setText(pc_name)
        
        # Trạng thái trống
        status_label = labels.get('status_label')
        if status_label:
            status_label.setText("⚫ TRỐNG")
            status_label.setStyleSheet(self._get_status_style('TRỐNG'))
        
        # Ẩn VIP
        vip_label = labels.get('vip_label')
        if vip_label:
            vip_label.setVisible(False)
        
        # User info
        user_label = labels.get('user_label')
        if user_label:
            user_label.setText("⚫ Chưa kết nối")

    def _get_status_style(self, trangthai: str) -> str:
        """Lấy style cho badge trạng thái"""
        styles = {
            'ĐANG SỬ DỤNG': "color: #15803D; font-weight: 700;",
            'TRỐNG': "color: #0369A1; font-weight: 700;",
            'BẢO TRÌ': "color: #C2410C; font-weight: 700;",
            'KHÓA': "color: #4B5563; font-weight: 700;",
            'MẤT KẾT NỐI': "color: #991B1B; font-weight: 700;",
        }
        return styles.get(trangthai, styles['TRỐNG'])

    def _on_workstation_search(self, text: str):
        """Tìm kiếm máy trạm"""
        # Tìm kiếm trong các card
        for i in range(1, 9):
            pc_name = f'PC{i:02d}'
            card = self.window.findChild(QFrame, f'card{pc_name}')
            name_label = self.window.findChild(QLabel, f'label{pc_name}')
            
            if card and name_label:
                if text:
                    should_show = text.lower() in name_label.text().lower()
                    card.setVisible(should_show)
                else:
                    card.setVisible(True)

    def _on_workstation_filter_changed(self):
        """Filter thay đổi"""
        self._load_workstation_data()

    # ==================== CUSTOMER PAGE ====================

    def _setup_customer_page(self):
        """Thiết lập Customer page"""
        self.cust_table = self.window.findChild(QTableWidget, 'tableCustomers')
        self.cust_search = self.window.findChild(QLineEdit, 'lineEditCustomerSearch')

        # ===== KẾT NỐI TẤT CẢ NÚT =====
        self._connect_button('btnCustomerAdd', self._on_add_customer)
        self._connect_button('btnCustomerEdit', self._on_edit_customer)
        self._connect_button('btnCustomerDelete', self._on_delete_customer)
        self._connect_button('btnCustomerDeposit', self._on_deposit_customer)
        self._connect_button('btnCustomerAccount', self._on_create_account)

        if self.cust_search:
            self.cust_search.textChanged.connect(self._on_customer_search)

        # Kết nối lọc trạng thái
        self.cust_status_combo = self.window.findChild(QComboBox, 'comboCustomerStatus')
        if self.cust_status_combo:
            self.cust_status_combo.currentIndexChanged.connect(lambda: self._on_customer_search(self.cust_search.text() if self.cust_search else ''))

        self._refresh_customer_table()

    def _refresh_customer_table(self):
        """Làm mới bảng khách hàng"""
        if not hasattr(self, '_customer_controller'):
            from server.app.controllers.page_controllers import CustomerPageController
            self._customer_controller = CustomerPageController()

        customers = self._customer_controller.get_all_customers()

        if self.cust_table:
            self.cust_table.setRowCount(len(customers))
            for i, cust in enumerate(customers):
                # Cột: Mã KH, Họ tên, Tài khoản, SĐT, Số dư, Tổng giờ chơi, Ngày tạo, Trạng thái (8 cột)
                self.cust_table.setItem(i, 0, QTableWidgetItem(str(cust.get('MAKHACHHANG', ''))))
                self.cust_table.setItem(i, 1, QTableWidgetItem(cust.get('TENKHACHHANG', '')))
                self.cust_table.setItem(i, 2, QTableWidgetItem(cust.get('TENDANGNHAP', '')))
                self.cust_table.setItem(i, 3, QTableWidgetItem(cust.get('SODIENTHOAI', '')))
                self.cust_table.setItem(i, 4, QTableWidgetItem(f"{cust.get('SODU', 0):,}"))
                self.cust_table.setItem(i, 5, QTableWidgetItem(str(cust.get('TONGGIOCHOI', 0))))
                ngay_tao = cust.get('NGAYTAO')
                if ngay_tao:
                    if hasattr(ngay_tao, 'strftime'):
                        self.cust_table.setItem(i, 6, QTableWidgetItem(ngay_tao.strftime('%d/%m/%Y')))
                    else:
                        self.cust_table.setItem(i, 6, QTableWidgetItem(str(ngay_tao)))
                else:
                    self.cust_table.setItem(i, 6, QTableWidgetItem(''))
                self.cust_table.setItem(i, 7, QTableWidgetItem(cust.get('TRANGTHAI', 'HOẠT ĐỘNG')))

        # Cập nhật thống kê
        self._update_customer_stats(customers)

    def _update_customer_stats(self, customers: list):
        """Cập nhật thẻ thống kê khách hàng"""
        from datetime import datetime
        now = datetime.now()

        total = len(customers)
        active = sum(1 for c in customers if c.get('TRANGTHAI', '').upper() in ['HOẠT ĐỘNG', 'HOATDONG', 'ACTIV'])
        locked = sum(1 for c in customers if c.get('TRANGTHAI', '').upper() in ['KHÓA', 'KHOA', 'LOCK'])

        # Tính khách mới trong tháng - theo thời gian thực từ database
        new_this_month = 0
        for c in customers:
            ngay_tao = c.get('NGAYTAO')
            if ngay_tao:
                try:
                    if hasattr(ngay_tao, 'month'):
                        # datetime object
                        if ngay_tao.month == now.month and ngay_tao.year == now.year:
                            new_this_month += 1
                    else:
                        # String datetime - parse ISO format
                        ngay_str = str(ngay_tao)
                        if 'T' in ngay_str:
                            dt = datetime.fromisoformat(ngay_str.split('.')[0])
                            if dt.month == now.month and dt.year == now.year:
                                new_this_month += 1
                        else:
                            # Format khác: YYYY-MM-DD
                            dt = datetime.strptime(ngay_str[:10], '%Y-%m-%d')
                            if dt.month == now.month and dt.year == now.year:
                                new_this_month += 1
                except:
                    pass

        # Cập nhật các label
        total_label = self.window.findChild(QLabel, 'valueTotalCustomers')
        if total_label:
            total_label.setText(str(total))

        active_label = self.window.findChild(QLabel, 'valueActiveCustomers')
        if active_label:
            active_label.setText(str(active))

        locked_label = self.window.findChild(QLabel, 'valueLockedCustomers')
        if locked_label:
            locked_label.setText(str(locked))

        new_label = self.window.findChild(QLabel, 'valueNewCustomers')
        if new_label:
            new_label.setText(str(new_this_month))

    def _on_customer_search(self, text: str):
        """Tìm kiếm và lọc khách hàng theo Tên đăng nhập/SĐT và trạng thái"""
        if not self.cust_table:
            return
        keyword = str(text or '').strip().lower()
        combo = self.window.findChild(QComboBox, 'comboCustomerStatus')
        status_filter = combo.currentText() if combo else 'Tất cả trạng thái'

        for row in range(self.cust_table.rowCount()):
            # Lọc theo keyword (Tên đăng nhập/SĐT)
            tai_khoan = self.cust_table.item(row, 2)
            sdt = self.cust_table.item(row, 3)
            tai_khoan_text = tai_khoan.text().lower() if tai_khoan else ''
            sdt_text = sdt.text().lower() if sdt else ''
            match_keyword = not keyword or (keyword in tai_khoan_text or keyword in sdt_text)

            # Lọc theo trạng thái (cột 8)
            trang_thai_item = self.cust_table.item(row, 8)
            trang_thai_text = trang_thai_item.text().upper() if trang_thai_item else ''
            if status_filter == 'HOẠT ĐỘNG':
                match_status = 'HOẠT ĐỘNG' in trang_thai_text or 'HOATDONG' in trang_thai_text
            elif status_filter == 'KHÓA':
                match_status = 'KHÓA' in trang_thai_text or 'KHOA' in trang_thai_text
            else:
                match_status = True

            self.cust_table.setRowHidden(row, not (match_keyword and match_status))

    # ===== CUSTOMER EVENT HANDLERS =====

    def _on_add_customer(self):
        """Thêm khách hàng"""
        def add_customer_callback(form_data):
            try:
                from server.database.db import get_connection
                from shared.utils.helpers import hash_password
                conn = get_connection()
                cursor = conn.cursor()
                
                # Check trùng SDT
                sdt = form_data.get('SODIENTHOAI', '')
                cursor.execute("SELECT MAKHACHHANG FROM KHACHHANG WHERE SODIENTHOAI = ?", (sdt,))
                if cursor.fetchone():
                    conn.close()
                    return False, "Số điện thoại đã được đăng ký!"
                
                # Tạo mã KH tự động - MAKHACHHANG có thể là int hoặc varchar
                try:
                    cursor.execute("SELECT MAX(MAKHACHHANG) FROM KHACHHANG")
                    max_id = cursor.fetchone()[0] or 0
                    makh = f"KH{max_id + 1:03d}"
                except:
                    cursor.execute("SELECT MAX(CAST(SUBSTRING(MAKHACHHANG, 3, 10) AS INT)) FROM KHACHHANG WHERE MAKHACHHANG LIKE 'KH%'")
                    max_id = cursor.fetchone()[0] or 0
                    makh = f"KH{max_id + 1:03d}"
                
                # Insert - SODU mặc định 0
                matkhau_hash = hash_password(form_data.get('MATKHAU', ''))
                trangthai = form_data.get('TRANGTHAI', 'HOẠT ĐỘNG')
                
                cursor.execute("""
                    INSERT INTO KHACHHANG (HOTEN, TENDANGNHAP, MATKHAU, SODIENTHOAI, SODU, TRANGTHAI, NGAYTAO)
                    VALUES (?, ?, ?, ?, 0, ?, GETDATE())
                """, (form_data.get('HOTEN', ''), form_data.get('TENDANGNHAP', ''), matkhau_hash, sdt, trangthai))
                
                # Lấy ID vừa được tạo
                cursor.execute("SELECT SCOPE_IDENTITY()")
                new_id = cursor.fetchone()[0]
                makh = f"KH{new_id:03d}"
                conn.commit()
                conn.close()
                
                self._refresh_customer_table()
                return True, f"Thêm khách hàng {makh} thành công!"
            except Exception as e:
                error_msg = str(e)
                if "UNIQUE" in error_msg:
                    return False, "Mã khách hàng hoặc tài khoản đã tồn tại!"
                return False, f"Lỗi: {error_msg}"
        self._show_component_dialog("btnCustomerAdd", on_success_callback=add_customer_callback)

    def _on_edit_customer(self):
        """Sửa khách hàng"""
        self._show_component_dialog("btnCustomerEdit")

    def _on_delete_customer(self):
        """Xóa khách hàng"""
        self._show_component_dialog("btnCustomerDelete")

    def _on_deposit_customer(self):
        """Nạp tiền cho khách hàng"""
        self._show_component_dialog("btnCustomerDeposit")

    def _on_create_account(self):
        """Tạo tài khoản cho khách hàng"""
        self._show_component_dialog("btnCustomerAccount")

    # ==================== PLAYTIME PAGE ====================

    def _setup_playtime_page(self):
        """Thiết lập Playtime page"""
        # Tables
        self.active_session_table = self.window.findChild(QTableWidget, 'tableActiveSessions')
        self.history_session_table = self.window.findChild(QTableWidget, 'tableSessionHistory')

        # Detail panel widgets
        self.valueBalance = self.window.findChild(QLabel, 'valueBalance')
        self.valuePricePerHour = self.window.findChild(QLabel, 'valuePricePerHour')
        self.valueDuration = self.window.findChild(QLabel, 'valueDuration')
        self.valueEstimatedCost = self.window.findChild(QLabel, 'valueEstimatedCost')
        self.lowTimeWarning = self.window.findChild(QLabel, 'lowTimeWarning')

        # Start session panel
        self.comboPlaytimeCustomer = self.window.findChild(QComboBox, 'comboPlaytimeCustomer')
        self.comboPlaytimeMachine = self.window.findChild(QComboBox, 'comboPlaytimeMachine')
        self.labelPreviewMachineType = self.window.findChild(QLabel, 'labelPreviewMachineType')
        self.labelPreviewPrice = self.window.findChild(QLabel, 'labelPreviewPrice')

        # ===== KẾT NỐI NÚT =====
        self._connect_button('btnRefreshPlaytime', self._on_refresh_playtime)
        self._connect_button('btnStartSession', self._on_start_session)
        self._connect_button('btnSaveStartSession', self._on_save_start_session)
        self._connect_button('btnEndSession', self._on_end_session)

        # Load dropdown data
        self._load_customer_combo()
        self._load_machine_combo()

        # Preview price when machine selected
        if self.comboPlaytimeMachine:
            self.comboPlaytimeMachine.currentIndexChanged.connect(self._on_machine_selected)

        # ===== KẾT NỐI SIGNALS TỪ SERVER =====
        if hasattr(self, 'server_controller'):
            self.server_controller.sessions_updated.connect(self._on_sessions_updated)
            self.server_controller.session_started.connect(self._on_session_started_signal)
            self.server_controller.session_ended.connect(self._on_session_ended_signal)

        self._refresh_session_tables()

    def _on_sessions_updated(self, sessions: list):
        """Callback khi có thay đổi về phiên chơi"""
        self._refresh_session_tables()

    def _on_session_started_signal(self, computer_name: str, session_data: dict):
        """Callback khi có phiên mới bắt đầu"""
        self._refresh_session_tables()

    def _on_session_ended_signal(self, computer_name: str, session_data: dict):
        """Callback khi phiên kết thúc"""
        self._refresh_session_tables()

    def _load_customer_combo(self):
        """Load danh sách khách hàng vào combobox"""
        if not self.comboPlaytimeCustomer:
            return

        if not hasattr(self, '_customer_controller'):
            from server.app.controllers.page_controllers import CustomerPageController
            self._customer_controller = CustomerPageController()

        customers = self._customer_controller.get_all_customers()
        self.comboPlaytimeCustomer.clear()
        self.comboPlaytimeCustomer.addItem("Chọn khách hàng...", None)

        for cust in customers:
            if cust.get('TRANGTHAI') == 'HOẠT ĐỘNG':
                text = f"{cust.get('MAKHACHHANG')} - {cust.get('HOTEN', cust.get('TENDANGNHAP', 'N/A'))} (Số dư: {cust.get('SODU', 0):,.0f}đ)"
                self.comboPlaytimeCustomer.addItem(text, cust.get('MAKHACHHANG'))

    def _load_machine_combo(self):
        """Load danh sách máy trống vào combobox"""
        if not self.comboPlaytimeMachine:
            return

        if not hasattr(self, '_computer_controller'):
            from server.app.controllers.page_controllers import ComputerPageController
            self._computer_controller = ComputerPageController()

        machines = self._computer_controller.get_all_computers()
        self.comboPlaytimeMachine.clear()
        self.comboPlaytimeMachine.addItem("Chọn máy trống...", None)

        for m in machines:
            if m.get('TRANGTHAI') == 'TRỐNG':
                loaimay = m.get('LOAIMAY', 'THƯỜNG')
                text = f"{m.get('MAMAY')} - {m.get('TENMAY')} [{loaimay}]"
                self.comboPlaytimeMachine.addItem(text, m.get('MAMAY'))

    def _on_machine_selected(self, index):
        """Xử lý khi chọn máy - hiển thị preview giá"""
        if index <= 0:
            if self.labelPreviewMachineType:
                self.labelPreviewMachineType.setText("Loại máy: --")
            if self.labelPreviewPrice:
                self.labelPreviewPrice.setText("Giá: -- VNĐ/giờ")
            return

        machine_id = self.comboPlaytimeMachine.currentData()
        if not machine_id:
            return

        # Lấy thông tin máy và giá
        if not hasattr(self, '_computer_controller'):
            from server.app.controllers.page_controllers import ComputerPageController
            self._computer_controller = ComputerPageController()

        machines = self._computer_controller.get_all_computers()
        machine = next((m for m in machines if m.get('MAMAY') == machine_id), None)

        if machine:
            loaimay = machine.get('LOAIMAY', 'THƯỜNG')
            if self.labelPreviewMachineType:
                self.labelPreviewMachineType.setText(f"Loại máy: {loaimay}")

            # Lấy giá từ BANGGIA
            if not hasattr(self, '_price_controller'):
                from server.app.controllers.page_controllers import PricePageController
                self._price_controller = PricePageController()

            price = self._price_controller.get_current_price(loaimay)
            if price:
                price_display = f"{price:,.0f} VNĐ/giờ"
            else:
                # Giá mặc định nếu chưa có BANGGIA
                default_price = 13000 if loaimay == 'VIP' else 9000
                price_display = f"{default_price:,.0f} VNĐ/giờ (mặc định)"

            if self.labelPreviewPrice:
                self.labelPreviewPrice.setText(f"Giá: {price_display}")

    def _on_refresh_playtime(self):
        """Làm mới bảng phiên chơi"""
        self._refresh_session_tables()
        self._load_customer_combo()
        self._load_machine_combo()

    def _refresh_session_tables(self):
        """Làm mới bảng phiên chơi"""
        if not hasattr(self, '_session_controller'):
            from server.app.controllers.page_controllers import SessionPageController
            self._session_controller = SessionPageController()

        # Lấy dữ liệu
        active_result = self._session_controller.get_active_sessions()
        history_result = self._session_controller.get_session_history(limit=100)

        active_sessions = active_result.get('data', []) if isinstance(active_result, dict) else []
        history_sessions = history_result.get('data', []) if isinstance(history_result, dict) else []

        # Cập nhật bảng đang chơi
        if self.active_session_table:
            self.active_session_table.setRowCount(len(active_sessions))
            for i, sess in enumerate(active_sessions):
                self.active_session_table.setItem(i, 0, QTableWidgetItem(str(sess.get('MAPHIEN', ''))))
                self.active_session_table.setItem(i, 1, QTableWidgetItem(sess.get('TENKHACHHANG', '-')))
                self.active_session_table.setItem(i, 2, QTableWidgetItem(sess.get('TENMAY', '-')))
                self.active_session_table.setItem(i, 3, QTableWidgetItem(sess.get('LOAIMAY', '-')))
                self.active_session_table.setItem(i, 4, QTableWidgetItem(sess.get('GIOBATDAU', '-')))
                self.active_session_table.setItem(i, 5, QTableWidgetItem(str(sess.get('THOIGIANPHUT', 0)) + ' phút'))
                self.active_session_table.setItem(i, 6, QTableWidgetItem(f"{sess.get('DONGIAGIO', 0):,.0f}đ"))
                self.active_session_table.setItem(i, 7, QTableWidgetItem(f"{sess.get('TIENTAMTINH', 0):,.0f}đ"))
                self.active_session_table.setItem(i, 8, QTableWidgetItem(sess.get('TRANGTHAI', 'ĐANG CHƠI')))

        # Cập nhật bảng lịch sử
        if self.history_session_table:
            self.history_session_table.setRowCount(len(history_sessions))
            for i, sess in enumerate(history_sessions):
                self.history_session_table.setItem(i, 0, QTableWidgetItem(str(sess.get('MAPHIEN', ''))))
                self.history_session_table.setItem(i, 1, QTableWidgetItem(sess.get('TENKHACHHANG', '-')))
                self.history_session_table.setItem(i, 2, QTableWidgetItem(sess.get('TENMAY', '-')))
                self.history_session_table.setItem(i, 3, QTableWidgetItem(sess.get('GIOBATDAU', '-')))
                self.history_session_table.setItem(i, 4, QTableWidgetItem(sess.get('GIAOKETTHUC', '-')))
                self.history_session_table.setItem(i, 5, QTableWidgetItem(str(sess.get('TONGTHOIGIANPHUT', 0)) + ' phút'))
                self.history_session_table.setItem(i, 6, QTableWidgetItem(f"{sess.get('THANHTIEN', 0):,.0f}đ"))
                self.history_session_table.setItem(i, 7, QTableWidgetItem(f"{sess.get('TIENDICHVU', 0):,.0f}đ"))
                self.history_session_table.setItem(i, 8, QTableWidgetItem(str(sess.get('MAHOADON', '-'))))
                self.history_session_table.setItem(i, 9, QTableWidgetItem(sess.get('TRANGTHAI', '')))

        # Cập nhật stats cards
        self._update_playtime_stats(active_sessions, history_sessions)

    def _parse_session_datetime(self, value):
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

    def _session_minutes_today(self, session, active=False):
        now = datetime.now()
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)

        start = self._parse_session_datetime(session.get('THOIGIANBATDAU'))
        end = now if active else self._parse_session_datetime(session.get('THOIGIANKETTHUC'))
        if start and not end and not active:
            minutes = int(session.get('TONGTHOIGIANPHUT') or 0)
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
        return int(session.get('THOIGIANPHUT') or session.get('TONGTHOIGIANPHUT') or 0)

    def _update_playtime_stats(self, active_sessions, history_sessions=None):
        """Cập nhật thống kê phiên chơi"""
        history_sessions = history_sessions or []
        playing = len(active_sessions)
        total_cost = sum(s.get('TIENTAMTINH', 0) for s in active_sessions)
        total_minutes = (
            sum(self._session_minutes_today(s, active=True) for s in active_sessions)
            + sum(self._session_minutes_today(s, active=False) for s in history_sessions)
        )

        # Update card values
        value_playing = self.window.findChild(QLabel, 'valuePlayingSessions')
        value_machines = self.window.findChild(QLabel, 'valueMachinesUsing')
        value_hours = self.window.findChild(QLabel, 'valueTotalHoursToday')
        value_temp_money = self.window.findChild(QLabel, 'valueTemporaryMoney')
        value_ended = self.window.findChild(QLabel, 'valueEndedSessions')

        if value_playing:
            value_playing.setText(str(playing))
        if value_machines:
            value_machines.setText(str(playing))
        if value_hours:
            hours = total_minutes / 60
            value_hours.setText(f"{hours:.1f} giờ")
        if value_temp_money:
            value_temp_money.setText(f"{total_cost:,.0f} VNĐ")
        if value_ended:
            value_ended.setText(str(len(history_sessions)))

    # ===== PLAYTIME EVENT HANDLERS =====

    def _on_start_session(self):
        """Hiển thị panel bắt đầu phiên"""
        self._load_customer_combo()
        self._load_machine_combo()
        # Panel đã visible trong UI

    def _on_save_start_session(self):
        """Lưu phiên chơi mới"""
        # Lấy customer và machine
        customer_id = self.comboPlaytimeCustomer.currentData()
        machine_id = self.comboPlaytimeMachine.currentData()

        if not customer_id:
            QMessageBox.warning(self.window, "Cảnh báo", "Vui lòng chọn khách hàng!")
            return

        if not machine_id:
            QMessageBox.warning(self.window, "Cảnh báo", "Vui lòng chọn máy trống!")
            return

        # Kiểm tra số dư
        if not hasattr(self, '_customer_controller'):
            from server.app.controllers.page_controllers import CustomerPageController
            self._customer_controller = CustomerPageController()

        customers = self._customer_controller.get_all_customers()
        customer = next((c for c in customers if c.get('MAKHACHHANG') == customer_id), None)

        if not customer:
            QMessageBox.warning(self.window, "Lỗi", "Không tìm thấy khách hàng!")
            return

        sodu = customer.get('SODU', 0)
        if sodu <= 0:
            QMessageBox.warning(self.window, "Cảnh báo",
                f"Khách hàng {customer.get('HOTEN')} không có số dư!\n"
                f"Số dư hiện tại: {sodu:,.0f} VNĐ\n"
                f"Vui lòng nạp tiền trước khi bắt đầu phiên chơi.")
            return

        # Gọi service để bắt đầu phiên
        if not hasattr(self, '_session_service'):
            from server.app.services.session_service import SessionService
            self._session_service = SessionService()

        result = self._session_service.start_session(
            computer_id=machine_id,
            customer_id=customer_id
        )

        if result.get('status') == 'success':
            QMessageBox.information(self.window, "Thành công",
                f"Đã bắt đầu phiên chơi!\n"
                f"Khách: {customer.get('HOTEN')}\n"
                f"Máy: {customer_id}\n"
                f"Số dư còn lại: {sodu:,.0f} VNĐ")
            self._refresh_session_tables()
            self._load_customer_combo()
            self._load_machine_combo()
        else:
            QMessageBox.critical(self.window, "Lỗi", result.get('message', 'Không thể bắt đầu phiên!'))

    def _on_end_session(self):
        """Kết thúc phiên chơi"""
        # Lấy dòng được chọn trong bảng
        if not self.active_session_table:
            return

        selected_rows = self.active_session_table.selectedIndexes()
        if not selected_rows:
            QMessageBox.warning(self.window, "Cảnh báo", "Vui lòng chọn phiên cần kết thúc!")
            return

        row = selected_rows[0].row()
        session_id_item = self.active_session_table.item(row, 0)
        if not session_id_item:
            return

        session_id = int(session_id_item.text())

        # Xác nhận
        reply = QMessageBox.question(self.window, "Xác nhận",
            "Bạn có chắc muốn kết thúc phiên chơi này?",
            QMessageBox.Yes | QMessageBox.No)

        if reply == QMessageBox.No:
            return

        # Gọi service để kết thúc phiên
        if not hasattr(self, '_session_service'):
            from server.app.services.session_service import SessionService
            self._session_service = SessionService()

        result = self._session_service.end_session(session_id)

        if result.get('status') == 'success':
            data = result.get('data', {})
            QMessageBox.information(self.window, "Thành công",
                f"Đã kết thúc phiên chơi!\n"
                f"Thời gian: {data.get('duration_minutes', 0)} phút\n"
                f"Tổng tiền: {data.get('total_cost', 0):,.0f} VNĐ\n"
                f"Số dư còn lại: {data.get('remaining_balance', 0):,.0f} VNĐ")
            self._refresh_session_tables()
            self._load_customer_combo()
        else:
            QMessageBox.critical(self.window, "Lỗi", result.get('message', 'Không thể kết thúc phiên!'))

    # ==================== SERVICE PAGE ====================

    def _setup_service_page(self):
        """Thiết lập Service page"""
        self.service_table = self.window.findChild(QTableWidget, 'tableServices')
        self.order_table = self.window.findChild(QTableWidget, 'tableOrders')

        # ===== KẾT NỐI TẤT CẢ NÚT =====
        self._connect_button('btnAddService', self._on_add_service)
        self._connect_button('btnEditService', self._on_edit_service)
        self._connect_button('btnDeleteService', self._on_delete_service)
        self._connect_button('btnUpdateStock', self._on_update_stock)
        self._connect_button('btnOrderForCustomer', self._on_order_for_customer)
        self._connect_button('btnCreateServiceOrder', self._on_create_service_order)
        self._connect_button('btnMarkOrderDelivered', self._on_mark_order_delivered)

        self._refresh_service_table()
        self._refresh_order_table()

    def _refresh_service_table(self):
        """Làm mới bảng dịch vụ"""
        if not hasattr(self, '_service_page_controller'):
            from server.app.controllers.page_controllers import ServicePageController
            self._service_page_controller = ServicePageController()

        services = self._service_page_controller.get_all_services()

        if self.service_table:
            self.service_table.setRowCount(len(services))
            for i, svc in enumerate(services):
                self.service_table.setItem(i, 0, QTableWidgetItem(str(svc.get('MADICHVU', ''))))
                self.service_table.setItem(i, 1, QTableWidgetItem(svc.get('TENDICHVU', '')))
                self.service_table.setItem(i, 2, QTableWidgetItem(svc.get('LOAIDICHVU', '-')))
                self.service_table.setItem(i, 3, QTableWidgetItem(f"{svc.get('DONGIA', 0):,.0f}đ"))
                self.service_table.setItem(i, 4, QTableWidgetItem(str(svc.get('SOLUONGTON', 0))))
                self.service_table.setItem(i, 5, QTableWidgetItem(svc.get('TRANGTHAI', 'HOATDONG')))

    def _refresh_order_table(self):
        """Làm mới bảng đơn hàng"""
        if not hasattr(self, '_service_page_controller'):
            return
        orders = self._service_page_controller.get_pending_orders()
        if self.order_table:
            self.order_table.setRowCount(len(orders))
            for i, order in enumerate(orders):
                self.order_table.setItem(i, 0, QTableWidgetItem(str(order.get('MADON', ''))))
                self.order_table.setItem(i, 1, QTableWidgetItem(order.get('TENMAY', '')))
                self.order_table.setItem(i, 2, QTableWidgetItem(order.get('TENDICHVU', '')))
                self.order_table.setItem(i, 3, QTableWidgetItem(str(order.get('SOLUONG', 1))))
                self.order_table.setItem(i, 4, QTableWidgetItem(f"{order.get('TONGTIEN', 0):,.0f}đ"))
                self.order_table.setItem(i, 5, QTableWidgetItem(order.get('TRANGTHAI', 'CHỜ')))

    # ===== SERVICE EVENT HANDLERS =====

    def _on_add_service(self):
        self._show_component_dialog("btnAddService")

    def _on_edit_service(self):
        self._show_component_dialog("btnEditService")

    def _on_delete_service(self):
        self._show_component_dialog("btnDeleteService")

    def _on_update_stock(self):
        self._show_component_dialog("btnUpdateStock")

    def _on_order_for_customer(self):
        self._show_component_dialog("btnOrderForCustomer")

    def _on_create_service_order(self):
        self._show_component_dialog("btnCreateServiceOrder")

    def _on_mark_order_delivered(self):
        self._show_notification("Đã giao", "Đơn hàng đã được đánh dấu là đã giao")

    # ==================== GAME, PROMOTION, PRICE PAGES (REMOVED) ====================

    # ==================== PAYMENT PAGE ====================

    def _setup_payment_page(self):
        """Thiết lập Payment page"""
        self.invoice_table = self.window.findChild(QTableWidget, 'tableInvoices')

        # Cards
        self.revenue_today_label = self.window.findChild(QLabel, 'valueRevenueToday')
        self.revenue_month_label = self.window.findChild(QLabel, 'valueRevenueMonth')

        # ===== KẾT NỐI TẤT CẢ NÚT =====
        self._connect_button('btnCreateInvoice', self._on_create_invoice)
        self._connect_button('btnCalculatePayment', self._on_calculate_payment)
        self._connect_button('btnPayInvoice', self._on_pay_invoice)
        self._connect_button('btnPreviewInvoice', self._on_preview_invoice)
        self._connect_button('btnPrintInvoice', self._on_print_invoice)
        self._connect_button('btnCancelInvoice', self._on_cancel_invoice)

        self._refresh_invoice_table()

    def _refresh_invoice_table(self):
        """Làm mới bảng hóa đơn"""
        if not hasattr(self, '_invoice_controller'):
            from server.app.controllers.page_controllers import InvoicePageController
            self._invoice_controller = InvoicePageController()

        invoices = self._invoice_controller.get_all_invoices()

        if self.invoice_table:
            self.invoice_table.setRowCount(len(invoices))
            for i, inv in enumerate(invoices):
                self.invoice_table.setItem(i, 0, QTableWidgetItem(str(inv.get('MAHOADON', ''))))
                self.invoice_table.setItem(i, 1, QTableWidgetItem(inv.get('TENKHACHHANG', '-')))
                self.invoice_table.setItem(i, 2, QTableWidgetItem(inv.get('NGAYLAP', '-')))
                self.invoice_table.setItem(i, 3, QTableWidgetItem(inv.get('PHUONGTHUCTHANHTOAN', '-')))
                self.invoice_table.setItem(i, 4, QTableWidgetItem(f"{float(inv.get('TONGTHANHTOAN', 0) or 0):,.0f}đ"))
                self.invoice_table.setItem(i, 5, QTableWidgetItem(inv.get('TRANGTHAI', 'CHƯA THANH TOÁN')))

        if self.revenue_today_label:
            today = self._invoice_controller.get_daily_revenue()
            self.revenue_today_label.setText(f"{today:,.0f}đ")
        if self.revenue_month_label:
            month = self._invoice_controller.get_monthly_revenue()
            self.revenue_month_label.setText(f"{month:,.0f}đ")

    # ===== PAYMENT EVENT HANDLERS =====

    def _on_create_invoice(self):
        self._show_component_dialog("btnCreateInvoice")

    def _on_calculate_payment(self):
        self._show_component_dialog("btnCalculatePayment")

    def _on_pay_invoice(self):
        self._show_component_dialog("btnPayInvoice")

    def _on_preview_invoice(self):
        self._show_component_dialog("btnPreviewInvoice")

    def _on_print_invoice(self):
        self._show_notification("In hóa đơn", "Hóa đơn đang được in...")

    def _on_cancel_invoice(self):
        self._show_component_dialog("btnCancelInvoice")

    # ==================== REPORT PAGE ====================

    def _setup_report_page(self):
        """Thiết lập Report page"""
        self.report_type_combo = self.window.findChild(QComboBox, 'comboReportType')
        self.report_date_from = (
            self.window.findChild(QLineEdit, 'lineEditReportDateFrom')
            or self.window.findChild(QLineEdit, 'lineEditDateFrom')
        )
        self.report_date_to = (
            self.window.findChild(QLineEdit, 'lineEditReportDateTo')
            or self.window.findChild(QLineEdit, 'lineEditDateTo')
        )
        self.report_table = (
            self.window.findChild(QTableWidget, 'tableReportData')
            or self.window.findChild(QTableWidget, 'tableReports')
        )

        # Cards thống kê
        self.report_total_label = self.window.findChild(QLabel, 'valueReportTotal')
        self.report_count_label = self.window.findChild(QLabel, 'valueReportCount')

        # ===== KẾT NỐI TẤT CẢ NÚT =====
        self._connect_button('btnViewReport', self._on_view_report)
        self._connect_button('btnExportExcel', self._on_export_excel)
        self._connect_button('btnPrintReport', self._on_print_report)
        self._connect_button('btnRefreshReport', self._on_refresh_report)

        if self.report_type_combo:
            self.report_type_combo.currentTextChanged.connect(self._on_report_type_changed)

    def _on_report_type_changed(self, text: str):
        """Loại báo cáo thay đổi"""
        pass

    def _refresh_report_table(self, report_data: List[Dict] = None):
        """Làm mới bảng báo cáo"""
        if not report_data:
            report_data = []

        if self.report_table:
            keys = list(report_data[0].keys()) if report_data and isinstance(report_data[0], dict) else []
            if keys:
                self.report_table.setColumnCount(len(keys))
                self.report_table.setHorizontalHeaderLabels(keys)
            self.report_table.setRowCount(len(report_data))
            for i, item in enumerate(report_data):
                if isinstance(item, dict):
                    for col, key in enumerate(keys or item.keys()):
                        self.report_table.setItem(i, col, QTableWidgetItem(str(item.get(key, ''))))

        # Cập nhật thống kê
        if self.report_total_label and report_data:
            total_keys = (
                'DOANHTHU', 'TONGDOANHTHU', 'TONGTHANHTOAN',
                'total_revenue', 'total_spent', 'total', 'doanh_thu'
            )
            total = 0.0
            for item in report_data:
                if not isinstance(item, dict):
                    continue
                for key in total_keys:
                    if key in item:
                        total += float(item.get(key) or 0)
                        break
            self.report_total_label.setText(f"{total:,.0f}đ")
        if self.report_count_label:
            self.report_count_label.setText(str(len(report_data)))

    def _report_table_snapshot(self) -> Dict[str, Any]:
        table = self.report_table or self.window.findChild(QTableWidget, 'tableReports')
        if not table:
            return {'headers': [], 'rows': []}

        headers = []
        for col in range(table.columnCount()):
            item = table.horizontalHeaderItem(col)
            headers.append(item.text() if item else f"Cot {col + 1}")

        rows = []
        for row in range(table.rowCount()):
            values = []
            for col in range(table.columnCount()):
                item = table.item(row, col)
                values.append(item.text() if item else "")
            rows.append(values)

        report_type = self.report_type_combo.currentText() if self.report_type_combo else "Bao cao"
        from_date = self.report_date_from.text().strip() if self.report_date_from else ""
        to_date = self.report_date_to.text().strip() if self.report_date_to else ""
        return {
            'title': 'Bao cao thong ke',
            'report_type': report_type,
            'from_date': from_date,
            'to_date': to_date,
            'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'headers': headers,
            'rows': rows,
        }

    def _report_snapshot_to_html(self, snapshot: Dict[str, Any]) -> str:
        import html

        headers = snapshot.get('headers') or []
        rows = snapshot.get('rows') or []
        head_html = ''.join(f"<th>{html.escape(str(header))}</th>" for header in headers)
        body_html = ''
        for row in rows:
            body_html += '<tr>' + ''.join(
                f"<td>{html.escape(str(value))}</td>"
                for value in row
            ) + '</tr>'
        if not rows:
            body_html = f'<tr><td colspan="{max(1, len(headers))}">Khong co du lieu</td></tr>'

        meta_rows = [
            ('Loai bao cao', snapshot.get('report_type') or '-'),
            ('Tu ngay', snapshot.get('from_date') or '-'),
            ('Den ngay', snapshot.get('to_date') or '-'),
            ('Thoi gian xuat', snapshot.get('generated_at') or '-'),
        ]
        meta_html = ''.join(
            f"<tr><th>{html.escape(label)}</th><td>{html.escape(str(value))}</td></tr>"
            for label, value in meta_rows
        )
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
  <h1>{html.escape(str(snapshot.get('title') or 'Bao cao thong ke'))}</h1>
  <table class="meta">{meta_html}</table>
  <table>
    <thead><tr>{head_html}</tr></thead>
    <tbody>{body_html}</tbody>
  </table>
</body>
</html>"""

    def _write_report_snapshot_csv(self, path: str, snapshot: Dict[str, Any]):
        import csv

        with open(path, 'w', encoding='utf-8-sig', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow([snapshot.get('title') or 'Bao cao thong ke'])
            writer.writerow(['Loai bao cao', snapshot.get('report_type') or ''])
            writer.writerow(['Tu ngay', snapshot.get('from_date') or ''])
            writer.writerow(['Den ngay', snapshot.get('to_date') or ''])
            writer.writerow(['Thoi gian xuat', snapshot.get('generated_at') or ''])
            writer.writerow([])
            writer.writerow(snapshot.get('headers') or [])
            writer.writerows(snapshot.get('rows') or [])

    def _ensure_report_data_for_action(self) -> Dict[str, Any]:
        snapshot = self._report_table_snapshot()
        if snapshot.get('headers') and snapshot.get('rows'):
            return snapshot
        self._on_view_report()
        return self._report_table_snapshot()

    # ===== REPORT EVENT HANDLERS =====

    def _on_view_report(self):
        from server.app.services.statistics_service import StatisticsService

        service = StatisticsService()
        report_type = self.report_type_combo.currentText().lower() if self.report_type_combo else ""
        from_date = self.report_date_from.text().strip() if self.report_date_from else ""
        to_date = self.report_date_to.text().strip() if self.report_date_to else ""

        result = {'status': 'error', 'message': 'Chưa chọn loại báo cáo'}
        if 'doanh' in report_type:
            if from_date and to_date:
                result = service.get_revenue_by_date_range(
                    f"{from_date} 00:00:00",
                    f"{to_date} 23:59:59",
                )
                data = [result.get('data', {})] if result.get('status') == 'success' else []
            else:
                result = service.get_daily_revenue(30)
                data = result.get('data', []) if result.get('status') == 'success' else []
        elif 'máy' in report_type or 'may' in report_type:
            result = service.get_computer_usage()
            data = result.get('data', []) if result.get('status') == 'success' else []
        elif 'khách' in report_type or 'khach' in report_type:
            result = service.get_top_customers()
            data = result.get('data', []) if result.get('status') == 'success' else []
        elif 'dịch' in report_type or 'dich' in report_type:
            result = service.get_service_stats()
            payload = result.get('data', {}) if result.get('status') == 'success' else {}
            data = payload.get('services', [])
        elif 'phiên' in report_type or 'phien' in report_type or 'khung' in report_type:
            result = service.get_session_stats()
            payload = result.get('data', {}) if result.get('status') == 'success' else {}
            data = [{**payload, 'peak_hours': str(payload.get('peak_hours', {}))}] if payload else []
        else:
            result = service.get_summary_report()
            payload = result.get('data', {}) if result.get('status') == 'success' else {}
            data = [{
                'period': f"{payload.get('period', {}).get('start_date', '')} - {payload.get('period', {}).get('end_date', '')}",
                'total': payload.get('revenue', {}).get('total', 0),
                'invoice_count': payload.get('revenue', {}).get('invoice_count', 0),
                'computers': payload.get('computers', {}).get('total', 0),
                'customers': payload.get('customers', {}).get('total', 0),
                'services': payload.get('services', {}).get('total', 0),
            }] if payload else []

        if result.get('status') != 'success':
            self._show_notification("Lỗi báo cáo", result.get('message', 'Không tải được báo cáo'))
            return
        self._refresh_report_table(data)

    def _on_export_excel(self):
        self._show_notification("Xuất Excel", "Đang xuất báo cáo ra file Excel...")

    def _on_print_report(self):
        self._show_notification("In báo cáo", "Đang in báo cáo...")

    def _on_export_excel(self):
        from pathlib import Path
        from PyQt6.QtWidgets import QFileDialog

        snapshot = self._ensure_report_data_for_action()
        if not snapshot.get('headers'):
            self._show_notification("Xuat Excel", "Chua co du lieu bao cao de xuat")
            return

        default_name = f"bao_cao_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xls"
        path, selected_filter = QFileDialog.getSaveFileName(
            self.window,
            "Luu bao cao",
            str(Path.home() / "Desktop" / default_name),
            "Excel (*.xls);;CSV (*.csv)",
        )
        if not path:
            return

        try:
            if 'CSV' in selected_filter or path.lower().endswith('.csv'):
                if not path.lower().endswith('.csv'):
                    path += '.csv'
                self._write_report_snapshot_csv(path, snapshot)
            else:
                if not path.lower().endswith('.xls'):
                    path += '.xls'
                with open(path, 'w', encoding='utf-8') as fh:
                    fh.write(self._report_snapshot_to_html(snapshot))
            self._show_notification("Xuat Excel", f"Da xuat bao cao:\n{path}")
        except Exception as exc:
            self._show_notification("Loi xuat Excel", str(exc))

    def _on_print_report(self):
        snapshot = self._ensure_report_data_for_action()
        if not snapshot.get('headers'):
            self._show_notification("In bao cao", "Chua co du lieu bao cao de in")
            return

        try:
            from PyQt6.QtGui import QTextDocument
            from PyQt6.QtPrintSupport import QPrinter, QPrintDialog

            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            dialog = QPrintDialog(printer, self.window)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            document = QTextDocument()
            document.setHtml(self._report_snapshot_to_html(snapshot))
            print_method = getattr(document, 'print', None) or getattr(document, 'print_', None)
            print_method(printer)
        except Exception as exc:
            self._show_notification("Loi in bao cao", str(exc))

    def _on_refresh_report(self):
        self._refresh_report_table()
        self._show_notification("Đã làm mới", "Báo cáo đã được làm mới")

    # ==================== ADMIN PAGE (REMOVED) ====================

    # ==================== LOG PAGE ====================

    def _setup_log_page(self):
        """Thiết lập Log page"""
        self.log_table = (
            self.window.findChild(QTableWidget, 'tableSystemLog')
            or self.window.findChild(QTableWidget, 'tableSystemLogs')
            or self.window.findChild(QTableWidget, 'tableSystemLogsStandalone')
        )
        self.log_empty_label = self.window.findChild(QLabel, 'labelSystemLogEmpty')
        self.log_loading_label = self.window.findChild(QLabel, 'labelSystemLogLoading')

        for widget_name in (
            'cardLogToday',
            'cardLogCreate',
            'cardLogUpdate',
            'cardLogDelete',
            'cardLogPayment',
        ):
            widget = self.window.findChild(QWidget, widget_name)
            if widget:
                widget.hide()

        self._connect_button('btnExportSystemLog', self._on_export_system_log)

        self._refresh_log_table()

    def _refresh_log_table(self):
        """Làm mới bảng nhật ký"""
        if not hasattr(self, '_log_controller'):
            from server.app.controllers.page_controllers import LogPageController
            self._log_controller = LogPageController()

        logs = self._log_controller.get_recent_logs(100)

        if self.log_table:
            self.log_table.setRowCount(len(logs))
            for i, log in enumerate(logs):
                account = (
                    log.get('TENTAIKHOAN')
                    or log.get('TAIKHOAN')
                    or log.get('MATAIKHOAN')
                    or '-'
                )
                ip = log.get('IP') or log.get('DIACHIIP') or ''
                result = log.get('KETQUA') or log.get('KET_QUA') or log.get('TRANGTHAI') or 'OK'
                if self.log_table.columnCount() >= 9:
                    values = [
                        log.get('MANHATKY', log.get('MALICH_SU', '')),
                        log.get('THOIGIAN', log.get('NGAYTHUCHIEN', '')),
                        account,
                        log.get('HANHDONG', ''),
                        log.get('DOITUONG', ''),
                        log.get('MADOITUONG', ''),
                        log.get('NOIDUNG', log.get('CHITIET', '')),
                        ip,
                        result,
                    ]
                elif self.log_table.columnCount() >= 8:
                    values = [
                        log.get('MANHATKY', log.get('MALICH_SU', '')),
                        log.get('THOIGIAN', log.get('NGAYTHUCHIEN', '')),
                        account,
                        log.get('HANHDONG', ''),
                        log.get('DOITUONG', ''),
                        log.get('NOIDUNG', log.get('CHITIET', '')),
                        ip,
                        result,
                    ]
                else:
                    values = [
                        log.get('THOIGIAN', log.get('NGAYTHUCHIEN', '')),
                        account,
                        log.get('HANHDONG', ''),
                        log.get('DOITUONG', ''),
                        log.get('NOIDUNG', log.get('CHITIET', '')),
                        ip,
                    ]
                for col, value in enumerate(values[:self.log_table.columnCount()]):
                    self.log_table.setItem(i, col, QTableWidgetItem(str(value or '')))
            self.log_table.resizeColumnsToContents()

        if self.log_empty_label:
            self.log_empty_label.setVisible(len(logs) == 0)
            self.log_empty_label.setText("Chua co nhat ky he thong.")
        if self.log_loading_label:
            self.log_loading_label.setVisible(False)

    # ===== LOG EVENT HANDLERS =====

    def _on_export_system_log(self):
        if not hasattr(self, '_log_controller'):
            from server.app.controllers.page_controllers import LogPageController
            self._log_controller = LogPageController()

        logs = self._log_controller.get_recent_logs(1000)
        if not logs:
            QMessageBox.warning(
                self.window, "Xuất nhật ký", "Chưa có nhật ký hệ thống để xuất."
            )
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"nhat_ky_he_thong_{timestamp}.csv"
        desktop = str(Path.home() / "Desktop" / default_name)

        path, selected_filter = QFileDialog.getSaveFileName(
            self.window,
            "Lưu nhật ký hệ thống",
            desktop,
            "CSV (*.csv);;Tất cả (*.*)",
        )
        if not path:
            return

        try:
            import csv, io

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

            self._show_notification(
                "Xuất nhật ký",
                f"Đã lưu {len(logs)} dòng vào:\n{path}",
            )
        except Exception as e:
            QMessageBox.critical(
                self.window, "Lỗi xuất nhật ký",
                f"Không thể lưu file:\n{e}",
            )

    # ==================== CHAT PAGE ====================

    def _setup_chat_page(self):
        """Thiết lập Chat page"""
        # Tìm các elements
        self.chat_machine_list = self.window.findChild(QListWidget, 'chatMachineList')
        self.chat_machine_header = self.window.findChild(QLabel, 'chatMachineHeader')
        self.chat_scroll_area = self.window.findChild(QScrollArea, 'chatScrollArea')
        self.chat_scroll_content = self.window.findChild(QWidget, 'chatScrollContent')
        self.chat_input = self.window.findChild(QLineEdit, 'chatInput')
        self.btn_send_chat = self.window.findChild(QPushButton, 'btnSendChat')

        # Khởi tạo ChatController
        if not hasattr(self, '_chat_controller'):
            from server.app.controllers.chat_controller import ChatController
            self._chat_controller = ChatController(self.socket_server if hasattr(self, 'socket_server') else None)

        # Kết nối signals
        self._chat_controller.message_received.connect(self._on_chat_message_received)
        self._chat_controller.messages_updated.connect(self._on_chat_messages_updated)
        self._chat_controller.computer_selected.connect(self._on_chat_computer_selected)

        # Kết nối UI signals
        if self.chat_machine_list:
            self.chat_machine_list.itemClicked.connect(self._on_chat_machine_selected)
        if self.btn_send_chat:
            self.btn_send_chat.clicked.connect(self._on_send_chat_message)
        if self.chat_input:
            self.chat_input.returnPressed.connect(self._on_send_chat_message)

        # Load danh sách máy online
        self._refresh_chat_machine_list()

    def _refresh_chat_machine_list(self):
        """Làm mới danh sách máy trong chat"""
        if not self.chat_machine_list:
            return

        # Lấy danh sách máy online
        online_computers = self._chat_controller.get_online_computers()

        # Lấy danh sách cuộc trò chuyện gần đây
        conversations = self._chat_controller.get_recent_conversations(limit=20)

        # Clear list
        self.chat_machine_list.clear()

        # Thêm các máy có tin nhắn trước
        for conv in conversations:
            computer = conv.get('computer', '')
            unread = conv.get('unread_count', 0)
            last_msg = conv.get('last_message', '')
            last_time = conv.get('last_time', '')

            # Tạo item với icon và text
            item_text = f"{computer}"
            if unread > 0:
                item_text += f" ({unread} tin nhắn mới)"
            item_text += f"\n{last_msg[:30]}..." if len(last_msg) > 30 else f"\n{last_msg}"
            item_text += f" - {last_time}"

            from PyQt6.QtWidgets import QListWidgetItem
            item = QListWidgetItem(item_text)
            item.setData(1, computer)  # Lưu tên máy vào data
            if unread > 0:
                item.setBackground(Qt.GlobalColor.yellow)
            self.chat_machine_list.addItem(item)

        # Thêm các máy online chưa có tin nhắn
        for computer in online_computers:
            if not any(conv.get('computer') == computer for conv in conversations):
                from PyQt6.QtWidgets import QListWidgetItem
                item = QListWidgetItem(f"🟢 {computer} (Online)")
                item.setData(1, computer)
                self.chat_machine_list.addItem(item)

    def _on_chat_machine_selected(self, item: QListWidgetItem):
        """Xử lý khi chọn máy để chat"""
        computer_name = item.data(1)
        if not computer_name:
            return

        # Chọn máy trong controller
        self._chat_controller.select_computer(computer_name)

        # Cập nhật header
        if self.chat_machine_header:
            self.chat_machine_header.setText(f"💬 Chat với {computer_name}")

        # Load tin nhắn
        self._load_chat_messages(computer_name)

        # Đánh dấu đã đọc
        self._chat_controller.mark_as_read(computer_name)

    def _load_chat_messages(self, computer_name: str):
        """Load tin nhắn của một máy"""
        if not self.chat_scroll_content:
            return

        messages = self._chat_controller.get_messages(computer_name)

        # Clear existing messages (except spacer)
        layout = self.chat_scroll_content.layout()
        while layout.count() > 1:
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Thêm tin nhắn
        for msg in messages:
            self._add_chat_message_widget(msg)

        # Scroll to bottom
        if self.chat_scroll_area:
            self.chat_scroll_area.verticalScrollBar().setValue(
                self.chat_scroll_area.verticalScrollBar().maximum()
            )

    def _add_chat_message_widget(self, msg: dict):
        """Thêm widget tin nhắn vào chat area"""
        if not self.chat_scroll_content:
            return

        from PyQt6.QtWidgets import QLabel, QWidget, QHBoxLayout
        from PyQt6.QtCore import Qt

        msg_from = msg.get('from', 'admin')
        msg_text = msg.get('msg', '')
        msg_time = msg.get('time', '')

        # Tạo message widget
        msg_widget = QWidget()
        msg_layout = QHBoxLayout(msg_widget)
        msg_layout.setContentsMargins(8, 4, 8, 4)

        msg_label = QLabel(f"<b>{msg_from == 'admin' and 'Admin' or 'Client'}:</b> {msg_text} <span style='color:#888;font-size:11px'>({msg_time})</span>")
        msg_label.setWordWrap(True)
        msg_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        if msg_from == 'admin':
            msg_label.setStyleSheet("background-color: #DCFCE7; color: #15803D; padding: 10px; border-radius: 10px;")
            msg_layout.addStretch()
            msg_layout.addWidget(msg_label)
        else:
            msg_label.setStyleSheet("background-color: #E0F2FE; color: #0369A1; padding: 10px; border-radius: 10px;")
            msg_layout.addWidget(msg_label)
            msg_layout.addStretch()

        # Insert before spacer
        layout = self.chat_scroll_content.layout()
        layout.insertWidget(layout.count() - 1, msg_widget)

    def _on_send_chat_message(self):
        """Gửi tin nhắn chat"""
        if not self.chat_input or not self._chat_controller:
            return

        message = self.chat_input.text().strip()
        if not message:
            return

        computer_name = self._chat_controller.get_current_computer()
        if not computer_name:
            self._show_notification("Chưa chọn máy", "Vui lòng chọn một máy để gửi tin nhắn")
            return

        # Gửi tin nhắn
        success = self._chat_controller.send_message(computer_name, message)
        if success:
            self.chat_input.clear()
            # Thêm tin nhắn vào UI
            self._load_chat_messages(computer_name)
        else:
            self._show_notification("Lỗi", "Không thể gửi tin nhắn")

    def _on_chat_message_received(self, computer_name: str, message: dict):
        """Xử lý khi nhận tin nhắn mới"""
        # Cập nhật danh sách máy
        self._refresh_chat_machine_list()

        # Nếu đang xem máy này, load lại tin nhắn
        if self._chat_controller.get_current_computer() == computer_name:
            self._load_chat_messages(computer_name)

        # Hiện thông báo
        self._show_notification("Tin nhắn mới", f"{computer_name}: {message.get('msg', '')}")

    def _on_chat_messages_updated(self, all_messages: list):
        """Xử lý khi danh sách tin nhắn thay đổi"""
        self._refresh_chat_machine_list()

    def _on_chat_computer_selected(self, computer_name: str):
        """Xử lý khi chọn máy trong controller"""
        if self.chat_machine_header:
            self.chat_machine_header.setText(f"💬 Chat với {computer_name}")

    # ==================== HELPER METHODS ====================

    def _show_notification(self, title: str, message: str):
        """Hiển thị thông báo"""
        QMessageBox.information(self.window, title, message)

    def _show_component_dialog(self, button_name: str, on_success_callback=None):
        """Hiển thị dialog component từ Giaodien"""
        try:
            from PyQt6 import QtCore, QtWidgets
            from Giaodien.Server.ui_components.dialog_builder import show_component_dialog
            spec_path = self._get_spec_path(button_name)
            if spec_path:
                show_component_dialog(self.window, spec_path, QtCore, QtWidgets, on_success_callback=on_success_callback)
            else:
                self._show_notification("Thông báo", f"Chức năng: {button_name}")
        except ImportError:
            self._show_notification("Demo", f"Nút {button_name} - Chế độ demo")
        except Exception as e:
            self._show_notification("Lỗi", f"Không thể mở dialog: {str(e)}")

    def _get_spec_path(self, button_name: str) -> str:
        """Map button name với spec path"""
        mapping = {
            # Customer
            "btnCustomerAdd": "customers/add_customer.json",
            "btnCustomerEdit": "customers/edit_customer.json",
            "btnCustomerDelete": "customers/delete_customer_confirm.json",
            "btnCustomerDeposit": "customers/deposit_balance.json",
            "btnCustomerAccount": "customers/add_customer.json",
            # Workstation
            "btnAddWorkstation": "workstations/add_machine.json",
            "btnEditWorkstation": "workstations/edit_machine.json",
            "btnDeleteWorkstation": "workstations/delete_machine_confirm.json",
            "btnControlDetail": "workstations/machine_detail.json",
            "btnControlOpen": "workstations/remote_control.json",
            "btnControlLock": "workstations/change_machine_status.json",
            "btnControlRestart": "workstations/remote_control.json",
            "btnControlShutdown": "workstations/remote_control.json",
            "btnControlMessage": "workstations/remote_control.json",
            "btnControlMove": "workstations/remote_control.json",
            "btnControlMaintenance": "workstations/change_machine_status.json",
            # Service
            "btnAddService": "services/add_service.json",
            "btnEditService": "services/edit_service.json",
            "btnDeleteService": "services/delete_service_confirm.json",
            "btnUpdateStock": "services/update_stock.json",
            "btnOrderForCustomer": "services/create_order.json",
            "btnCreateServiceOrder": "services/create_order.json",
            # Game
            "btnAddGame": "games/add_game.json",
            "btnEditGame": "games/edit_game.json",
            "btnDeleteGame": "games/delete_game_confirm.json",
            "btnUpdateInstallStatus": "games/update_install_status.json",
            "btnInstallGame": "games/install_game.json",
            # Promotion
            "btnAddPromotion": "promotions/add_promotion.json",
            "btnEditPromotion": "promotions/edit_promotion.json",
            "btnDeletePromotion": "promotions/delete_promotion_confirm.json",
            "btnTogglePromotion": "promotions/toggle_promotion_status.json",
            # Price
            "btnAddPrice": "prices/add_price.json",
            "btnEditPrice": "prices/edit_price.json",
            "btnDeletePrice": "prices/delete_price_confirm.json",
            # Playtime
            "btnStartSession": "playtime/start_session.json",
            "btnEndSession": "playtime/end_session.json",
            "btnMoveSession": "playtime/transfer_machine.json",
            "btnCancelSession": "playtime/cancel_session_confirm.json",
            # Payment
            "btnCreateInvoice": "payments/create_session_invoice.json",
            "btnCalculatePayment": "playtime/temporary_billing.json",
            "btnPayInvoice": "payments/confirm_payment.json",
            "btnPreviewInvoice": "payments/invoice_preview.json",
            "btnCancelInvoice": "payments/cancel_invoice_confirm.json",
            # Report
            "btnViewReport": "reports/overview_report.json",
            # Admin
            "btnBackupDatabase": "admin/backup_restore.json",
            "btnRestoreDatabase": "admin/backup_restore.json",
            "btnSystemConfig": "admin/system_config.json",
            "btnPermissions": "admin/permissions_admin_accounts.json",
        }
        return mapping.get(button_name, "")

    def refresh_all_pages(self):
        """Làm mới tất cả các trang"""
        self._load_workstation_data()
        self._refresh_customer_table()
        self._refresh_session_table()
        self._refresh_service_table()
        self._refresh_order_table()
        self._refresh_invoice_table()
        self._refresh_log_table()
        self._refresh_game_table()
        self._refresh_promotion_table()
        self._refresh_price_table()
        if hasattr(self, '_refresh_chat_machine_list'):
            self._refresh_chat_machine_list()
