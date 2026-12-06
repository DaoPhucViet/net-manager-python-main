"""Revenue page for the Server_Dashboard — task 13.7.

This module implements the dashboard's *Revenue* page mandated by
Requirement 3.4 of the Game Cafe System Revamp spec:

    THE Server_Dashboard SHALL provide a Revenue page that displays daily
    and monthly revenue totals computed from HOADON over an
    operator-selected date range.

The page is composed of two parts:

* A pair of pure helper functions, :func:`daily_total` and
  :func:`monthly_total`, that aggregate a list of invoices into the
  numeric totals defined by Property 33 of the design document.  They
  carry no Qt dependency so they can be exercised by unit tests and
  property-based tests without booting a ``QApplication``.
* The :class:`RevenuePage` ``QWidget`` which lets the operator pick a
  ``(from, to)`` date range with two ``QDateEdit`` widgets and renders the
  resulting daily total plus the monthly breakdown in two
  ``QTableWidget`` instances.

The Qt widget code is imported lazily so the helper functions remain
importable in headless environments (e.g. CI nodes without PyQt5).

Requirements: 3.4
"""
from __future__ import annotations

from collections import OrderedDict
from datetime import date, datetime
from decimal import Decimal
from typing import (
    Any,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Tuple,
    Union,
)


# ---------------------------------------------------------------------------
# Pure helpers (no Qt dependency)
# ---------------------------------------------------------------------------

# Type alias for an invoice-shaped object accepted by the helpers.  We
# accept either a dataclass-like object exposing the documented attributes
# or a plain ``Mapping`` (as returned by ``pyodbc.Row`` adapters or test
# fixtures).
InvoiceLike = Any

#: Type alias for the (year, month) key used by :func:`monthly_total`.
MonthKey = Tuple[int, int]


def _resolve_field(invoice: InvoiceLike, *names: str) -> Any:
    """Return the first attribute or mapping entry found in ``invoice``.

    The helpers accept any of the following shapes for an invoice:

    * a frozen dataclass with lower-cased attributes (e.g. the
      :class:`server.app.repositories.hoadon_repo.Hoadon` record returned
      by the repository layer);
    * a ``Mapping`` keyed by upper-case SQL column names (e.g. ``NGAYLAP``,
      ``TONGTIEN``) as produced by raw ``pyodbc`` queries or test
      fixtures.

    The function tries every name in ``names`` in order and returns the
    first non-``None`` value found.  ``KeyError`` / ``AttributeError`` are
    swallowed so callers can pass the same set of candidate names without
    having to know which shape they actually received.
    """
    if isinstance(invoice, Mapping):
        for name in names:
            if name in invoice and invoice[name] is not None:
                return invoice[name]
        return None
    for name in names:
        if hasattr(invoice, name):
            value = getattr(invoice, name)
            if value is not None:
                return value
    return None


