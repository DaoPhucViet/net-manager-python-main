from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

_PROJECT_ROOT = Path(__file__).resolve().parents[2]

def _setup_path():
    if str(_PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(_PROJECT_ROOT))

_setup_path()

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

@pytest.fixture(scope="module")
def qapp():
    try:
        from PyQt6 import QtWidgets
    except ImportError:
        QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv[:1])
    yield app

def test_ai_chat_page_instantiation(qapp) -> None:
    from server.app.views.ai_chat_page import AIChatPage
    page = AIChatPage()
    assert page.objectName() == AIChatPage.OBJECT_NAME
    assert page.chat_display is not None
    assert page.chat_input is not None
    assert page.btn_send is not None

def test_sql_worker_extraction() -> None:
    from server.app.views.ai_chat_page import AIChatWorker
    worker = AIChatWorker("", [])
    
    text_with_sql = "Để tôi tra cứu giúp bạn:\n<sql>SELECT * FROM MAYTRAM</sql>\nChúc bạn vui vẻ!"
    extracted = worker._extract_sql(text_with_sql)
    assert extracted == "SELECT * FROM MAYTRAM"

    text_no_sql = "Không có câu lệnh SQL nào ở đây."
    assert worker._extract_sql(text_no_sql) is None

def test_sql_worker_prevent_destructive_commands() -> None:
    from server.app.views.ai_chat_page import AIChatWorker
    worker = AIChatWorker("", [])
    
    destructive = [
        "DROP TABLE MAYTRAM",
        "DELETE FROM KHACHHANG WHERE MAKHACHHANG = 1",
        "UPDATE DICHVU SET DONGIA = 0",
        "INSERT INTO NHATKYHETHONG (HANHDONG) VALUES ('hack')"
    ]
    
    for query in destructive:
        res = worker._execute_sql(query)
        assert "Lỗi: Không được phép" in res
