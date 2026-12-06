"""Server Dashboard shell — task 12.2.

This module implements the dashboard shell mandated by Requirements 1.1,
1.2 and 1.6 of the Game Cafe System Revamp spec:

* :class:`MainWindow` — ``QMainWindow`` whose central widget is a
  ``QSplitter(sidebar | content)``.  The sidebar (a ``QListWidget``) is
  bounded between 200 and 280 px (Req 1.2); the content area is a
  ``QStackedWidget`` wrapped in a container with at least 16 px of padding
  on every side (Req 1.2).  A :class:`HeaderWidget` lives at the top of the
  window and shows the operator name, the current server time and one
  connectivity indicator each for ``Database`` and ``Realtime_Channel``
  (Req 1.6).
* :class:`HeaderWidget` — a thin ``QWidget`` exposing the four documented
  slots (``set_operator_name``, ``set_server_time``, ``set_database_status``
  and ``set_realtime_status``).  The server-time label is refreshed every
  second by an internal ``QTimer``.

The module is imported from ``server/app/views/__init__.py`` so the public
surface keeps the ``MainWindow`` symbol that the rest of the project (and
``run_server.py``) already references.  The legacy ``PageLogicMixin``-based
window has been preserved as :class:`LegacyDashboardWindow` for the old
Qt Designer flow that the migration plan retires in later tasks.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from PyQt5.QtCore import Qt, QTimer, pyqtSlot
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


# ---------------------------------------------------------------------------
# Constants — exported for tests so the bounds are checked symbolically.
# ---------------------------------------------------------------------------

#: Lower bound of the sidebar width in pixels (Req 1.2).
SIDEBAR_MIN_WIDTH: int = 200

#: Upper bound of the sidebar width in pixels (Req 1.2).
SIDEBAR_MAX_WIDTH: int = 280

#: Minimum content padding in pixels on every side (Req 1.2).
CONTENT_PADDING: int = 16

#: Connectivity states accepted by the header indicators (Req 1.6).
CONN_CONNECTED = "connected"
CONN_CONNECTING = "connecting"
CONN_DISCONNECTED = "disconnected"
CONN_ERROR = "error"

CONNECTIVITY_STATES = frozenset(
    {CONN_CONNECTED, CONN_CONNECTING, CONN_DISCONNECTED, CONN_ERROR}
)

# Mapping of connectivity state to a CSS colour for the dot label.
# Keeps the four status tokens in sync with ``theme.qss``.
_DOT_COLOURS = {
    CONN_CONNECTED: "#16A34A",      # token: in-use / healthy green
    CONN_CONNECTING: "#F59E0B",     # token: error / amber while pending
    CONN_DISCONNECTED: "#64748B",   # token: offline grey
    CONN_ERROR: "#DC2626",          # explicit red for hard failure
}


def _format_server_time(value: datetime) -> str:
    """Render a ``datetime`` in the ISO-like dashboard format ``YYYY-MM-DD HH:MM:SS``."""
    return value.strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------------------
# HeaderWidget
# ---------------------------------------------------------------------------


class HeaderWidget(QWidget):
    """Top header widget (Req 1.6).

    The header always renders four pieces of content:

    * An operator-name label (defaults to an empty string when no operator
      is bound yet).
    * A server-time label, refreshed every second by an internal
      ``QTimer``.  Callers may override the value via :meth:`set_server_time`
      to display a server-authoritative timestamp; the widget always shows
      *some* value.
    * Two coloured dot indicators — one for ``Database`` and one for
      ``Realtime_Channel`` — exposed via :meth:`set_database_status` and
      :meth:`set_realtime_status`.

    The dots are plain ``QLabel`` widgets; the colour is set through the
    label stylesheet so the parent stylesheet (``theme.qss``) can override
    it without subclassing.
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("dashboardHeader")

        # ---- labels ---------------------------------------------------
        self._operator_label = QLabel("", self)
        self._operator_label.setObjectName("operatorLabel")

        self._server_time_label = QLabel(_format_server_time(datetime.now()), self)
        self._server_time_label.setObjectName("serverTimeLabel")

        self._db_dot = QLabel(self)
        self._db_dot.setObjectName("dbStatusDot")
        self._db_text = QLabel("Database", self)
        self._db_text.setObjectName("dbStatusText")

        self._rt_dot = QLabel(self)
        self._rt_dot.setObjectName("realtimeStatusDot")
        self._rt_text = QLabel("Realtime_Channel", self)
        self._rt_text.setObjectName("realtimeStatusText")

        # Initialise both indicators to ``disconnected`` so the widget
        # never renders an undefined colour.
        self._db_status: str = CONN_DISCONNECTED
        self._rt_status: str = CONN_DISCONNECTED
        self._apply_dot_style(self._db_dot, self._db_status)
        self._apply_dot_style(self._rt_dot, self._rt_status)

        # ---- layout ---------------------------------------------------
        layout = QHBoxLayout(self)
        layout.setContentsMargins(CONTENT_PADDING, CONTENT_PADDING // 2,
                                  CONTENT_PADDING, CONTENT_PADDING // 2)
        layout.setSpacing(12)

        layout.addWidget(self._operator_label)
        layout.addStretch(1)
        layout.addWidget(self._server_time_label)
        layout.addStretch(1)
        layout.addWidget(self._db_dot)
        layout.addWidget(self._db_text)
        layout.addSpacing(8)
        layout.addWidget(self._rt_dot)
        layout.addWidget(self._rt_text)

        # ---- timer for the live server clock --------------------------
        self._timer = QTimer(self)
        self._timer.setInterval(1000)  # 1 s per Req 1.6 spirit
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ------------------------------------------------------------------
    # Public slots
    # ------------------------------------------------------------------

    @pyqtSlot(str)
    def set_operator_name(self, name: str) -> None:
        """Update the operator-name label.

        ``None`` is coerced to an empty string so the label always renders.
        """
        self._operator_label.setText("" if name is None else str(name))

    @pyqtSlot(datetime)
    def set_server_time(self, value: datetime) -> None:
        """Override the server-time label with a server-authoritative value."""
        if value is None:
            return
        self._server_time_label.setText(_format_server_time(value))

    @pyqtSlot(str)
    def set_database_status(self, state: str) -> None:
        """Update the Database connectivity indicator (Req 1.6)."""
        self._set_indicator(self._db_dot, "_db_status", state)

    @pyqtSlot(str)
    def set_realtime_status(self, state: str) -> None:
        """Update the Realtime_Channel connectivity indicator (Req 1.6)."""
        self._set_indicator(self._rt_dot, "_rt_status", state)

    # ------------------------------------------------------------------
    # Read accessors (used by tests and by ``MainWindow``)
    # ------------------------------------------------------------------

    @property
    def operator_label(self) -> QLabel:
        return self._operator_label

    @property
    def server_time_label(self) -> QLabel:
        return self._server_time_label

    @property
    def database_dot(self) -> QLabel:
        return self._db_dot

    @property
    def realtime_dot(self) -> QLabel:
        return self._rt_dot

    @property
    def database_status(self) -> str:
        return self._db_status

    @property
    def realtime_status(self) -> str:
        return self._rt_status

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _tick(self) -> None:
        """Refresh the server-time label every second."""
        self._server_time_label.setText(_format_server_time(datetime.now()))

    def _set_indicator(self, dot: QLabel, attr: str, state: str) -> None:
        if state not in CONNECTIVITY_STATES:
            raise ValueError(
                f"unknown connectivity state {state!r}; "
                f"expected one of {sorted(CONNECTIVITY_STATES)}"
            )
        setattr(self, attr, state)
        # Expose the state through a Qt dynamic property so external
        # stylesheets (``theme.qss``) can colour the dot without depending
        # on the inline CSS we set below.
        dot.setProperty("state", state)
        dot.style().unpolish(dot)
        dot.style().polish(dot)
        self._apply_dot_style(dot, state)

    @staticmethod
    def _apply_dot_style(dot: QLabel, state: str) -> None:
        colour = _DOT_COLOURS[state]
        dot.setText("●")
        dot.setStyleSheet(f"color: {colour}; font-size: 14px;")
        dot.setToolTip(state)


# ---------------------------------------------------------------------------
# MainWindow
# ---------------------------------------------------------------------------


class MainWindow(QMainWindow):
    """Server Dashboard shell (Req 1.1, 1.2, 1.6).

    The window is composed of three regions:

    * a :class:`HeaderWidget` at the top,
    * a sidebar implemented as a ``QListWidget`` bounded between
      ``SIDEBAR_MIN_WIDTH`` and ``SIDEBAR_MAX_WIDTH`` pixels (Req 1.2),
    * a content area implemented as a ``QStackedWidget`` whose container
      pads the page by at least ``CONTENT_PADDING`` pixels on each side
      (Req 1.2).

    The sidebar and content are children of a horizontal ``QSplitter`` so
    that the operator can resize the divider, but the sidebar's own
    minimum/maximum width caps keep the design within the documented
    range.
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("serverDashboardMainWindow")
        self.setWindowTitle("Game Cafe Manager — Server Dashboard")

        # --- header ----------------------------------------------------
        self._header = HeaderWidget(self)

        # --- sidebar ---------------------------------------------------
        self._sidebar = QListWidget(self)
        self._sidebar.setObjectName("dashboardSidebar")
        # Hard cap the sidebar between the documented bounds.  The QSplitter
        # honours these constraints so the divider cannot drift outside.
        self._sidebar.setMinimumWidth(SIDEBAR_MIN_WIDTH)
        self._sidebar.setMaximumWidth(SIDEBAR_MAX_WIDTH)

        # --- content area ---------------------------------------------
        self._content_container = QWidget(self)
        self._content_container.setObjectName("dashboardContent")
        content_layout = QVBoxLayout(self._content_container)
        content_layout.setContentsMargins(
            CONTENT_PADDING, CONTENT_PADDING, CONTENT_PADDING, CONTENT_PADDING
        )
        content_layout.setSpacing(CONTENT_PADDING)

        self._pages = QStackedWidget(self._content_container)
        self._pages.setObjectName("dashboardPages")
        content_layout.addWidget(self._pages)

        # --- splitter --------------------------------------------------
        self._splitter = QSplitter(Qt.Horizontal, self)
        self._splitter.setObjectName("dashboardSplitter")
        self._splitter.addWidget(self._sidebar)
        self._splitter.addWidget(self._content_container)
        self._splitter.setStretchFactor(0, 0)
        self._splitter.setStretchFactor(1, 1)
        # Initial divider position: the lower bound so users always see the
        # full sidebar but as much content as possible.
        self._splitter.setSizes([SIDEBAR_MIN_WIDTH, 1024])
        # Keep the sidebar handle from being collapsed to zero by accident.
        self._splitter.setCollapsible(0, False)

        # --- compose central widget -----------------------------------
        central = QWidget(self)
        central.setObjectName("dashboardCentral")
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._header)
        outer.addWidget(self._splitter, 1)

        self.setCentralWidget(central)

        # Reasonable default geometry covering the design's 1024–1920 px
        # supported window width range (Req 1.5 informs this lower bound).
        self.resize(1280, 800)

    # ------------------------------------------------------------------
    # Public slots — proxied to the header for convenience
    # ------------------------------------------------------------------

    @pyqtSlot(str)
    def set_operator(self, name: str) -> None:
        """Set the operator name shown in the header (Req 1.6)."""
        self._header.set_operator_name(name)

    @pyqtSlot(datetime)
    def set_server_time(self, value: datetime) -> None:
        """Set a server-authoritative timestamp on the header (Req 1.6)."""
        self._header.set_server_time(value)

    @pyqtSlot(str)
    def set_database_status(self, state: str) -> None:
        """Set the Database connectivity indicator (Req 1.6)."""
        self._header.set_database_status(state)

    @pyqtSlot(str)
    def set_realtime_status(self, state: str) -> None:
        """Set the Realtime_Channel connectivity indicator (Req 1.6)."""
        self._header.set_realtime_status(state)

    # ------------------------------------------------------------------
    # Read accessors
    # ------------------------------------------------------------------

    @property
    def header(self) -> HeaderWidget:
        return self._header

    @property
    def sidebar(self) -> QListWidget:
        return self._sidebar

    @property
    def content_stack(self) -> QStackedWidget:
        return self._pages

    @property
    def splitter(self) -> QSplitter:
        return self._splitter

    @property
    def content_container(self) -> QWidget:
        return self._content_container


__all__ = [
    "CONNECTIVITY_STATES",
    "CONN_CONNECTED",
    "CONN_CONNECTING",
    "CONN_DISCONNECTED",
    "CONN_ERROR",
    "CONTENT_PADDING",
    "HeaderWidget",
    "MainWindow",
    "SIDEBAR_MAX_WIDTH",
    "SIDEBAR_MIN_WIDTH",
]
