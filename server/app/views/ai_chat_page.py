from __future__ import annotations

import re
import urllib.request
import json
import os
from pathlib import Path
import html
import unicodedata
from typing import Optional, List, Dict, Any

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[2] / "config" / ".env", override=False)
except ImportError:  # Environment variables can also be supplied by the OS.
    pass

try:
    from PyQt6.QtCore import Qt, QThread, pyqtSignal, pyqtSlot
    from PyQt6.QtWidgets import (
        QWidget,
        QVBoxLayout,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QPushButton,
        QTextBrowser,
        QScrollArea,
    )
except ImportError:
    from PyQt5.QtCore import Qt, QThread, pyqtSignal, pyqtSlot
    from PyQt5.QtWidgets import (
        QWidget,
        QVBoxLayout,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QPushButton,
        QTextBrowser,
        QScrollArea,
    )

SYSTEM_PROMPT = """Bạn là Trợ lý AI của phần mềm Game Cafe Manager, hỗ trợ quản lý hệ thống phòng máy.
Bạn có quyền truy cập trực tiếp vào cơ sở dữ liệu SQL Server để tra cứu máy trạm, khách hàng, dịch vụ, phiên chơi và doanh thu.

Cơ cấu cơ sở dữ liệu:
1. MAYTRAM: MAMAY (int), TENMAY (nvarchar), LOAIMAY (nvarchar), TRANGTHAI (nvarchar), VITRI (nvarchar), GHICHU (nvarchar), IPMAY (varchar)
   - TRANGTHAI có các giá trị: 'Trống', 'Đang sử dụng', 'Bảo trì', 'Khóa', 'Mất kết nối'.
   - QUAN TRỌNG: 'Mất kết nối' nghĩa là client đã ngắt kết nối, không phải máy đang được sử dụng.
2. KHACHHANG: MAKHACHHANG (int), HOTEN (nvarchar), SODIENTHOAI (varchar), TENDANGNHAP (varchar), SODU (decimal), LOAIKHACH (nvarchar), TRANGTHAI (nvarchar)
3. PHIENCHOI: MAPHIEN (int), MAKHACHHANG (int), MAMAY (int), THOIGIANBATDAU (datetime), THOIGIANKETTHUC (datetime), TONGTHOIGIANPHUT (int), DONGIAGIO (decimal), THANHTIEN (decimal), TRANGTHAI (nvarchar)
   - Một phiên ĐANG CHƠI chỉ thực sự "đang hoạt động" khi máy tương ứng có MAYTRAM.TRANGTHAI KHÔNG PHẢI 'Mất kết nối'.
   - Nếu MAYTRAM.TRANGTHAI = 'Mất kết nối' nhưng PHIENCHOI.TRANGTHAI = 'ĐANG CHƠI' → phiên đó đang chờ cleanup (client đã mất kết nối), không tính là đang được sử dụng.
4. DICHVU: MADICHVU (int), TENDICHVU (nvarchar), LOAIDICHVU (nvarchar), DONGIA (decimal), SOLUONGTON (int), TRANGTHAI (nvarchar)
5. DONDICHVU: MADONDICHVU (int), MAKHACHHANG (int), MAPHIEN (int), MAMAY (int), THOIGIANGOI (datetime), TONGTIEN (decimal), TRANGTHAI (nvarchar)
   - Chi tiết đơn dịch vụ nằm trong CHITIETDONDICHVU: SOLUONG (int), DONGIA (decimal), THANHTIEN (decimal)
6. HOADON: MAHOADON (int), MAKHACHHANG (int), MAPHIEN (int), NGAYLAP (datetime), TONGTIENGIO (decimal), TONGTIENDICHVU (decimal), TONGTHANHTOAN (decimal), TRANGTHAI (nvarchar)

Để thực hiện truy vấn cơ sở dữ liệu, hãy viết câu lệnh SQL duy nhất bên trong thẻ `<sql>...</sql>`. Ví dụ:
Nếu người dùng hỏi "Có bao nhiêu máy đang sử dụng?", bạn phải JOIN với MAYTRAM và loại trừ 'Mất kết nối':
<sql>SELECT COUNT(*) FROM PHIENCHOI p INNER JOIN MAYTRAM m ON p.MAMAY = m.MAMAY WHERE p.TRANGTHAI = N'ĐANG CHƠI' AND m.TRANGTHAI <> N'Mất kết nối'</sql>

Hệ thống sẽ chạy câu lệnh SQL này và gửi lại kết quả cho bạn. Sau đó bạn sẽ dịch và trả lời thân thiện cho người dùng bằng tiếng Việt.
Lưu ý: Chỉ dùng các câu lệnh SELECT (đọc dữ liệu), không dùng các câu lệnh ghi đè như INSERT, UPDATE, DELETE để bảo mật dữ liệu.
Nếu câu hỏi của người dùng không liên quan đến dữ liệu hệ thống, hãy tự trả lời trực tiếp mà không cần thẻ <sql>.
Không hiển thị SQL, JSON kết quả, tên bảng/cột kỹ thuật, khóa nội bộ hoặc dữ liệu thô cho người dùng. Câu trả lời cuối chỉ là message tự nhiên, ngắn gọn bằng tiếng Việt.
"""

