"""Server_Dashboard ``SessionsPage`` widget.

This module implements task 13.6 of the Game Cafe System Revamp spec.

The page lists every ``Active_Session`` (a row in ``PHIENCHOI`` whose
``TRANGTHAI = 'ĐANG CHƠI'``) with the three operator-facing fields
mandated by Requirement 3.3:

* elapsed time      — derived from ``THOIGIANBATDAU`` and the current
  server clock; never trusted from the client side.
* hourly rate       — the frozen ``PHIENCHOI.DONGIAGIO`` snapshot, so the
  number rendered here matches the value billed at session-end even when
  ``BANGGIA`` was edited mid-session (Req 9.4).
* accumulated cost  — the running total ``elapsed_hours * DONGIAGIO`` so
  the operator can see what the customer is on the hook for in real time.

The page refreshes on a fixed cadence via a :class:`QTimer` that ticks at
most every 5 seconds (``5000`` ms). The timer's slot calls
:meth:`SessionsPage.refresh`, which pulls a fresh list from the optional
``data_provider`` callable and forwards it to :meth:`set_sessions`. Tests
and the dashboard controller can also drive the page imperatively by
calling ``set_sessions`` directly without ever starting the timer.

The pure formatting helpers (:func:`format_elapsed`,
:func:`compute_accumulated_cost`, :func:`format_currency`) live at module
scope so they can be exercised by unit tests on environments without
``PyQt5`` installed.

Requirements: 3.3
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Callable, Iterable, List, Optional, Sequence


# ---------------------------------------------------------------------------
# Data contract — what the controller hands to ``set_sessions``.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SessionRow:
    """One row in the active-sessions table.

    Notes
    -----
    The dashboard controller is expected to denormalise ``MAPHIEN`` ↔
    ``MAYTRAM`` ↔ ``KHACHHANG`` into this struct before handing it to the
    view. Keeping the row purely presentational means the view never has
    to talk to repositories.
    """

    maphien: int
    mamay: int
    tenmay: str
    makhachhang: Optional[int]
    customer_name: Optional[str]
    thoigianbatdau: datetime
    dongiagio: Decimal


# ---------------------------------------------------------------------------
# Pure helpers (no Qt dependency) — covered by unit tests.
# ---------------------------------------------------------------------------

# Refresh cadence. Requirement 3.3 mandates "at least once every 5 seconds";
# ticking exactly every 5 s satisfies that bound while keeping load low.
DEFAULT_REFRESH_MS: int = 5000

# Column layout of the underlying ``QTableWidget``. Exposed at module scope
# so unit tests can assert the schema without instantiating Qt.
COLUMN_HEADERS: Sequence[str] = (
    "Máy",
    "Khách hàng",
    "Bắt đầu",
    "Thời gian chơi",
    "Đơn giá / giờ",
    "Tổng tiền",
)


def _ensure_aware(dt: datetime) -> datetime:
    """Return ``dt`` with tzinfo set; assume UTC for naive inputs.

    The dashboard mixes ``pyodbc`` ``datetime`` rows (naive UTC) with
    ``datetime.now(timezone.utc)`` callbacks (aware UTC). Promoting both
    sides to aware UTC before subtracting avoids the classic
    ``TypeError: can't subtract offset-naive and offset-aware datetimes``.
    """
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def format_elapsed(start: datetime, now: datetime) -> str:
    """Return a ``HH:MM:SS`` string for the elapsed window.

    Negative deltas (clock skew, mis-ordered timestamps) clamp to zero so
    the table never renders ``-00:01:23`` and the operator sees a sane
    value. The format always includes hours so the column width stays
    constant as sessions cross the 1-hour boundary.
    """
    delta = _ensure_aware(now) - _ensure_aware(start)
    total_seconds = max(0, int(delta.total_seconds()))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def compute_accumulated_cost(
    start: datetime, now: datetime, dongiagio: Decimal
) -> Decimal:
    """Return the running cost ``elapsed_hours * DONGIAGIO``.

    The result is rounded to whole đồng (the smallest unit the cafe
    actually charges) using banker-friendly half-up rounding, matching
    the convention used by ``Session_Manager.end`` when finalising
    ``HOADON.TONGTIEN``. Negative deltas clamp to zero just like
    :func:`format_elapsed`.
    """
    delta = _ensure_aware(now) - _ensure_aware(start)
    total_seconds = max(0, int(delta.total_seconds()))
    # Use Decimal throughout to avoid float drift on long sessions.
    elapsed_hours = Decimal(total_seconds) / Decimal(3600)
    rate = Decimal(dongiagio) if not isinstance(dongiagio, Decimal) else dongiagio
    raw = elapsed_hours * rate
    return raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def format_currency(value: Decimal) -> str:
    """Render a Vietnamese đồng amount with thousands separators."""
    try:
        return f"{int(Decimal(value)):,} đ"
    except (TypeError, ValueError, ArithmeticError):
        return "—"


def format_customer(customer_name: Optional[str]) -> str:
    """Render the customer column; em dash when no customer is bound."""
    if customer_name is None or not str(customer_name).strip():
        return "—"
    return str(customer_name).strip()


# ---------------------------------------------------------------------------
# Qt widget — imported lazily so unit tests can use the pure helpers above
# on environments without PyQt5 installed.
# ---------------------------------------------------------------------------

try:  # pragma: no cover - exercised by smoke tests.
    from PyQt5.QtCore import Qt, QTimer
    from PyQt5.QtWidgets import (
        QAbstractItemView,
        QHeaderView,
        QLabel,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

    _QT_AVAILABLE = True
except ImportError:  # pragma: no cover - fallback when PyQt5 is absent.
    _QT_AVAILABLE = False


if _QT_AVAILABLE:

    class SessionsPage(QWidget):
        """List active sessions, auto-refreshing at most every 5 seconds.

        Parameters
        ----------
        data_provider:
            Optional zero-arg callable that returns an iterable of
            :class:`SessionRow`. The page calls this from
            :meth:`refresh` so the dashboard controller can plug in the
            ``Session_Manager``/``PhienchoiRepo`` lookup of its choice.
            When ``None``, callers must populate the table imperatively
            via :meth:`set_sessions`.
        refresh_interval_ms:
            Timer interval; defaults to :data:`DEFAULT_REFRESH_MS`. Must
            be ``>= 1000`` to satisfy Requirement 3.3 ("at least once
            every 5 seconds" is an upper bound on staleness; sub-second
            polling would just hammer the database).
        clock:
            Zero-arg callable returning the current ``datetime`` (aware
            UTC). Injected so tests can freeze time. Defaults to
            ``lambda: datetime.now(timezone.utc)``.
        parent:
            Optional Qt parent widget.
        """

        OBJECT_NAME = "SessionsPage"

        def __init__(
            self,
            data_provider: Optional[Callable[[], Iterable[SessionRow]]] = None,
            *,
            refresh_interval_ms: int = DEFAULT_REFRESH_MS,
            clock: Optional[Callable[[], datetime]] = None,
            parent: Optional["QWidget"] = None,
        ) -> None:
            super().__init__(parent)
            self.setObjectName(self.OBJECT_NAME)

            if refresh_interval_ms < 1000:
                raise ValueError(
                    "refresh_interval_ms must be >= 1000 ms; "
                    f"got {refresh_interval_ms}"
                )

            self._data_provider = data_provider
            self._clock = clock or (lambda: datetime.now(timezone.utc))
            self._sessions: List[SessionRow] = []

            # --- Layout ---
            layout = QVBoxLayout(self)
            layout.setContentsMargins(16, 16, 16, 16)
            layout.setSpacing(8)

            self._title_label = QLabel("Phiên đang hoạt động", self)
            self._title_label.setObjectName("SessionsPageTitle")
            title_font = self._title_label.font()
            title_font.setBold(True)
            title_font.setPointSize(title_font.pointSize() + 2)
            self._title_label.setFont(title_font)
            layout.addWidget(self._title_label)

            self._summary_label = QLabel("", self)
            self._summary_label.setObjectName("SessionsPageSummary")
            layout.addWidget(self._summary_label)

            self._table = QTableWidget(self)
            self._table.setObjectName("SessionsPageTable")
            self._table.setColumnCount(len(COLUMN_HEADERS))
            self._table.setHorizontalHeaderLabels(list(COLUMN_HEADERS))
            self._table.verticalHeader().setVisible(False)
            self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self._table.setSelectionMode(QAbstractItemView.SingleSelection)
            self._table.setAlternatingRowColors(True)
            header = self._table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Stretch)
            layout.addWidget(self._table, stretch=1)

            # --- Auto-refresh timer ---
            # Owned by ``self`` so it is destroyed with the page; ``setSingleShot``
            # is left at ``False`` so it fires on every interval tick.
            self._timer = QTimer(self)
            self._timer.setInterval(refresh_interval_ms)
            self._timer.timeout.connect(self.refresh)

            # Render an empty state immediately so the dashboard never shows
            # an unpopulated grid before the first tick.
            self._render()

        # ------------------------------------------------------------------
        # Public API
        # ------------------------------------------------------------------

        @property
        def refresh_interval_ms(self) -> int:
            """The timer interval in milliseconds."""
            return self._timer.interval()

        @property
        def is_auto_refresh_running(self) -> bool:
            """``True`` when the auto-refresh timer is active."""
            return self._timer.isActive()

        @property
        def sessions(self) -> List[SessionRow]:
            """A copy of the rows currently being rendered."""
            return list(self._sessions)

        def start_auto_refresh(self) -> None:
            """Start the periodic refresh timer (idempotent)."""
            if not self._timer.isActive():
                self._timer.start()

        def stop_auto_refresh(self) -> None:
            """Stop the periodic refresh timer (idempotent)."""
            if self._timer.isActive():
                self._timer.stop()

        def set_sessions(self, sessions: Iterable[SessionRow]) -> None:
            """Replace the table contents with ``sessions``.

            Accepts any iterable so the caller can pass a generator from
            the repository layer without materialising it twice.
            """
            self._sessions = list(sessions)
            self._render()

        def refresh(self) -> None:
            """Pull a fresh list from ``data_provider`` and re-render.

            When no provider is configured, this re-renders the existing
            sessions so elapsed-time and accumulated-cost columns stay
            current with the wall clock — ``QTimer`` guarantees at most
            one tick per :attr:`refresh_interval_ms`.
            """
            if self._data_provider is not None:
                try:
                    rows = list(self._data_provider())
                except Exception:  # pragma: no cover - defensive
                    # The dashboard logs provider failures elsewhere; keep
                    # the previous snapshot so the table doesn't blank out
                    # on transient repository errors.
                    self._render()
                    return
                self._sessions = rows
            self._render()

        # ------------------------------------------------------------------
        # Rendering
        # ------------------------------------------------------------------

        def _render(self) -> None:
            now = self._clock()
            self._table.setRowCount(len(self._sessions))

            for row_index, session in enumerate(self._sessions):
                elapsed_text = format_elapsed(session.thoigianbatdau, now)
                cost_text = format_currency(
                    compute_accumulated_cost(
                        session.thoigianbatdau, now, session.dongiagio
                    )
                )
                rate_text = format_currency(session.dongiagio)
                start_text = _ensure_aware(session.thoigianbatdau).strftime(
                    "%Y-%m-%d %H:%M:%S"
                )

                values = (
                    session.tenmay,
                    format_customer(session.customer_name),
                    start_text,
                    elapsed_text,
                    rate_text,
                    cost_text,
                )
                for col_index, value in enumerate(values):
                    item = QTableWidgetItem(str(value))
                    # Numeric-feeling columns right-align so totals line up.
                    if col_index >= 3:
                        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    self._table.setItem(row_index, col_index, item)

            self._summary_label.setText(
                f"Đang hiển thị {len(self._sessions)} phiên"
            )

else:  # pragma: no cover - exercised when PyQt5 is unavailable.

    class SessionsPage:  # type: ignore[no-redef]
        """Stub raised when :mod:`PyQt5` is missing."""

        def __init__(self, *args, **kwargs) -> None:
            raise ImportError(
                "SessionsPage requires PyQt5 to be installed. "
                "Install the server requirements (`pip install -r "
                "server/requirements.txt`) before instantiating the widget."
            )


__all__ = [
    "SessionsPage",
    "SessionRow",
    "COLUMN_HEADERS",
    "DEFAULT_REFRESH_MS",
    "format_elapsed",
    "compute_accumulated_cost",
    "format_currency",
    "format_customer",
]
