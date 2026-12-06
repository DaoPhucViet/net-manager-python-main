"""Server Dashboard ``CustomersPage`` — task 13.4.

This module implements the dashboard's Customers page (Req 3.2 and 3.7):

* :func:`search` — pure helper, ``search(customers, q)`` returns a subset of
  ``customers`` where every entry matches ``q`` on either ``HOTEN`` or
  ``SODIENTHOAI`` (case-insensitive substring). Order is preserved.
* :class:`CustomersPage` — ``QWidget`` showing a ``QTableWidget`` with the
  ``KHACHHANG`` columns, a ``QLineEdit`` for live search and destructive
  action buttons (delete, lock/unlock account) that always prompt a
  ``QMessageBox`` confirmation before any callback is invoked.

The pure :func:`search` helper is exported at module scope so the
complementary property test (task 13.5) can validate filter soundness
without bringing up Qt.

Validates: Requirements 3.2, 3.7
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Callable, List, Optional, Sequence


# ---------------------------------------------------------------------------
# Pure helper (no Qt dependency) — covered by unit + property tests.
# ---------------------------------------------------------------------------


def _attr(customer: Any, name: str) -> Optional[str]:
    """Return ``customer.<name>`` or ``customer[<name>]`` as a string.

    Tolerates both dataclass-style records (``Khachhang``) and plain
    ``Mapping`` rows so the helper can be reused by ad-hoc callers without
    forcing them to materialise the dataclass first.
    """
    value: Any
    if hasattr(customer, name):
        value = getattr(customer, name)
    elif hasattr(customer, "__getitem__"):
        try:
            value = customer[name]
        except (KeyError, TypeError, IndexError):
            return None
    else:
        return None
    if value is None:
        return None
    return str(value)


def search(customers: Sequence[Any], q: str) -> List[Any]:
    """Filter ``customers`` by case-insensitive substring on ``HOTEN`` /
    ``SODIENTHOAI``.

    Parameters
    ----------
    customers:
        Iterable of customer records (dataclasses such as
        ``server.app.repositories.khachhang_repo.Khachhang`` or any object
        exposing ``hoten`` / ``sodienthoai`` attributes).
    q:
        Search query. ``None`` is rejected (caller must coerce). An empty
        or whitespace-only query matches every record (Req 3.2).

    Returns
    -------
    list
        A new list whose elements are taken from ``customers`` in their
        original order. Every returned record has ``q`` (lower-cased) as a
        substring of its ``HOTEN`` or ``SODIENTHOAI`` attribute. The result
        is therefore always a subset of the input.
    """
    if q is None:
        raise TypeError("query must be a string, not None")
    needle = q.strip().lower()
    if not needle:
        # Empty query matches every record. ``list(customers)`` preserves
        # input order and creates a fresh list (the contract returns a
        # subset, not the input reference).
        return list(customers)

    matched: List[Any] = []
    for customer in customers:
        hoten = _attr(customer, "hoten") or ""
        phone = _attr(customer, "sodienthoai") or ""
        if needle in hoten.lower() or needle in phone.lower():
            matched.append(customer)
    return matched


# ---------------------------------------------------------------------------
# Qt widget — only imported lazily so unit tests can exercise the pure
# :func:`search` helper without PyQt5 installed.
# ---------------------------------------------------------------------------

try:  # pragma: no cover - import guard, exercised by smoke tests.
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import (
        QAbstractItemView,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QMessageBox,
        QPushButton,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )

    _QT_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised w/o PyQt5.
    _QT_AVAILABLE = False


# Column order used by both the header and the row writer. Keeping it in a
# tuple keeps the table layout consistent with Req 3.2 (full name, phone,
# balance, account status) plus the customer identifier for operator audit.
COLUMNS = (
    ("MAKHACHHANG", "Mã KH"),
    ("HOTEN", "Họ tên"),
    ("SODIENTHOAI", "Số điện thoại"),
    ("SODU", "Số dư"),
    ("LOAIKHACH", "Loại KH"),
    ("TRANGTHAI", "Trạng thái"),
)


def _format_balance(value: Any) -> str:
    """Render a balance value in the dashboard's Vietnamese ``đ`` format."""
    if value is None:
        return "—"
    try:
        return f"{int(round(float(value))):,} đ"
    except (TypeError, ValueError):
        return str(value)


