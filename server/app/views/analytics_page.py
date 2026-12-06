"""Analytics dashboard page — task 14.5.

This module implements the :class:`AnalyticsPage` widget mandated by
Requirements 11.7, 11.8 and 11.9 of the Game Cafe System Revamp spec.
The page renders the six numeric panels produced by
:class:`server.app.services.analytics_engine.AnalyticsEngine` plus the
optional AI summary:

* **top items** — ``QTableWidget`` of ``(MADICHVU, TENDICHVU, qty,
  revenue)`` rows;
* **services per customer** — ``QTableWidget`` of ``(LOAIDICHVU, qty)``
  rows;
* **hour-of-day histogram** — ``QTableWidget`` of 24 ``(hour, count)``
  rows (always 24, including zero buckets);
* **top machines** — ``QTableWidget`` of ``(MAMAY, TENMAY, minutes)``
  rows;
* **revenue forecast** — ``QTableWidget`` of 7 ``(day, amount)`` rows;
* **top depositors** — ``QTableWidget`` of ``(MAKHACHHANG, HOTEN,
  total)`` rows;
* **AI summary** — a ``QLabel`` showing the natural-language summary or
  the literal string ``AI summary unavailable`` whenever the engine
  returns ``None`` because the OpenAI call failed (Req 11.9).  The
  numeric panels stay rendered regardless of the AI summary state.

The Qt widget is loaded lazily so the pure ``format_*`` helpers remain
importable in headless environments without ``PyQt5`` installed,
mirroring the convention used by ``revenue_page.py`` and
``services_page.py``.

Requirements: 11.7, 11.8, 11.9
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import (
    Any,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

#: Fallback string shown when ``ai_summary`` returns ``None`` due to a
#: failure (Req 11.9).
AI_UNAVAILABLE_TEXT = "AI summary unavailable"

#: Number of hour-of-day buckets accepted by :meth:`AnalyticsPage
#: .set_session_starts_by_hour` — must match
#: :data:`server.app.services.analytics_engine.HOUR_BINS`.
HOUR_BINS = 24

#: Number of forecast points accepted by :meth:`AnalyticsPage
#: .set_revenue_forecast` — must match
#: :data:`server.app.services.analytics_engine.FORECAST_HORIZON_DAYS`.
FORECAST_HORIZON_DAYS = 7


# ---------------------------------------------------------------------------
# Pure helpers (no Qt dependency)
# ---------------------------------------------------------------------------


def _resolve(row: Any, *names: str) -> Any:
    """Return the first attribute / mapping entry found in ``row``.

    Mirrors the helper used by ``revenue_page`` so the page accepts both
    dataclass-shaped objects (returned by ``AnalyticsEngine``) and
    plain ``Mapping`` instances (e.g. dict fixtures used by tests).
    """
    if row is None:
        return None
    if isinstance(row, Mapping):
        for name in names:
            if name in row and row[name] is not None:
                return row[name]
        return None
    for name in names:
        if hasattr(row, name):
            value = getattr(row, name)
            if value is not None:
                return value
    return None


def _coerce_decimal(value: Any) -> Decimal:
    """Coerce numeric values to :class:`Decimal` for display."""
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, str)):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(str(value))
    raise TypeError(
        f"unsupported numeric type {type(value).__name__}; "
        f"expected Decimal, int, float, str or None"
    )


def format_amount_vnd(value: Any) -> str:
    """Render a ``Decimal``-compatible amount as ``"<n> đ"``.

    The helper is intentionally tolerant of the various shapes returned
    by ``pyodbc`` (``int``, ``float``, ``Decimal``, ``str``) so the page
    can render whatever the analytics engine produces without extra
    coercion at the call site.
    """
    try:
        amount = _coerce_decimal(value)
    except (TypeError, ValueError):
        return "—"
    return f"{int(round(amount)):,} đ"


def format_minutes(value: Any) -> str:
    """Render a minute count as ``"<n> min"``.

    ``None`` and unparseable values render as the em-dash placeholder so
    a single bad row does not break the rest of the table.
    """
    if value is None:
        return "—"
    try:
        return f"{int(value):,} min"
    except (TypeError, ValueError):
        return "—"


def format_quantity(value: Any) -> str:
    """Render an integer quantity with thousands separators."""
    if value is None:
        return "0"
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "0"


def format_hour_label(hour: int) -> str:
    """Render an hour-of-day bucket index as ``"HH:00"``."""
    try:
        h = int(hour)
    except (TypeError, ValueError):
        return "—"
    if 0 <= h < HOUR_BINS:
        return f"{h:02d}:00"
    return "—"


def format_forecast_day_label(index: int) -> str:
    """Render a forecast day index as ``"D+1"`` … ``"D+7"``."""
    try:
        i = int(index)
    except (TypeError, ValueError):
        return "—"
    return f"D+{i + 1}"


def normalise_hour_histogram(values: Sequence[Any]) -> List[int]:
    """Return exactly 24 non-negative integers from ``values``.

    Inputs shorter than 24 are right-padded with zeros; longer inputs
    are truncated.  Negative or unparseable entries become zero so the
    rendered table never displays nonsense.  This mirrors the contract
    promised by :meth:`AnalyticsEngine.session_starts_by_hour` and
    keeps the widget defensive against malformed snapshots.
    """
    out: List[int] = []
    for entry in list(values)[:HOUR_BINS]:
        try:
            count = int(entry)
        except (TypeError, ValueError):
            count = 0
        if count < 0:
            count = 0
        out.append(count)
    while len(out) < HOUR_BINS:
        out.append(0)
    return out


def normalise_forecast(values: Sequence[Any]) -> List[Decimal]:
    """Return exactly 7 ``Decimal`` entries from ``values``.

    Inputs shorter than 7 are right-padded with ``Decimal('0')``;
    longer inputs are truncated.  Unparseable entries become zero.
    """
    out: List[Decimal] = []
    for entry in list(values)[:FORECAST_HORIZON_DAYS]:
        try:
            out.append(_coerce_decimal(entry))
        except (TypeError, ValueError):
            out.append(Decimal("0"))
    while len(out) < FORECAST_HORIZON_DAYS:
        out.append(Decimal("0"))
    return out


# ---------------------------------------------------------------------------
# Row extractors — one per panel.  Each returns a ``Tuple`` of strings so
# the Qt widget can populate ``QTableWidgetItem`` cells trivially and the
# unit tests can assert on plain values without booting Qt.
# ---------------------------------------------------------------------------


def format_top_item_row(row: Any) -> Tuple[str, str, str, str]:
    """Return ``(MADICHVU, TENDICHVU, qty, revenue)`` for one row."""
    madichvu = _resolve(row, "madichvu", "MADICHVU")
    tendichvu = _resolve(row, "tendichvu", "TENDICHVU")
    quantity = _resolve(row, "total_quantity", "TOTAL_QUANTITY", "soluong")
    revenue = _resolve(row, "total_revenue", "TOTAL_REVENUE", "thanhtien")
    return (
        "" if madichvu is None else str(madichvu),
        "" if tendichvu is None else str(tendichvu),
        format_quantity(quantity),
        format_amount_vnd(revenue),
    )


def format_service_per_customer_row(row: Any) -> Tuple[str, str]:
    """Return ``(LOAIDICHVU, qty)`` for one services-per-customer row."""
    loaidichvu = _resolve(row, "loaidichvu", "LOAIDICHVU")
    quantity = _resolve(row, "total_quantity", "TOTAL_QUANTITY", "soluong")
    return (
        "" if loaidichvu is None else str(loaidichvu),
        format_quantity(quantity),
    )


def format_top_machine_row(row: Any) -> Tuple[str, str, str]:
    """Return ``(MAMAY, TENMAY, minutes)`` for one top-machines row."""
    mamay = _resolve(row, "mamay", "MAMAY")
    tenmay = _resolve(row, "tenmay", "TENMAY")
    minutes = _resolve(row, "total_minutes", "TOTAL_MINUTES")
    return (
        "" if mamay is None else str(mamay),
        "" if tenmay is None else str(tenmay),
        format_minutes(minutes),
    )


def format_top_depositor_row(row: Any) -> Tuple[str, str, str]:
    """Return ``(MAKHACHHANG, HOTEN, total)`` for one depositor row."""
    makhachhang = _resolve(row, "makhachhang", "MAKHACHHANG")
    hoten = _resolve(row, "hoten", "HOTEN")
    total = _resolve(row, "total_amount", "TOTAL_AMOUNT", "amount")
    return (
        "" if makhachhang is None else str(makhachhang),
        "" if hoten is None else str(hoten),
        format_amount_vnd(total),
    )


# ---------------------------------------------------------------------------
# Qt widget — imported lazily so headless environments can still consume
# the pure helpers above.
# ---------------------------------------------------------------------------

try:  # pragma: no cover - import guard, exercised by smoke tests.
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import (
        QAbstractItemView,
        QGridLayout,
        QHeaderView,
        QLabel,
        QSizePolicy,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

    _QT_AVAILABLE = True
except ImportError:  # pragma: no cover - environments without PyQt5.
    _QT_AVAILABLE = False


if _QT_AVAILABLE:

    def _make_item(text: str) -> "QTableWidgetItem":
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        return item

    def _configure_table(table: "QTableWidget") -> None:
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setAlternatingRowColors(True)
        header = table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.ResizeToContents)

    class AnalyticsPage(QWidget):
        """Operator-facing Analytics page.

        The widget is *passive*: callers (typically the dashboard
        controller) inject snapshots produced by
        :class:`server.app.services.analytics_engine.AnalyticsEngine`
        through the seven ``set_*`` methods.  No database access happens
        inside this class.

        The six numeric panels are arranged in a 3-column grid:

        +---------------------+---------------------+---------------------+
        | Top items           | Services / customer | Hour histogram      |
        +---------------------+---------------------+---------------------+
        | Top machines        | Revenue forecast    | Top depositors      |
        +---------------------+---------------------+---------------------+

        The AI summary panel sits below the grid and spans the full
        width.  Per Req 11.9, the numeric panels remain populated even
        when the AI summary panel falls back to its
        ``AI summary unavailable`` placeholder.
        """

        OBJECT_NAME = "AnalyticsPage"

        def __init__(self, parent: Optional["QWidget"] = None) -> None:
            super().__init__(parent)
            self.setObjectName(self.OBJECT_NAME)

            # ---- Top items ----------------------------------------------
            self._top_items_label = QLabel("Top items", self)
            self._top_items_label.setObjectName("analyticsTopItemsHeader")
            self._top_items_table = QTableWidget(0, 4, self)
            self._top_items_table.setObjectName("analyticsTopItemsTable")
            self._top_items_table.setHorizontalHeaderLabels(
                ["MADICHVU", "TENDICHVU", "Quantity", "Revenue"]
            )
            _configure_table(self._top_items_table)

            # ---- Services per customer ----------------------------------
            self._services_label = QLabel("Services per customer", self)
            self._services_label.setObjectName(
                "analyticsServicesPerCustomerHeader"
            )
            self._services_table = QTableWidget(0, 2, self)
            self._services_table.setObjectName(
                "analyticsServicesPerCustomerTable"
            )
            self._services_table.setHorizontalHeaderLabels(
                ["LOAIDICHVU", "Quantity"]
            )
            _configure_table(self._services_table)

            # ---- Hour histogram -----------------------------------------
            self._hour_label = QLabel("Hour-of-day histogram", self)
            self._hour_label.setObjectName("analyticsHourHistogramHeader")
            self._hour_table = QTableWidget(HOUR_BINS, 2, self)
            self._hour_table.setObjectName("analyticsHourHistogramTable")
            self._hour_table.setHorizontalHeaderLabels(["Hour", "Sessions"])
            _configure_table(self._hour_table)

            # ---- Top machines -------------------------------------------
            self._top_machines_label = QLabel("Top machines", self)
            self._top_machines_label.setObjectName(
                "analyticsTopMachinesHeader"
            )
            self._top_machines_table = QTableWidget(0, 3, self)
            self._top_machines_table.setObjectName(
                "analyticsTopMachinesTable"
            )
            self._top_machines_table.setHorizontalHeaderLabels(
                ["MAMAY", "TENMAY", "Minutes"]
            )
            _configure_table(self._top_machines_table)

            # ---- Revenue forecast ---------------------------------------
            self._forecast_label = QLabel("Revenue forecast (SMA-30)", self)
            self._forecast_label.setObjectName("analyticsRevenueForecastHeader")
            self._forecast_table = QTableWidget(
                FORECAST_HORIZON_DAYS, 2, self
            )
            self._forecast_table.setObjectName("analyticsRevenueForecastTable")
            self._forecast_table.setHorizontalHeaderLabels(["Day", "Amount"])
            _configure_table(self._forecast_table)

            # ---- Top depositors -----------------------------------------
            self._top_depositors_label = QLabel("Top depositors", self)
            self._top_depositors_label.setObjectName(
                "analyticsTopDepositorsHeader"
            )
            self._top_depositors_table = QTableWidget(0, 3, self)
            self._top_depositors_table.setObjectName(
                "analyticsTopDepositorsTable"
            )
            self._top_depositors_table.setHorizontalHeaderLabels(
                ["MAKHACHHANG", "HOTEN", "Total"]
            )
            _configure_table(self._top_depositors_table)

            # ---- AI summary ---------------------------------------------
            self._ai_summary_header = QLabel("AI summary", self)
            self._ai_summary_header.setObjectName("analyticsAiSummaryHeader")
            self._ai_summary_label = QLabel(AI_UNAVAILABLE_TEXT, self)
            self._ai_summary_label.setObjectName("analyticsAiSummaryLabel")
            self._ai_summary_label.setWordWrap(True)
            self._ai_summary_label.setSizePolicy(
                QSizePolicy.Expanding, QSizePolicy.Preferred
            )
            self._ai_summary_label.setTextInteractionFlags(
                Qt.TextSelectableByMouse
            )

            # ---- Compose the layout -------------------------------------
            grid = QGridLayout()
            grid.setSpacing(8)
            grid.addWidget(self._top_items_label, 0, 0)
            grid.addWidget(self._services_label, 0, 1)
            grid.addWidget(self._hour_label, 0, 2)
            grid.addWidget(self._top_items_table, 1, 0)
            grid.addWidget(self._services_table, 1, 1)
            grid.addWidget(self._hour_table, 1, 2)
            grid.addWidget(self._top_machines_label, 2, 0)
            grid.addWidget(self._forecast_label, 2, 1)
            grid.addWidget(self._top_depositors_label, 2, 2)
            grid.addWidget(self._top_machines_table, 3, 0)
            grid.addWidget(self._forecast_table, 3, 1)
            grid.addWidget(self._top_depositors_table, 3, 2)

            outer = QVBoxLayout(self)
            outer.setContentsMargins(0, 0, 0, 0)
            outer.setSpacing(8)
            outer.addLayout(grid, 1)
            outer.addWidget(self._ai_summary_header)
            outer.addWidget(self._ai_summary_label)

            # ---- State --------------------------------------------------
            # Initialise empty so the panels render valid zero-state cells
            # immediately on construction.
            self.set_session_starts_by_hour([0] * HOUR_BINS)
            self.set_revenue_forecast([Decimal("0")] * FORECAST_HORIZON_DAYS)
            self.set_ai_summary(None)

        # --------------------------------------------------------------
        # Public setters — one per analytics panel.
        # --------------------------------------------------------------

        def set_top_items(self, rows: Iterable[Any]) -> None:
            """Populate the *top items* table from ``ItemStat`` rows."""
            data = list(rows)
            self._top_items_table.setRowCount(len(data))
            for r, row in enumerate(data):
                cells = format_top_item_row(row)
                for c, text in enumerate(cells):
                    self._top_items_table.setItem(r, c, _make_item(text))

        def set_services_per_customer(self, rows: Iterable[Any]) -> None:
            """Populate the *services per customer* table."""
            data = list(rows)
            self._services_table.setRowCount(len(data))
            for r, row in enumerate(data):
                cells = format_service_per_customer_row(row)
                for c, text in enumerate(cells):
                    self._services_table.setItem(r, c, _make_item(text))

        def set_session_starts_by_hour(self, values: Sequence[Any]) -> None:
            """Populate the 24-bin hour-of-day histogram.

            The widget always renders exactly 24 rows regardless of the
            input length so the table is visually aligned with the
            engine's contract.
            """
            buckets = normalise_hour_histogram(values)
            self._hour_table.setRowCount(HOUR_BINS)
            for r, count in enumerate(buckets):
                self._hour_table.setItem(r, 0, _make_item(format_hour_label(r)))
                self._hour_table.setItem(
                    r, 1, _make_item(format_quantity(count))
                )

        def set_top_machines(self, rows: Iterable[Any]) -> None:
            """Populate the *top machines* table from ``MachineStat`` rows."""
            data = list(rows)
            self._top_machines_table.setRowCount(len(data))
            for r, row in enumerate(data):
                cells = format_top_machine_row(row)
                for c, text in enumerate(cells):
                    self._top_machines_table.setItem(r, c, _make_item(text))

        def set_revenue_forecast(self, values: Sequence[Any]) -> None:
            """Populate the 7-row revenue-forecast table."""
            entries = normalise_forecast(values)
            self._forecast_table.setRowCount(FORECAST_HORIZON_DAYS)
            for r, amount in enumerate(entries):
                self._forecast_table.setItem(
                    r, 0, _make_item(format_forecast_day_label(r))
                )
                self._forecast_table.setItem(
                    r, 1, _make_item(format_amount_vnd(amount))
                )

        def set_top_depositors(self, rows: Iterable[Any]) -> None:
            """Populate the *top depositors* table from ``DepositStat`` rows."""
            data = list(rows)
            self._top_depositors_table.setRowCount(len(data))
            for r, row in enumerate(data):
                cells = format_top_depositor_row(row)
                for c, text in enumerate(cells):
                    self._top_depositors_table.setItem(r, c, _make_item(text))

        def set_ai_summary(self, text: Optional[str]) -> None:
            """Render the AI summary text or its unavailable placeholder.

            ``None`` (the value returned by ``AnalyticsEngine.ai_summary``
            when the OpenAI call fails or is disabled) and the empty /
            whitespace-only string both fall back to
            :data:`AI_UNAVAILABLE_TEXT` (Req 11.9).  The numeric panels
            populated by the other ``set_*`` methods are not touched, so
            a fallback summary never blanks the dashboard.
            """
            if text is None:
                self._ai_summary_label.setText(AI_UNAVAILABLE_TEXT)
                return
            stripped = str(text).strip()
            if not stripped:
                self._ai_summary_label.setText(AI_UNAVAILABLE_TEXT)
                return
            self._ai_summary_label.setText(stripped)

        # --------------------------------------------------------------
        # Read accessors used by tests.
        # --------------------------------------------------------------

        @property
        def top_items_table(self) -> "QTableWidget":
            return self._top_items_table

        @property
        def services_table(self) -> "QTableWidget":
            return self._services_table

        @property
        def hour_table(self) -> "QTableWidget":
            return self._hour_table

        @property
        def top_machines_table(self) -> "QTableWidget":
            return self._top_machines_table

        @property
        def forecast_table(self) -> "QTableWidget":
            return self._forecast_table

        @property
        def top_depositors_table(self) -> "QTableWidget":
            return self._top_depositors_table

        @property
        def ai_summary_label(self) -> "QLabel":
            return self._ai_summary_label


else:  # pragma: no cover - environments without PyQt5.

    class AnalyticsPage:  # type: ignore[no-redef]
        """Stub raised when :mod:`PyQt5` is missing.

        The pure ``format_*`` helpers remain importable from this module
        without PyQt5; instantiating the widget itself requires the full
        server runtime.
        """

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            raise ImportError(
                "AnalyticsPage requires PyQt5 to be installed. "
                "Install the server requirements (`pip install -r "
                "server/requirements.txt`) before instantiating the widget."
            )


__all__ = [
    "AI_UNAVAILABLE_TEXT",
    "AnalyticsPage",
    "FORECAST_HORIZON_DAYS",
    "HOUR_BINS",
    "format_amount_vnd",
    "format_forecast_day_label",
    "format_hour_label",
    "format_minutes",
    "format_quantity",
    "format_service_per_customer_row",
    "format_top_depositor_row",
    "format_top_item_row",
    "format_top_machine_row",
    "normalise_forecast",
    "normalise_hour_histogram",
]
