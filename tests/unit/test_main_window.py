"""Unit tests for ``server.app.views.main_window``.

Covers the dashboard shell mandated by Requirements 1.1, 1.2 and 1.6:

* The window's central layout is a ``QSplitter(sidebar | content)``.
* The sidebar width is bounded between 200 and 280 px.
* The content area has at least 16 px of padding on every side.
* The header exposes operator-name, server-time and two connectivity
  indicators (Database, Realtime_Channel) and reacts to the documented
  slots.

If neither PyQt5 nor pytest-qt is available in the test environment the
suite degrades to a smoke import test, as agreed in the task brief.
"""
from __future__ import annotations

from datetime import datetime

import pytest

# ---------------------------------------------------------------------------
# Smoke import — runs even when PyQt5 is not installed.
# ---------------------------------------------------------------------------


pytestmark = pytest.mark.unit


def test_main_window_module_imports():
    """The module must always be importable so callers do not break."""
    pytest.importorskip("PyQt5", reason="PyQt5 not installed; smoke import only.")
    from server.app.views import main_window  # noqa: F401  (side-effect import)


# ---------------------------------------------------------------------------
# Shared Qt fixtures.  Use pytest-qt's ``qapp`` when available, otherwise
# fall back to a plain QApplication that is shared across tests.
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def qapp():
    pytest.importorskip("PyQt5", reason="PyQt5 not installed.")
    try:
        # Prefer pytest-qt if it is installed.
        from pytestqt.qt_compat import qt_api  # noqa: F401
    except Exception:
        pass

    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance()
    created_here = False
    if app is None:
        app = QApplication([])
        created_here = True
    yield app
    # Do not call ``app.quit()`` — other tests in the session may need it.
    if created_here:
        app.processEvents()


# ---------------------------------------------------------------------------
# HeaderWidget
# ---------------------------------------------------------------------------


def test_header_widget_renders_required_content(qapp):
    """Property 42 spirit: the header always renders operator name, server
    time and one indicator each for ``Database`` and ``Realtime_Channel``.
    """
    from server.app.views.main_window import (
        CONN_CONNECTED,
        CONN_DISCONNECTED,
        HeaderWidget,
    )

    header = HeaderWidget()
    try:
        # Operator name slot
        header.set_operator_name("admin")
        assert header.operator_label.text() == "admin"

        # Server time slot — explicit override is reflected on the label.
        header.set_server_time(datetime(2024, 7, 15, 10, 30, 0))
        assert header.server_time_label.text() == "2024-07-15 10:30:00"

        # Connectivity indicators exist as labels and start at a known state.
        assert header.database_dot is not None
        assert header.realtime_dot is not None
        assert header.database_status == CONN_DISCONNECTED
        assert header.realtime_status == CONN_DISCONNECTED

        # Setting valid statuses updates both the state and the QSS property.
        header.set_database_status(CONN_CONNECTED)
        header.set_realtime_status(CONN_CONNECTED)
        assert header.database_status == CONN_CONNECTED
        assert header.realtime_status == CONN_CONNECTED
        assert header.database_dot.property("state") == CONN_CONNECTED
        assert header.realtime_dot.property("state") == CONN_CONNECTED
    finally:
        header.deleteLater()


def test_header_widget_rejects_unknown_connectivity_state(qapp):
    from server.app.views.main_window import HeaderWidget

    header = HeaderWidget()
    try:
        with pytest.raises(ValueError):
            header.set_database_status("loitering")
        with pytest.raises(ValueError):
            header.set_realtime_status("nope")
    finally:
        header.deleteLater()


def test_header_widget_set_operator_name_handles_none(qapp):
    from server.app.views.main_window import HeaderWidget

    header = HeaderWidget()
    try:
        header.set_operator_name(None)
        assert header.operator_label.text() == ""
    finally:
        header.deleteLater()


# ---------------------------------------------------------------------------
# MainWindow
# ---------------------------------------------------------------------------


def test_main_window_layout_uses_splitter_with_sidebar_and_content(qapp):
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QListWidget, QSplitter, QStackedWidget

    from server.app.views.main_window import (
        CONTENT_PADDING,
        HeaderWidget,
        MainWindow,
        SIDEBAR_MAX_WIDTH,
        SIDEBAR_MIN_WIDTH,
    )

    window = MainWindow()
    try:
        # Header is present and is a HeaderWidget instance (Req 1.6).
        assert isinstance(window.header, HeaderWidget)

        # Splitter is horizontal with exactly two children: sidebar | content.
        splitter = window.splitter
        assert isinstance(splitter, QSplitter)
        assert splitter.orientation() == Qt.Horizontal
        assert splitter.count() == 2
        assert splitter.widget(0) is window.sidebar
        assert splitter.widget(1) is window.content_container

        # Sidebar is a QListWidget bounded between 200 and 280 px (Req 1.2).
        assert isinstance(window.sidebar, QListWidget)
        assert window.sidebar.minimumWidth() == SIDEBAR_MIN_WIDTH
        assert window.sidebar.maximumWidth() == SIDEBAR_MAX_WIDTH
        assert SIDEBAR_MIN_WIDTH == 200
        assert SIDEBAR_MAX_WIDTH == 280

        # Content is a QStackedWidget wrapped in a container with ≥ 16 px
        # padding on every side (Req 1.2).
        assert isinstance(window.content_stack, QStackedWidget)
        margins = window.content_container.layout().contentsMargins()
        assert margins.left() >= CONTENT_PADDING
        assert margins.right() >= CONTENT_PADDING
        assert margins.top() >= CONTENT_PADDING
        assert margins.bottom() >= CONTENT_PADDING
        assert CONTENT_PADDING >= 16
    finally:
        window.deleteLater()


def test_main_window_proxies_slots_to_header(qapp):
    from server.app.views.main_window import (
        CONN_CONNECTED,
        CONN_ERROR,
        MainWindow,
    )

    window = MainWindow()
    try:
        window.set_operator("alice")
        window.set_server_time(datetime(2025, 1, 2, 3, 4, 5))
        window.set_database_status(CONN_CONNECTED)
        window.set_realtime_status(CONN_ERROR)

        assert window.header.operator_label.text() == "alice"
        assert window.header.server_time_label.text() == "2025-01-02 03:04:05"
        assert window.header.database_status == CONN_CONNECTED
        assert window.header.realtime_status == CONN_ERROR
    finally:
        window.deleteLater()


def test_main_window_sidebar_cannot_be_collapsed(qapp):
    from server.app.views.main_window import MainWindow

    window = MainWindow()
    try:
        # The sidebar must remain visible — collapsing it would violate the
        # 200 px lower bound from Req 1.2.
        assert window.splitter.isCollapsible(0) is False
    finally:
        window.deleteLater()