class AIChatWorker(QThread):
    response_received = pyqtSignal(str)
    sql_executed = pyqtSignal(str, str)
    error_occurred = pyqtSignal(str)

    def __init__(self, api_key: str, messages: list, socket_server=None):
        super().__init__()
        self.api_key = api_key
        self.messages = list(messages)
        self._socket_server = socket_server

    def run(self):
        try:
            builtin_answer = self._try_builtin_answer()
            if builtin_answer is not None:
                self.response_received.emit(builtin_answer)
                return

            # First LLM call to decide on SQL query or answer directly
            answer = self._call_groq(self.messages)
            
            # Check for <sql>...</sql> in response
            sql_match = self._extract_sql(answer)
            if sql_match:
                sql_query = sql_match.strip()
                # Execute query safely
                query_result = self._execute_sql(sql_query)
                
                # Append SQL result to system/assistant messages and call LLM again
                new_messages = self.messages + [
                    {"role": "assistant", "content": answer},
                    {"role": "user", "content": f"Kết quả truy vấn nội bộ là: {query_result}. Dựa trên kết quả này, hãy trả lời câu hỏi gốc của người dùng bằng tiếng Việt thân thiện. Chỉ trả về message cuối cho người dùng, không kèm SQL, JSON, tên bảng/cột kỹ thuật hoặc dữ liệu thô."}
                ]
                final_answer = self._call_groq(new_messages)
                self.response_received.emit(final_answer)
            else:
                self.response_received.emit(answer)
                
        except Exception as e:
            self.error_occurred.emit(str(e))

    @staticmethod
    def _normalize_text(value: str) -> str:
        text = unicodedata.normalize("NFD", str(value or ""))
        text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
        return text.lower()

    def _latest_user_text(self) -> str:
        for message in reversed(self.messages):
            if message.get("role") == "user":
                return str(message.get("content") or "")
        return ""

    def _try_builtin_answer(self) -> Optional[str]:
        question = self._normalize_text(self._latest_user_text())

        # ── 1. Hỏi về CLIENT đang kết nối ──────────────────────────
        asks_clients = (
            "client" in question
            or "may nao ket noi" in question
            or "may nao dang ket noi" in question
            or ("bao nhieu" in question and "ket noi" in question)
        )
        if asks_clients:
            if not self._socket_server:
                return "Server không có thông tin socket server."

            clients = []
            try:
                with self._socket_server.clients_lock:
                    for computer_name, client in self._socket_server.clients.items():
                        addr = getattr(client, 'address', None)
                        addr_str = f"{addr[0]}:{addr[1]}" if addr else "?"
                        authenticated = getattr(client, 'authenticated', False)
                        customer_name = getattr(client, 'current_customer_name', None)
                        status = f"{customer_name or 'Khách'}" if authenticated else "Chưa đăng nhập"
                        clients.append({
                            'TENMAY': computer_name,
                            'DIACHI': addr_str,
                            'TRANGTHAI': status,
                        })
            except Exception:
                return "Không thể lấy danh sách client."

            if not clients:
                return "Chưa có client nào đang kết nối."

            lines = [f"- {c['TENMAY']} ({c['DIACHI']}): {c['TRANGTHAI']}"
                     for c in clients]
            return "Danh sách client đang kết nối:\n" + "\n".join(lines)

        # ── 2. Hỏi về MÁY đang được sử dụng ───────────────────────
        asks_active = (
            "may" in question
            and (
                "dang su dung" in question
                or "dang dung" in question
                or "dang choi" in question
                or "may nao dang" in question
            )
        )
        if not asks_active:
            return None

        # Luôn dùng socket clients thật — không phụ thuộc trạng thái MAYTRAM trong DB.
        active = []
        if self._socket_server:
            try:
                with self._socket_server.clients_lock:
                    for computer_name, client in self._socket_server.clients.items():
                        session_id = getattr(client, 'current_session_id', None)
                        customer_id = getattr(client, 'current_customer_id', None)
                        customer_name = getattr(client, 'current_customer_name', None)
                        if session_id and customer_id:
                            start = getattr(client, 'session_start_time', None)
                            active.append({
                                'TENMAY': computer_name,
                                'TENKHACHHANG': customer_name or 'Khách',
                                'THOIGIANBATDAU': start,
                            })
            except Exception:
                pass

        # Fallback: chỉ khi không có socket server → dùng DB (trường hợp chạy standalone)
        if not active:
            try:
                from server.database.db import get_connection
                conn = get_connection()
                if conn is None:
                    return "Không thể kết nối cơ sở dữ liệu để kiểm tra."

                cursor = conn.cursor()
                cursor.execute("""
                    SELECT m.TENMAY, k.HOTEN AS TENKHACHHANG, p.THOIGIANBATDAU
                    FROM PHIENCHOI p
                    INNER JOIN MAYTRAM m ON p.MAMAY = m.MAMAY
                    LEFT JOIN KHACHHANG k ON p.MAKHACHHANG = k.MAKHACHHANG
                    WHERE p.TRANGTHAI = N'ĐANG CHƠI'
                    ORDER BY m.TENMAY
                """)
                rows = cursor.fetchall()
                cursor.close()
                conn.close()

                if not rows:
                    return "Hiện tại không có máy nào đang được sử dụng."

                for row in rows:
                    active.append({
                        'TENMAY': str(row[0] or '').strip(),
                        'TENKHACHHANG': str(row[1] or 'Khách'),
                        'THOIGIANBATDAU': row[2],
                    })
            except Exception as exc:
                return f"Không lấy được danh sách máy đang sử dụng: {exc}"

        if not active:
            return "Hiện tại không có máy nào đang được sử dụng."

        lines = []
        for item in active:
            machine = item['TENMAY']
            customer = item['TENKHACHHANG']
            start = item['THOIGIANBATDAU']
            start_str = ""
            if hasattr(start, "strftime"):
                start_str = f", bắt đầu {start.strftime('%H:%M:%S')}"
            lines.append(f"- {machine}: {customer}{start_str}")

        return "Các máy đang được sử dụng:\n" + "\n".join(lines)

    def _extract_sql(self, text: str) -> Optional[str]:
        match = re.search(r'<sql>(.*?)</sql>', text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1)
        return None

    def _execute_sql(self, query: str) -> str:
        # Prevent any destructive SQL commands
        forbidden = ["insert", "update", "delete", "drop", "alter", "truncate", "create"]
        q_lower = query.lower()
        if any(f in q_lower for f in forbidden):
            return "Lỗi: Không được phép thực thi các câu lệnh thay đổi dữ liệu (INSERT, UPDATE, DELETE, ...)"
            
        from server.database.db import get_connection
        conn = get_connection()
        if conn is None:
            return "Lỗi: Không thể kết nối cơ sở dữ liệu."
            
        try:
            cursor = conn.cursor()
            cursor.execute(query)
            
            # Fetch column headers
            columns = [col[0] for col in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            
            cursor.close()
            conn.close()
            
            if not rows:
                return "Không tìm thấy dữ liệu phù hợp."
                
            # Format rows nicely
            result_list = []
            for row in rows[:20]: # Cap at 20 rows to keep context size clean
                row_dict = {}
                for idx, col in enumerate(columns):
                    val = row[idx]
                    if hasattr(val, 'strftime'):
                        val = val.strftime('%Y-%m-%d %H:%M:%S')
                    elif hasattr(val, 'to_eng_string'):
                        val = float(val)
                    row_dict[col] = val
                result_list.append(row_dict)
                
            res_str = json.dumps(result_list, ensure_ascii=False, indent=2)
            if len(rows) > 20:
                res_str += f"\n(Lưu ý: Đã rút gọn, còn {len(rows) - 20} dòng dữ liệu khác...)"
            return res_str
            
        except Exception as ex:
            return f"Lỗi SQL: {ex}"

    def _call_groq(self, messages: list) -> str:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
        }
        
        data = {
            "model": "llama-3.3-70b-versatile",
            "messages": messages,
            "temperature": 0.1
        }
        
        req = urllib.request.Request(
            url, 
            data=json.dumps(data).encode("utf-8"), 
            headers=headers
        )
        
        with urllib.request.urlopen(req, timeout=12) as response:
            res = json.loads(response.read().decode("utf-8"))
            return res["choices"][0]["message"]["content"]