def _coerce_date(value: Union[date, datetime, str, None]) -> Optional[date]:
    """Coerce an invoice ``ngaylap`` value to a :class:`datetime.date`.

    ``datetime`` instances are reduced to their ``date()`` part so that
    range comparisons are inclusive day-aligned.  ``None`` returns
    ``None`` so the caller can decide whether to skip the invoice.
    Strings are parsed as ISO-8601 dates / datetimes; any other type is
    rejected with :class:`TypeError` to surface mis-shaped fixtures
    quickly.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        # Accept both "YYYY-MM-DD" and ISO datetime strings.
        try:
            return datetime.fromisoformat(value).date()
        except ValueError as exc:  # pragma: no cover - exercised by tests.
            raise ValueError(
                f"cannot parse {value!r} as an ISO-8601 date or datetime"
            ) from exc
    raise TypeError(
        f"unsupported NGAYLAP type {type(value).__name__}; "
        f"expected date, datetime, or ISO-8601 string"
    )


def _coerce_amount(value: Any) -> Decimal:
    """Coerce an invoice ``tongtien`` value to :class:`decimal.Decimal`.

    Using ``Decimal`` everywhere keeps the aggregations exact regardless
    of whether the database returned a ``decimal.Decimal``, an ``int`` or
    a ``float``.  ``None`` is treated as zero so missing line items do not
    poison the running total.
    """
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, str)):
        return Decimal(value)
    if isinstance(value, float):
        # ``str(value)`` avoids importing the lossy float bits into the
        # Decimal — sufficient for invoice amounts which never need more
        # than 2 fractional digits.
        return Decimal(str(value))
    raise TypeError(
        f"unsupported TONGTIEN type {type(value).__name__}; "
        f"expected Decimal, int, float, str or None"
    )


def _iter_in_range(
    invoices: Iterable[InvoiceLike],
    frm: date,
    to: date,
) -> Iterable[Tuple[date, Decimal]]:
    """Yield ``(invoice_date, amount)`` for invoices that fall in ``[frm, to]``.

    The range is **inclusive** on both ends, matching the wording of
    Requirement 3.4 (``NGAYLAP ∈ [from, to]``).  Invoices missing either
    field are silently skipped so partially-populated test fixtures don't
    crash the helper.
    """
    if frm > to:
        # An empty range yields no rows. Returning early keeps the
        # behaviour symmetric with the SQL ``WHERE NGAYLAP BETWEEN ?
        # AND ?`` predicate which would also return zero rows.
        return
    for invoice in invoices:
        raw_date = _resolve_field(invoice, "ngaylap", "NGAYLAP")
        raw_amount = _resolve_field(
            invoice,
            "tongtien",
            "TONGTIEN",
            "tongthanhtoan",
            "TONGTHANHTOAN",
        )
        invoice_date = _coerce_date(raw_date)
        if invoice_date is None:
            continue
        if invoice_date < frm or invoice_date > to:
            continue
        yield invoice_date, _coerce_amount(raw_amount)


def daily_total(
    invoices: Iterable[InvoiceLike],
    frm: date,
    to: date,
) -> Decimal:
    """Return the sum of ``HOADON.TONGTIEN`` for invoices in ``[frm, to]``.

    Parameters
    ----------
    invoices:
        Iterable of invoice-shaped objects.  Each item must expose either
        ``ngaylap`` / ``tongtien`` attributes or ``NGAYLAP`` / ``TONGTIEN``
        mapping keys.
    frm, to:
        Inclusive bounds of the date range.  ``frm > to`` yields ``0``.

    Returns
    -------
    decimal.Decimal
        The total revenue, exact to the precision of the input values.
        The empty case returns ``Decimal('0')`` rather than ``0`` so the
        return type is stable.

    Notes
    -----
    The helper is a pure function: same input → same output, no side
    effects.  It is therefore safe to call it from property tests with
    arbitrary generated invoice lists (Property 33).
    """
    total = Decimal("0")
    for _invoice_date, amount in _iter_in_range(invoices, frm, to):
        total += amount
    return total


def monthly_total(
    invoices: Iterable[InvoiceLike],
    frm: date,
    to: date,
) -> "OrderedDict[MonthKey, Decimal]":
    """Group invoices by ``(year, month)`` and sum their ``TONGTIEN``.

    Parameters
    ----------
    invoices:
        Iterable of invoice-shaped objects (see :func:`daily_total`).
    frm, to:
        Inclusive bounds of the date range; invoices outside the range
        are skipped before grouping.

    Returns
    -------
    OrderedDict[(year, month), Decimal]
        A dictionary mapping ``(year, month)`` tuples to their aggregated
        revenue.  Months with no invoices are omitted.  The dictionary is
        ordered by ``(year, month)`` ascending so callers can render rows
        in chronological order without re-sorting.

    Notes
    -----
    The total reported by :func:`daily_total` for the same ``[frm, to]``
    range equals ``sum(monthly_total(...).values())`` — this is the core
    invariant of Property 33.
    """
    # Use an ordered dict so chronological order is preserved deterministically.
    buckets: "OrderedDict[MonthKey, Decimal]" = OrderedDict()
    for invoice_date, amount in _iter_in_range(invoices, frm, to):
        key: MonthKey = (invoice_date.year, invoice_date.month)
        buckets[key] = buckets.get(key, Decimal("0")) + amount
    # Re-sort ascending; ``buckets`` is already insertion-ordered which is
    # *iteration order over invoices*, not chronological order.
    return OrderedDict(sorted(buckets.items(), key=lambda kv: kv[0]))


def format_amount_vnd(value: Decimal) -> str:
    """Render a Decimal amount in Vietnamese ``đ`` form for display."""
    try:
        return f"{int(round(Decimal(value))):,} đ"
    except (TypeError, ValueError):  # pragma: no cover - defensive only.
        return "—"


# ---------------------------------------------------------------------------
# Qt widget — imported lazily so unit tests can import this module without
# requiring PyQt5 to be installed.
# ---------------------------------------------------------------------------

try:  # pragma: no cover - import guard, exercised by smoke tests.
    from PyQt5.QtCore import QDate, Qt, pyqtSignal, pyqtSlot
    from PyQt5.QtWidgets import (
        QAbstractItemView,
        QDateEdit,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QPushButton,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

    _QT_AVAILABLE = True
except ImportError:  # pragma: no cover - environments without PyQt5.
    _QT_AVAILABLE = False


if _QT_AVAILABLE:

    def _qdate_to_pydate(value: "QDate") -> date:
        """Convert a ``QDate`` to a :class:`datetime.date`."""
        return date(value.year(), value.month(), value.day())

    class RevenuePage(QWidget):
        """Operator-facing Revenue page.

        Two ``QDateEdit`` widgets define the inclusive date range, a
        single ``Refresh`` button triggers a re-render, and two
        ``QTableWidget`` widgets show:

        * a one-row *daily* table with the aggregate total over
          ``[from, to]``;
        * a multi-row *monthly* table with one row per ``(year, month)``
          bucket whose entries fall inside the range.

        The page is intentionally *passive* — it does not pull data from
        the database itself.  Callers (typically the dashboard
        controller) inject a list of invoices via :meth:`set_invoices`,
        and the page re-runs the helpers whenever the operator changes
        the range or presses *Refresh*.

        Signals
        -------
        rangeChanged(date, date)
            Emitted whenever ``from`` or ``to`` changes.  Controllers
            listening on this signal can fetch a fresh invoice list from
            the repository and call :meth:`set_invoices`.
        """

        OBJECT_NAME = "RevenuePage"

        # Signal payload is two ``date`` objects: (frm, to).
        rangeChanged = pyqtSignal(object, object)

        def __init__(self, parent: Optional[QWidget] = None) -> None:
            super().__init__(parent)
            self.setObjectName(self.OBJECT_NAME)

            # Default range: the current calendar month.
            today = date.today()
            default_from = today.replace(day=1)
            default_to = today

            # ------ filter row -------------------------------------------------
            self._from_edit = QDateEdit(self)
            self._from_edit.setObjectName("revenueFromDate")
            self._from_edit.setCalendarPopup(True)
            self._from_edit.setDisplayFormat("yyyy-MM-dd")
            self._from_edit.setDate(QDate(default_from.year, default_from.month, default_from.day))

            self._to_edit = QDateEdit(self)
            self._to_edit.setObjectName("revenueToDate")
            self._to_edit.setCalendarPopup(True)
            self._to_edit.setDisplayFormat("yyyy-MM-dd")
            self._to_edit.setDate(QDate(default_to.year, default_to.month, default_to.day))

            self._refresh_button = QPushButton("Refresh", self)
            self._refresh_button.setObjectName("revenueRefreshButton")

            filter_row = QHBoxLayout()
            filter_row.setSpacing(8)
            filter_row.addWidget(QLabel("From:", self))
            filter_row.addWidget(self._from_edit)
            filter_row.addSpacing(8)
            filter_row.addWidget(QLabel("To:", self))
            filter_row.addWidget(self._to_edit)
            filter_row.addStretch(1)
            filter_row.addWidget(self._refresh_button)

            # ------ daily total table -----------------------------------------
            self._daily_label = QLabel("Daily total", self)
            self._daily_label.setObjectName("revenueDailyHeader")

            self._daily_table = QTableWidget(0, 3, self)
            self._daily_table.setObjectName("revenueDailyTable")
            self._daily_table.setHorizontalHeaderLabels(["From", "To", "Total"])
            self._configure_table(self._daily_table)

            # ------ monthly total table ---------------------------------------
            self._monthly_label = QLabel("Monthly totals", self)
            self._monthly_label.setObjectName("revenueMonthlyHeader")

            self._monthly_table = QTableWidget(0, 3, self)
            self._monthly_table.setObjectName("revenueMonthlyTable")
            self._monthly_table.setHorizontalHeaderLabels(["Year", "Month", "Total"])
            self._configure_table(self._monthly_table)

            # ------ compose ----------------------------------------------------
            layout = QVBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(8)
            layout.addLayout(filter_row)
            layout.addWidget(self._daily_label)
            layout.addWidget(self._daily_table)
            layout.addWidget(self._monthly_label)
            layout.addWidget(self._monthly_table, 1)

            # ------ state ------------------------------------------------------
            self._invoices: List[InvoiceLike] = []

            # ------ wiring -----------------------------------------------------
            self._from_edit.dateChanged.connect(self._on_range_changed)
            self._to_edit.dateChanged.connect(self._on_range_changed)
            self._refresh_button.clicked.connect(self._render)

            # Initial render so empty tables show their headers correctly.
            self._render()

        # --------------------------------------------------------------
        # Public API
        # --------------------------------------------------------------

        def set_invoices(self, invoices: Iterable[InvoiceLike]) -> None:
            """Provide the invoice list and re-render both tables.

            The page does not perform deep copies; callers may reuse the
            same list and call :meth:`set_invoices` again to refresh.
            """
            self._invoices = list(invoices)
            self._render()

        def set_range(self, frm: date, to: date) -> None:
            """Programmatically set the date range and re-render."""
            # Block signals while we move both edits so we only emit the
            # ``rangeChanged`` notification once.
            self._from_edit.blockSignals(True)
            self._to_edit.blockSignals(True)
            try:
                self._from_edit.setDate(QDate(frm.year, frm.month, frm.day))
                self._to_edit.setDate(QDate(to.year, to.month, to.day))
            finally:
                self._from_edit.blockSignals(False)
                self._to_edit.blockSignals(False)
            self._on_range_changed()

        def current_range(self) -> Tuple[date, date]:
            """Return the inclusive ``(from, to)`` selected by the operator."""
            return (
                _qdate_to_pydate(self._from_edit.date()),
                _qdate_to_pydate(self._to_edit.date()),
            )

        # Read accessors used by tests.
        @property
        def from_edit(self) -> "QDateEdit":
            return self._from_edit

        @property
        def to_edit(self) -> "QDateEdit":
            return self._to_edit

        @property
        def daily_table(self) -> "QTableWidget":
            return self._daily_table

        @property
        def monthly_table(self) -> "QTableWidget":
            return self._monthly_table

        # --------------------------------------------------------------
        # Internals
        # --------------------------------------------------------------

        @staticmethod
        def _configure_table(table: "QTableWidget") -> None:
            table.verticalHeader().setVisible(False)
            table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            table.setSelectionBehavior(QAbstractItemView.SelectRows)
            table.setAlternatingRowColors(True)
            header = table.horizontalHeader()
            header.setStretchLastSection(True)
            header.setSectionResizeMode(QHeaderView.ResizeToContents)

        @pyqtSlot()
        def _on_range_changed(self) -> None:
            frm, to = self.current_range()
            self.rangeChanged.emit(frm, to)
            self._render()

        def _render(self) -> None:
            frm, to = self.current_range()

            # ---- daily table -------------------------------------------------
            total = daily_total(self._invoices, frm, to)
            self._daily_table.setRowCount(1)
            self._daily_table.setItem(0, 0, _make_item(frm.isoformat()))
            self._daily_table.setItem(0, 1, _make_item(to.isoformat()))
            self._daily_table.setItem(0, 2, _make_item(format_amount_vnd(total)))

            # ---- monthly table -----------------------------------------------
            buckets = monthly_total(self._invoices, frm, to)
            self._monthly_table.setRowCount(len(buckets))
            for row, ((year, month), amount) in enumerate(buckets.items()):
                self._monthly_table.setItem(row, 0, _make_item(str(year)))
                self._monthly_table.setItem(row, 1, _make_item(f"{month:02d}"))
                self._monthly_table.setItem(row, 2, _make_item(format_amount_vnd(amount)))

    def _make_item(text: str) -> "QTableWidgetItem":
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        return item


else:  # pragma: no cover - environments without PyQt5.

    class RevenuePage:  # type: ignore[no-redef]
        """Stub raised when :mod:`PyQt5` is missing.

        The pure helpers :func:`daily_total` and :func:`monthly_total`
        remain importable from this module without PyQt5; instantiating
        the widget itself requires the full server runtime.
        """

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            raise ImportError(
                "RevenuePage requires PyQt5 to be installed. "
                "Install the server requirements (`pip install -r "
                "server/requirements.txt`) before instantiating the widget."
            )


__all__ = [
    "RevenuePage",
    "daily_total",
    "monthly_total",
    "format_amount_vnd",
]