if _QT_AVAILABLE:

    class _DestructiveAction:
        """Helper holding the metadata for one destructive button.

        Implemented as a plain class (not :func:`dataclasses.dataclass`)
        because the page module is sometimes loaded by file path in tests
        which breaks the dataclass machinery's module lookup.
        """

        __slots__ = ("button", "verb", "callback")

        def __init__(
            self,
            button: "QPushButton",
            verb: str,
            callback: Optional[Callable[[Any], None]] = None,
        ) -> None:
            self.button = button
            self.verb = verb
            self.callback = callback

    class CustomersPage(QWidget):
        """Dashboard page listing every ``KHACHHANG`` row.

        Public API
        ----------
        :meth:`set_customers` — replace the in-memory dataset and refresh
            the table according to the current search query.
        :meth:`set_search_query` — programmatic equivalent of typing in the
            search box (used by tests).
        :meth:`current_customer` — return the customer record selected in
            the table, or ``None``.
        :meth:`set_delete_callback` / :meth:`set_lock_callback` —
            register the operator-confirmed handler invoked after the
            confirmation dialog is accepted.
        """

        # ------------------------------------------------------------------
        # Construction
        # ------------------------------------------------------------------

        def __init__(
            self,
            customers: Optional[Sequence[Any]] = None,
            parent: Optional["QWidget"] = None,
        ) -> None:
            super().__init__(parent)
            self.setObjectName("CustomersPage")

            self._customers: List[Any] = list(customers or [])
            self._filtered: List[Any] = list(self._customers)
            self._delete_cb: Optional[Callable[[Any], None]] = None
            self._lock_cb: Optional[Callable[[Any], None]] = None
            # Confirmation hook — overridable in tests so we never block on
            # a real ``QMessageBox.exec_()`` call.
            self._confirm_hook: Callable[[str, str], bool] = self._default_confirm

            self._build_ui()
            self._populate_table()

        def _build_ui(self) -> None:
            root = QVBoxLayout(self)
            root.setContentsMargins(16, 16, 16, 16)
            root.setSpacing(8)

            # ---- Search bar -----------------------------------------------
            search_row = QHBoxLayout()
            search_label = QLabel("Tìm kiếm:", self)
            self._search_edit = QLineEdit(self)
            self._search_edit.setObjectName("CustomersSearch")
            self._search_edit.setPlaceholderText(
                "Nhập họ tên hoặc số điện thoại..."
            )
            self._search_edit.textChanged.connect(self._on_search_changed)
            search_row.addWidget(search_label)
            search_row.addWidget(self._search_edit, 1)
            root.addLayout(search_row)

            # ---- Table ----------------------------------------------------
            self._table = QTableWidget(self)
            self._table.setObjectName("CustomersTable")
            self._table.setColumnCount(len(COLUMNS))
            self._table.setHorizontalHeaderLabels([label for _, label in COLUMNS])
            self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self._table.setSelectionMode(QAbstractItemView.SingleSelection)
            self._table.verticalHeader().setVisible(False)
            header = self._table.horizontalHeader()
            header.setStretchLastSection(True)
            header.setSectionResizeMode(QHeaderView.ResizeToContents)
            root.addWidget(self._table, 1)

            # ---- Action buttons -------------------------------------------
            actions_row = QHBoxLayout()
            actions_row.addStretch(1)

            self._delete_btn = QPushButton("Xoá khách hàng", self)
            self._delete_btn.setObjectName("CustomersDeleteBtn")
            self._delete_btn.clicked.connect(self._on_delete_clicked)

            self._lock_btn = QPushButton("Khoá tài khoản", self)
            self._lock_btn.setObjectName("CustomersLockBtn")
            self._lock_btn.clicked.connect(self._on_lock_clicked)

            self._destructive_actions: List[_DestructiveAction] = [
                _DestructiveAction(self._delete_btn, "xoá", None),
                _DestructiveAction(self._lock_btn, "khoá tài khoản", None),
            ]

            actions_row.addWidget(self._lock_btn)
            actions_row.addWidget(self._delete_btn)
            root.addLayout(actions_row)

        # ------------------------------------------------------------------
        # Public API
        # ------------------------------------------------------------------

        def set_customers(self, customers: Sequence[Any]) -> None:
            """Replace the dataset and refresh the table."""
            self._customers = list(customers)
            self._apply_filter()

        def customers(self) -> List[Any]:
            """Return the full in-memory dataset (defensive copy)."""
            return list(self._customers)

        def filtered_customers(self) -> List[Any]:
            """Return the records currently visible in the table."""
            return list(self._filtered)

        def set_search_query(self, query: str) -> None:
            """Programmatically update the search box (mirrors typing)."""
            self._search_edit.setText(query)

        def search_query(self) -> str:
            """Return the current search query (mirrors the line edit)."""
            return self._search_edit.text()

        def current_customer(self) -> Optional[Any]:
            """Return the record selected in the table, or ``None``."""
            row = self._table.currentRow()
            if row < 0 or row >= len(self._filtered):
                return None
            return self._filtered[row]

        def set_delete_callback(
            self, callback: Optional[Callable[[Any], None]]
        ) -> None:
            """Register the operator-confirmed delete handler."""
            self._delete_cb = callback
            self._destructive_actions[0].callback = callback

        def set_lock_callback(
            self, callback: Optional[Callable[[Any], None]]
        ) -> None:
            """Register the operator-confirmed lock-account handler."""
            self._lock_cb = callback
            self._destructive_actions[1].callback = callback

        def set_confirm_hook(self, hook: Callable[[str, str], bool]) -> None:
            """Override the confirmation dialog (used by tests).

            The hook receives ``(title, body)`` and returns ``True`` when
            the operator confirms. The default implementation calls
            ``QMessageBox.question`` with Yes/No buttons.
            """
            self._confirm_hook = hook

        # ------------------------------------------------------------------
        # Slots
        # ------------------------------------------------------------------

        def _on_search_changed(self, _text: str) -> None:
            self._apply_filter()

        def _on_delete_clicked(self) -> None:
            self._handle_destructive(self._destructive_actions[0])

        def _on_lock_clicked(self) -> None:
            self._handle_destructive(self._destructive_actions[1])

        # ------------------------------------------------------------------
        # Internals
        # ------------------------------------------------------------------

        def _apply_filter(self) -> None:
            self._filtered = search(self._customers, self._search_edit.text())
            self._populate_table()

        def _populate_table(self) -> None:
            self._table.setRowCount(len(self._filtered))
            for row_idx, customer in enumerate(self._filtered):
                for col_idx, (key, _label) in enumerate(COLUMNS):
                    raw = self._cell_value(customer, key)
                    item = QTableWidgetItem(raw)
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    self._table.setItem(row_idx, col_idx, item)

        @staticmethod
        def _cell_value(customer: Any, column: str) -> str:
            """Resolve the display string for a ``KHACHHANG`` column."""
            attr_map = {
                "MAKHACHHANG": "makhachhang",
                "HOTEN": "hoten",
                "SODIENTHOAI": "sodienthoai",
                "SODU": "sodu",
                "LOAIKHACH": "loaikhach",
                "TRANGTHAI": "trangthai",
            }
            attr = attr_map[column]
            value = _attr(customer, attr)
            if column == "SODU":
                # Pull the original (Decimal/float) value when present so the
                # currency formatter can use thousands-separators.
                raw = getattr(customer, attr, None)
                if raw is None and hasattr(customer, "__getitem__"):
                    try:
                        raw = customer[attr]
                    except (KeyError, TypeError, IndexError):
                        raw = None
                if isinstance(raw, Decimal):
                    raw = float(raw)
                return _format_balance(raw)
            return value if value is not None else "—"

        def _handle_destructive(self, action: "_DestructiveAction") -> None:
            """Confirm with the operator before invoking the callback.

            Always prompts the configured confirmation hook (Req 3.7) and
            no-ops when the operator declines or no row is selected.
            """
            customer = self.current_customer()
            if customer is None:
                # Show a non-destructive notice; never silently swallow.
                self._confirm_hook(
                    "Chưa chọn khách hàng",
                    "Vui lòng chọn một khách hàng trong bảng trước khi thực hiện thao tác.",
                )
                return

            identifier = _attr(customer, "makhachhang") or "?"
            hoten = _attr(customer, "hoten") or "(không tên)"
            title = f"Xác nhận {action.verb}"
            body = (
                f"Bạn chắc chắn muốn {action.verb} khách hàng "
                f"#{identifier} - {hoten}? Hành động này không thể hoàn tác."
            )

            if not self._confirm_hook(title, body):
                return

            if action.callback is not None:
                action.callback(customer)

        def _default_confirm(self, title: str, body: str) -> bool:
            """Show a Yes/No ``QMessageBox`` and return the operator's choice."""
            reply = QMessageBox.question(
                self,
                title,
                body,
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            return reply == QMessageBox.Yes


else:  # pragma: no cover - exercised when PyQt5 is unavailable.

    class CustomersPage:  # type: ignore[no-redef]
        """Stub raised when :mod:`PyQt5` is missing.

        The pure :func:`search` helper is still importable so unit tests
        that only validate the filter contract continue to work.
        """

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            raise ImportError(
                "CustomersPage requires PyQt5 to be installed. "
                "Install the server requirements before instantiating the "
                "widget."
            )


__all__ = ["CustomersPage", "search", "COLUMNS"]