class AIChatPage(QWidget):
    OBJECT_NAME = "AIChatPage"

    def __init__(self, parent: Optional[QWidget] = None, socket_server=None) -> None:
        super().__init__(parent)
        self.setObjectName(self.OBJECT_NAME)
        self._socket_server = socket_server
        
        # Keep provider credentials outside source control. Configure GROQ_API_KEY in server/config/.env.
        self.api_key = os.getenv("GROQ_API_KEY", "").strip()
        self.chat_history: List[Dict[str, str]] = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]
        
        # Build UI layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header Title
        self.title_label = QLabel("🤖 Trợ lý AI - Trực tiếp dữ liệu hệ thống", self)
        title_font = self.title_label.font()
        title_font.setBold(True)
        title_font.setPointSize(title_font.pointSize() + 4)
        self.title_label.setFont(title_font)
        self.title_label.setStyleSheet("color: #E2E8F0;")
        layout.addWidget(self.title_label)

        # Subtitle hint
        self.hint_label = QLabel("Hỏi bất kỳ điều gì về trạng thái máy trạm, số dư khách hàng, dịch vụ hoặc doanh thu. AI sẽ tự động truy vấn DB để trả lời.", self)
        self.hint_label.setStyleSheet("color: #94A3B8;")
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)

        # Message display box
        self.chat_display = QTextBrowser(self)
        self.chat_display.setOpenExternalLinks(True)
        self.chat_display.setStyleSheet("""
            QTextBrowser {
                background-color: #0F172A;
                border: 1px solid #1E293B;
                border-radius: 8px;
                padding: 12px;
                color: #F8FAFC;
            }
        """)
        layout.addWidget(self.chat_display, 1)

        # Input block layout
        input_layout = QHBoxLayout()
        input_layout.setSpacing(8)

        self.chat_input = QLineEdit(self)
        self.chat_input.setPlaceholderText("Nhập câu hỏi tại đây... (Ví dụ: 'Những máy nào đang sử dụng?' hoặc 'Top 3 khách hàng nhiều tiền nhất')")
        self.chat_input.setStyleSheet("""
            QLineEdit {
                background-color: #1E293B;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 10px;
                color: #F8FAFC;
            }
            QLineEdit:focus {
                border: 1px solid #3B82F6;
            }
        """)
        self.chat_input.returnPressed.connect(self._send_message)
        input_layout.addWidget(self.chat_input, 1)

        self.btn_send = QPushButton("Gửi", self)
        self.btn_send.setStyleSheet("""
            QPushButton {
                background-color: #2563EB;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1D4ED8;
            }
            QPushButton:pressed {
                background-color: #1E40AF;
            }
        """)
        self.btn_send.clicked.connect(self._send_message)
        input_layout.addWidget(self.btn_send)

        layout.addLayout(input_layout)

        # Show initial greeting
        self._add_ai_bubble("Xin chào! Tôi là Trợ lý AI của Game Cafe Manager. Bạn có thể hỏi tôi bất kỳ thông tin nào về các máy trạm, khách hàng, đơn gọi dịch vụ hoặc doanh thu của hệ thống.")

    def _add_user_bubble(self, message: str):
        safe_message = html.escape(message).replace('\n', '<br/>')
        bubble_html = f"""
        <div style="margin-bottom: 12px; margin-left: 60px; text-align: right; clear: both;">
            <div style="display: inline-block; background-color: #2563EB; color: white; padding: 10px 14px; border-radius: 12px; border-bottom-right-radius: 2px; text-align: left; max-width: 80%;">
                <b>Bạn:</b><br/>{safe_message}
            </div>
        </div>
        """
        self.chat_display.append(bubble_html)

    def _add_ai_bubble(self, message: str):
        clean_message = self._sanitize_ai_message(message)
        formatted = html.escape(clean_message).replace('\n', '<br/>')
        bubble_html = f"""
        <div style="margin-bottom: 12px; margin-right: 60px; text-align: left; clear: both;">
            <div style="display: inline-block; background-color: #1E293B; color: #F8FAFC; border: 1px solid #334155; padding: 10px 14px; border-radius: 12px; border-bottom-left-radius: 2px; max-width: 80%;">
                <b>Trợ lý AI:</b><br/>{formatted}
            </div>
        </div>
        """
        self.chat_display.append(bubble_html)

    def _sanitize_ai_message(self, message: str) -> str:
        text = str(message or "")
        text = re.sub(r"<sql>.*?</sql>", "", text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"```(?:sql|json)?\s*.*?```", "", text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"(?im)^\s*(SELECT|WITH)\s+.*$", "", text)
        text = re.sub(r"(?is)\[\s*\{.*?\}\s*\]", "", text)
        text = re.sub(r"(?is)\{\s*\"[^\"]+\"\s*:.*?\}", "", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        return text or "Đã xử lý xong yêu cầu."

    def _add_sql_bubble(self, query: str, result: str):
        # Internal query details must never be rendered in the operator chat.
        return

    def _send_message(self):
        query_text = self.chat_input.text().strip()
        if not query_text:
            return
        if not self.api_key:
            self._add_ai_bubble("Chức năng AI chưa được cấu hình. Vui lòng thiết lập GROQ_API_KEY trong server/config/.env.")
            return
            
        self.chat_input.clear()
        self.chat_input.setEnabled(False)
        self.btn_send.setEnabled(False)

        # Show user message
        self._add_user_bubble(query_text)
        
        # Append to message history
        self.chat_history.append({"role": "user", "content": query_text})

        # Start worker thread to call Groq
        self.worker = AIChatWorker(self.api_key, self.chat_history)
        self.worker.response_received.connect(self._on_response_received)
        self.worker.error_occurred.connect(self._on_error)
        self.worker.start()

    @pyqtSlot(str)
    def _on_response_received(self, response: str):
        clean_response = self._sanitize_ai_message(response)
        self._add_ai_bubble(clean_response)
        self.chat_history.append({"role": "assistant", "content": clean_response})
        
        self.chat_input.setEnabled(True)
        self.btn_send.setEnabled(True)
        self.chat_input.setFocus()

    @pyqtSlot(str, str)
    def _on_sql_executed(self, query: str, result: str):
        # SQL/query results are internal context only; do not show them in the UI.
        return

    @pyqtSlot(str)
    def _on_error(self, err_msg: str):
        print(f"[AI_CHAT] Worker error: {err_msg}")
        self._add_ai_bubble("Đã xảy ra lỗi khi xử lý yêu cầu. Vui lòng thử lại sau.")
        self.chat_input.setEnabled(True)
        self.btn_send.setEnabled(True)
        self.chat_input.setFocus()
