"""Services dashboard page — task 13.11.

This module implements the :class:`ServicesPage` widget described by
Requirements 3.6 and 3.7 of the Game Cafe System Revamp spec:

* It lists every record in ``DICHVU`` (the service catalogue) in one
  ``QTableWidget`` panel.
* It lists every pending ``DONDICHVU`` record in a second
  ``QTableWidget`` panel, **grouped by ``MAMAY``** so that rows
  belonging to the same machine are contiguous and every input row
  appears exactly once (Property 35).
* It shows a confirmation dialog before any destructive action
  (delete a service, cancel a pending order) stating the affected
  record identifier (Req 3.7).

The pure helper :func:`group_by_mamay` is exported at module scope so
the matching property test (task 13.12) can validate the grouping
contract without booting Qt:

* every input row appears in the output exactly once,
* rows with equal ``MAMAY`` are contiguous in the result,
* the relative order between rows that share the same ``MAMAY`` is
  preserved (stable grouping),
* the first occurrence of each distinct ``MAMAY`` controls the group
  order (first-seen).

The Qt widget is loaded lazily so unit tests that exercise the helper
can import this module on environments without ``PyQt5`` installed.

Requirements: 3.6, 3.7
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import (
    Any,
    Callable,
    Iterable,
    List,
    Optional,
    Sequence,
    TypeVar,
)


# ---------------------------------------------------------------------------
# Pure helper (no Qt dependency)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DondichvuRow:
    """Row model rendered in the pending ``DONDICHVU`` table.

    The fields mirror the columns selected from the database in
    :class:`server.app.repositories.dondichvu_repo.Dondichvu` but are
    declared as a separate dataclass so the helper can be unit-tested
    with synthetic data and so view-layer rendering does not depend on
    the repository module.

    ``mamay`` is the only field the grouping helper needs; the
    remaining fields are carried through verbatim.
    """

    madondichvu: int
    mamay: Optional[int]
    makhachhang: Optional[int]
    maphien: Optional[int]
    thoigiangoi: Optional[datetime]
    tongtien: Decimal
    trangthai: str


# A row "is" anything that exposes a ``mamay`` attribute (or is a
# mapping with a ``"mamay"`` / ``"MAMAY"`` key). Keeping the helper
# duck-typed lets repositories pass in their own dataclasses without
# converting first.
T = TypeVar("T")


def _row_mamay(row: Any) -> Any:
    """Return the ``MAMAY`` field of *row*.

    Supports both attribute access (dataclasses) and mapping access
    (dicts / pyodbc rows). ``None`` is a valid grouping key — orders
    without a machine assignment are grouped into their own bucket.
    """
    if hasattr(row, "mamay"):
        return getattr(row, "mamay")
    if isinstance(row, dict):
        if "mamay" in row:
            return row["mamay"]
        if "MAMAY" in row:
            return row["MAMAY"]
    raise AttributeError(
        f"row {row!r} has no 'mamay' attribute or 'MAMAY'/'mamay' key"
    )


def group_by_mamay(orders: Iterable[T]) -> List[T]:
    """Group *orders* by ``MAMAY`` while preserving every input row.

    The result satisfies the three invariants enumerated in Property
    35 of the design document:

    1. **Permutation**: ``len(result) == len(orders)`` and every input
       row appears in the result exactly once.
    2. **Contiguity**: rows that share the same ``MAMAY`` are contiguous
       in the result.
    3. **Stability**: the relative order of two rows with the same
       ``MAMAY`` is preserved from the input. Distinct ``MAMAY`` keys
       appear in first-seen order.

    Parameters
    ----------
    orders:
        Any iterable of rows. Each row must expose ``MAMAY`` either as
        an attribute named ``mamay`` or as a ``"mamay"`` /
        ``"MAMAY"`` mapping key. ``None`` is a valid value and is
        treated as its own grouping key.

    Returns
    -------
    list
        A new list — the input is not mutated.

    Examples
    --------
    >>> rows = [
    ...     DondichvuRow(1, 2, None, None, None, Decimal(0), "ĐÃ GỌI"),
    ...     DondichvuRow(2, 3, None, None, None, Decimal(0), "ĐÃ GỌI"),
    ...     DondichvuRow(3, 2, None, None, None, Decimal(0), "ĐÃ GỌI"),
    ... ]
    >>> [r.madondichvu for r in group_by_mamay(rows)]
    [1, 3, 2]
    """
    # Materialise the iterable so we can iterate twice; callers
    # typically pass lists already, so this is a no-op in practice.
    materialised = list(orders)

    # Bucket by MAMAY using a plain dict so we can rely on Python
    # 3.7+ insertion-order semantics for the "first-seen" group order.
    buckets: "dict[Any, list[T]]" = {}
    for row in materialised:
        key = _row_mamay(row)
        buckets.setdefault(key, []).append(row)

    # Flatten the buckets in first-seen order, preserving each
    # bucket's internal stable order.
    result: List[T] = []
    for bucket in buckets.values():
        result.extend(bucket)

    return result


# ---------------------------------------------------------------------------
# Qt widget — guarded import so unit tests on the helper run without Qt.
# ---------------------------------------------------------------------------


try:  # pragma: no cover - import guard, exercised on non-Qt environments.
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import (
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QMessageBox,
        QPushButton,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

    _QT_AVAILABLE = True
except ImportError:  # pragma: no cover
    _QT_AVAILABLE = False


# Column definitions kept at module scope so tests can introspect the
# headers without instantiating the widget.
DICHVU_COLUMNS: Sequence[str] = (
    "MADICHVU",
    "TENDICHVU",
    "LOAIDICHVU",
    "DONGIA",
    "SOLUONGTON",
    "TRANGTHAI",
)

DONDICHVU_COLUMNS: Sequence[str] = (
    "MADONDICHVU",
    "MAMAY",
    "MAKHACHHANG",
    "MAPHIEN",
    "THOIGIANGOI",
    "TONGTIEN",
    "TRANGTHAI",
)


def _format_decimal(value: Optional[Decimal]) -> str:
    """Render a ``Decimal`` amount with thousand separators; em dash on ``None``."""
    if value is None:
        return "—"
    try:
        return f"{Decimal(value):,.0f}"
    except (TypeError, ValueError, ArithmeticError):
        return str(value)


def _format_optional(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return str(value)


if _QT_AVAILABLE:

    class ServicesPage(QWidget):
        """Two-panel services dashboard page (Req 3.6, 3.7).

        The page renders two read-mostly tables stacked vertically:

        * **Top** — every ``DICHVU`` record returned by the catalogue
          repository.
        * **Bottom** — every pending ``DONDICHVU`` record, grouped by
          ``MAMAY`` via :func:`group_by_mamay`.

        Two action buttons sit beside each table:

        * *Delete service* — calls the supplied
          ``confirm_destructive`` callback (or a ``QMessageBox.question``
          fallback) before invoking ``on_delete_service``.
        * *Cancel order* — same flow before invoking
          ``on_cancel_order``.

        The callbacks are passed by the controller; if any callback is
        ``None`` the corresponding button is disabled.

        Parameters
        ----------
        parent:
            Optional Qt parent widget.
        confirm_destructive:
            Callable that receives a human-readable message and returns
            ``True`` if the operator confirmed the action. Defaults to a
            ``QMessageBox.question`` dialog.
        on_delete_service / on_cancel_order:
            Callables invoked with the affected record identifier when
            the operator confirms the destructive action.
        """

        OBJECT_NAME = "ServicesPage"

        def __init__(
            self,
            parent: Optional[QWidget] = None,
            *,
            confirm_destructive: Optional[Callable[[str], bool]] = None,
            on_delete_service: Optional[Callable[[int], None]] = None,
            on_cancel_order: Optional[Callable[[int], None]] = None,
        ) -> None:
            super().__init__(parent)
            self.setObjectName(self.OBJECT_NAME)

            self._confirm = confirm_destructive or self._default_confirm
            self._on_delete_service = on_delete_service
            self._on_cancel_order = on_cancel_order

            # Cache the most recently rendered rows so action buttons
            # can look up the affected record without re-querying.
            self._dichvu_rows: List[Any] = []
            self._dondichvu_rows: List[Any] = []

            self._build_ui()

        # ------------------------------------------------------------------
        # Layout
        # ------------------------------------------------------------------

        def _build_ui(self) -> None:
            outer = QVBoxLayout(self)
            outer.setContentsMargins(16, 16, 16, 16)
            outer.setSpacing(16)

            # ---- DICHVU panel -------------------------------------------
            dichvu_label = QLabel("Danh mục dịch vụ", self)
            dichvu_label.setObjectName("ServicesPageDichvuLabel")
            outer.addWidget(dichvu_label)

            self._dichvu_table = self._make_table(DICHVU_COLUMNS, "ServicesPageDichvuTable")
            outer.addWidget(self._dichvu_table, 1)

            dichvu_actions = QHBoxLayout()
            dichvu_actions.setSpacing(8)
            self._delete_service_btn = QPushButton("Xoá dịch vụ", self)
            self._delete_service_btn.setObjectName("ServicesPageDeleteServiceButton")
            self._delete_service_btn.setMinimumSize(44, 44)
            self._delete_service_btn.setEnabled(self._on_delete_service is not None)
            self._delete_service_btn.clicked.connect(self._handle_delete_service)
            dichvu_actions.addStretch(1)
            dichvu_actions.addWidget(self._delete_service_btn)
            outer.addLayout(dichvu_actions)

            # ---- DONDICHVU panel ----------------------------------------
            dondichvu_label = QLabel("Đơn dịch vụ chờ xử lý (nhóm theo máy)", self)
            dondichvu_label.setObjectName("ServicesPageDondichvuLabel")
            outer.addWidget(dondichvu_label)

            self._dondichvu_table = self._make_table(
                DONDICHVU_COLUMNS, "ServicesPageDondichvuTable"
            )
            outer.addWidget(self._dondichvu_table, 1)

            dondichvu_actions = QHBoxLayout()
            dondichvu_actions.setSpacing(8)
            self._cancel_order_btn = QPushButton("Huỷ đơn", self)
            self._cancel_order_btn.setObjectName("ServicesPageCancelOrderButton")
            self._cancel_order_btn.setMinimumSize(44, 44)
            self._cancel_order_btn.setEnabled(self._on_cancel_order is not None)
            self._cancel_order_btn.clicked.connect(self._handle_cancel_order)
            dondichvu_actions.addStretch(1)
            dondichvu_actions.addWidget(self._cancel_order_btn)
            outer.addLayout(dondichvu_actions)

        @staticmethod
        def _make_table(columns: Sequence[str], object_name: str) -> "QTableWidget":
            table = QTableWidget(0, len(columns))
            table.setObjectName(object_name)
            table.setHorizontalHeaderLabels(list(columns))
            table.verticalHeader().setVisible(False)
            table.setSelectionBehavior(QTableWidget.SelectRows)
            table.setSelectionMode(QTableWidget.SingleSelection)
            table.setEditTriggers(QTableWidget.NoEditTriggers)
            header = table.horizontalHeader()
            header.setStretchLastSection(True)
            header.setSectionResizeMode(QHeaderView.Interactive)
            return table

        # ------------------------------------------------------------------
        # Public API
        # ------------------------------------------------------------------

        def set_dichvu_rows(self, rows: Iterable[Any]) -> None:
            """Replace the ``DICHVU`` table contents with *rows*."""
            self._dichvu_rows = list(rows)
            self._dichvu_table.setRowCount(0)
            for row in self._dichvu_rows:
                self._append_dichvu_row(row)

        def set_dondichvu_rows(self, rows: Iterable[Any]) -> None:
            """Replace the pending-orders table with *rows*, grouped by ``MAMAY``.

            ``rows`` is grouped via :func:`group_by_mamay` before being
            written into the underlying ``QTableWidget``. The cached
            ``self._dondichvu_rows`` list reflects the rendered order so
            row-index lookups from :pyfunc:`_handle_cancel_order` resolve
            to the correct record.
            """
            grouped = group_by_mamay(rows)
            self._dondichvu_rows = grouped
            self._dondichvu_table.setRowCount(0)
            for row in grouped:
                self._append_dondichvu_row(row)

        @property
        def dichvu_table(self) -> "QTableWidget":
            return self._dichvu_table

        @property
        def dondichvu_table(self) -> "QTableWidget":
            return self._dondichvu_table

        @property
        def dichvu_rows(self) -> List[Any]:
            return list(self._dichvu_rows)

        @property
        def dondichvu_rows(self) -> List[Any]:
            return list(self._dondichvu_rows)

        # ------------------------------------------------------------------
        # Internal: row rendering
        # ------------------------------------------------------------------

        def _append_dichvu_row(self, row: Any) -> None:
            r = self._dichvu_table.rowCount()
            self._dichvu_table.insertRow(r)
            cells = (
                _get_field(row, "madichvu", "MADICHVU"),
                _get_field(row, "tendichvu", "TENDICHVU"),
                _get_field(row, "loaidichvu", "LOAIDICHVU"),
                _format_decimal(_get_field(row, "dongia", "DONGIA")),
                _get_field(row, "soluongton", "SOLUONGTON"),
                _get_field(row, "trangthai", "TRANGTHAI"),
            )
            for c, value in enumerate(cells):
                self._dichvu_table.setItem(r, c, QTableWidgetItem(_format_optional(value)))

        def _append_dondichvu_row(self, row: Any) -> None:
            r = self._dondichvu_table.rowCount()
            self._dondichvu_table.insertRow(r)
            cells = (
                _get_field(row, "madondichvu", "MADONDICHVU"),
                _get_field(row, "mamay", "MAMAY"),
                _get_field(row, "makhachhang", "MAKHACHHANG"),
                _get_field(row, "maphien", "MAPHIEN"),
                _get_field(row, "thoigiangoi", "THOIGIANGOI"),
                _format_decimal(_get_field(row, "tongtien", "TONGTIEN")),
                _get_field(row, "trangthai", "TRANGTHAI"),
            )
            for c, value in enumerate(cells):
                self._dondichvu_table.setItem(r, c, QTableWidgetItem(_format_optional(value)))

        # ------------------------------------------------------------------
        # Internal: action handlers
        # ------------------------------------------------------------------

        def _selected_row_index(self, table: "QTableWidget") -> int:
            indexes = table.selectionModel().selectedRows()
            if not indexes:
                return -1
            return indexes[0].row()

        def _handle_delete_service(self) -> None:
            if self._on_delete_service is None:
                return
            idx = self._selected_row_index(self._dichvu_table)
            if idx < 0 or idx >= len(self._dichvu_rows):
                self._show_info("Vui lòng chọn dịch vụ trước khi xoá.")
                return
            row = self._dichvu_rows[idx]
            madichvu = _get_field(row, "madichvu", "MADICHVU")
            # Req 3.7 — confirmation dialog must state the affected
            # record identifier before the action is sent to the server.
            if not self._confirm(
                f"Xác nhận xoá dịch vụ MADICHVU={madichvu}? Hành động không thể hoàn tác."
            ):
                return
            self._on_delete_service(int(madichvu))

        def _handle_cancel_order(self) -> None:
            if self._on_cancel_order is None:
                return
            idx = self._selected_row_index(self._dondichvu_table)
            if idx < 0 or idx >= len(self._dondichvu_rows):
                self._show_info("Vui lòng chọn đơn dịch vụ trước khi huỷ.")
                return
            row = self._dondichvu_rows[idx]
            madondichvu = _get_field(row, "madondichvu", "MADONDICHVU")
            if not self._confirm(
                f"Xác nhận huỷ đơn dịch vụ MADONDICHVU={madondichvu}?"
            ):
                return
            self._on_cancel_order(int(madondichvu))

        # ------------------------------------------------------------------
        # Internal: dialog helpers
        # ------------------------------------------------------------------

        def _default_confirm(self, message: str) -> bool:
            """Default destructive-action dialog used when the controller
            does not inject a custom confirmer.
            """
            reply = QMessageBox.question(
                self,
                "Xác nhận",
                message,
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            return reply == QMessageBox.Yes

        def _show_info(self, message: str) -> None:
            QMessageBox.information(self, "Thông báo", message)

else:  # pragma: no cover - exercised on environments without PyQt5.

    class ServicesPage:  # type: ignore[no-redef]
        """Stub raised when :mod:`PyQt5` is missing.

        The pure :func:`group_by_mamay` helper is still importable so
        unit tests that only exercise the grouping contract continue
        to work without Qt.
        """

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            raise ImportError(
                "ServicesPage requires PyQt5 to be installed. "
                "Install the server requirements (`pip install -r "
                "server/requirements.txt`) before instantiating the widget."
            )


# ---------------------------------------------------------------------------
# Field accessor — mirrors :func:`_row_mamay` but for arbitrary columns.
# ---------------------------------------------------------------------------


def _get_field(row: Any, attr_name: str, mapping_key: str) -> Any:
    """Read *attr_name* from *row*, falling back to dict-style ``mapping_key``.

    Used by the Qt rendering helpers so the widget can consume both
    dataclass rows from the repository layer and raw ``pyodbc`` rows
    without an explicit conversion pass.
    """
    if hasattr(row, attr_name):
        return getattr(row, attr_name)
    if isinstance(row, dict):
        if mapping_key in row:
            return row[mapping_key]
        if attr_name in row:
            return row[attr_name]
    return None


__all__ = [
    "DICHVU_COLUMNS",
    "DONDICHVU_COLUMNS",
    "DondichvuRow",
    "ServicesPage",
    "group_by_mamay",
]
