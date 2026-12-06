"""ActivityHistoryPage — task 13.9.

Renders the Activity History page mandated by Requirement 3.5: list every
``NHATKYHETHONG`` entry sorted by ``THOIGIAN`` descending, with operator
filters for action type (``HANHDONG``), target type (``DOITUONG``) and a
date range.

Design constraints:

* Filter predicates are applied **server-side** by
  :class:`server.app.repositories.nhatkyhethong_repo.NhatkyHethongRepo`.
* The view never re-orders rows. Whatever order the repository returns is
  rendered as-is.
* A pure helper :func:`apply_filter` is exposed at module scope. It is
  used by unit and property tests (task 13.10) to validate the filter
  predicates without booting Qt or the database. It also acts as the
  in-memory fallback the page uses when the repository is unavailable
  (e.g. during smoke tests).

Validates: Requirements 3.5
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Iterable, List, Optional, Sequence

from server.app.repositories.nhatkyhethong_repo import Nhatky


# ----------------------------------------------------------------------------
# Pure helper — testable without Qt.
# ----------------------------------------------------------------------------


def _coerce_to_datetime(value: Optional[object]) -> Optional[datetime]:
    """Best-effort conversion of ``date`` / ``datetime`` to ``datetime``.

    ``None`` is preserved. ``date`` instances are widened to a midnight
    ``datetime`` so the helper can be invoked with either input.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    raise TypeError(
        f"frm/to must be datetime, date, or None; got {type(value).__name__}"
    )


def apply_filter(
    rows: Iterable[Nhatky],
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    frm: Optional[object] = None,
    to: Optional[object] = None,
) -> List[Nhatky]:
    """Filter ``rows`` by action / target type / date range without re-sorting.

    Parameters
    ----------
    rows:
        Iterable of :class:`Nhatky` records as returned by the repository.
        The caller is expected to pass them in descending ``THOIGIAN``
        order; this helper preserves that order exactly.
    action:
        If provided, only rows whose ``hanhdong`` matches are kept.
    target_type:
        If provided, only rows whose ``doituong`` matches are kept.
    frm:
        Inclusive lower bound on ``thoigian``. ``None`` means unbounded.
    to:
        Exclusive upper bound on ``thoigian``. ``None`` means unbounded.
        ``to`` is exclusive so the same convention as the repository's
        ``THOIGIAN < ?`` clause applies.

    Returns
    -------
    list[Nhatky]
        The subset of ``rows`` that matches every supplied predicate, in
        the order they appeared in the input iterable.
    """
    frm_dt = _coerce_to_datetime(frm)
    to_dt = _coerce_to_datetime(to)

    out: List[Nhatky] = []
    for row in rows:
        if action is not None and row.hanhdong != action:
            continue
        if target_type is not None and row.doituong != target_type:
            continue
        if frm_dt is not None and row.thoigian < frm_dt:
            continue
        if to_dt is not None and row.thoigian >= to_dt:
            continue
        out.append(row)
    return out


# ----------------------------------------------------------------------------
# Qt widget — only imported when PyQt5 is available so the pure helper can
# be tested in environments without the GUI stack.
# ----------------------------------------------------------------------------

try:  # pragma: no cover - import guard, exercised by smoke tests.
    from PyQt5.QtCore import Qt, QDate, pyqtSlot
    from PyQt5.QtWidgets import (
        QAbstractItemView,
        QComboBox,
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
except ImportError:  # pragma: no cover
    _QT_AVAILABLE = False


# Sentinel string for the "All" option in the action / target dropdowns.
ALL_LABEL = "Tất cả"

# Column headers rendered by the QTableWidget.
COLUMN_HEADERS: Sequence[str] = (
    "Mã nhật ký",
    "Hành động",
    "Đối tượng",
    "Mã đối tượng",
    "Thời gian",
    "Nội dung",
)


def _format_thoigian(value: datetime) -> str:
    """Render ``THOIGIAN`` as ``YYYY-MM-DD HH:MM:SS``."""
    if value is None:
        return ""
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _row_to_columns(row: Nhatky) -> Sequence[str]:
    """Project a :class:`Nhatky` row onto the displayed columns."""
    return (
        str(row.manhatky),
        row.hanhdong,
        "" if row.doituong is None else row.doituong,
        "" if row.madoituong is None else str(row.madoituong),
        _format_thoigian(row.thoigian),
        "" if row.noidung is None else row.noidung,
    )


if _QT_AVAILABLE:

    class ActivityHistoryPage(QWidget):
        """Activity History dashboard page (Req 3.5).

        The page exposes three filter controls plus a refresh button that
        calls a caller-supplied ``loader`` callable. The loader is expected
        to query :class:`NhatkyHethongRepo` (which already orders rows by
        ``THOIGIAN`` descending and applies the predicates server-side) and
        return the resulting list.

        When no loader is supplied (e.g. in unit tests), the page falls
        back to filtering an in-memory ``rows`` collection using
        :func:`apply_filter`. This in-memory path **also** preserves the
        descending order of the input.
        """

        OBJECT_NAME = "ActivityHistoryPage"

        def __init__(
            self,
            *,
            action_choices: Optional[Sequence[str]] = None,
            target_choices: Optional[Sequence[str]] = None,
            loader=None,
            parent: Optional["QWidget"] = None,
        ) -> None:
            super().__init__(parent)
            self.setObjectName(self.OBJECT_NAME)
            self._loader = loader
            self._rows: List[Nhatky] = []

            root = QVBoxLayout(self)
            root.setContentsMargins(16, 16, 16, 16)
            root.setSpacing(12)

            # ---- filter bar -----------------------------------------
            filter_bar = QHBoxLayout()
            filter_bar.setSpacing(8)

            filter_bar.addWidget(QLabel("Hành động:", self))
            self._action_combo = QComboBox(self)
            self._action_combo.setObjectName("actionCombo")
            self._action_combo.addItem(ALL_LABEL, userData=None)
            for choice in action_choices or ():
                self._action_combo.addItem(str(choice), userData=str(choice))
            filter_bar.addWidget(self._action_combo)

            filter_bar.addSpacing(8)
            filter_bar.addWidget(QLabel("Đối tượng:", self))
            self._target_combo = QComboBox(self)
            self._target_combo.setObjectName("targetCombo")
            self._target_combo.addItem(ALL_LABEL, userData=None)
            for choice in target_choices or ():
                self._target_combo.addItem(str(choice), userData=str(choice))
            filter_bar.addWidget(self._target_combo)

            filter_bar.addSpacing(8)
            filter_bar.addWidget(QLabel("Từ ngày:", self))
            self._from_edit = QDateEdit(self)
            self._from_edit.setObjectName("fromDateEdit")
            self._from_edit.setCalendarPopup(True)
            self._from_edit.setDisplayFormat("yyyy-MM-dd")
            today = QDate.currentDate()
            self._from_edit.setDate(today.addDays(-7))
            filter_bar.addWidget(self._from_edit)

            filter_bar.addWidget(QLabel("Đến ngày:", self))
            self._to_edit = QDateEdit(self)
            self._to_edit.setObjectName("toDateEdit")
            self._to_edit.setCalendarPopup(True)
            self._to_edit.setDisplayFormat("yyyy-MM-dd")
            self._to_edit.setDate(today)
            filter_bar.addWidget(self._to_edit)

            self._refresh_button = QPushButton("Làm mới", self)
            self._refresh_button.setObjectName("refreshButton")
            self._refresh_button.clicked.connect(self.reload)
            filter_bar.addWidget(self._refresh_button)
            filter_bar.addStretch(1)

            root.addLayout(filter_bar)

            # ---- results table --------------------------------------
            self._table = QTableWidget(self)
            self._table.setObjectName("activityTable")
            self._table.setColumnCount(len(COLUMN_HEADERS))
            self._table.setHorizontalHeaderLabels(list(COLUMN_HEADERS))
            self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
            self._table.setSelectionMode(QAbstractItemView.SingleSelection)
            self._table.verticalHeader().setVisible(False)
            # Disable client-side sorting so we never reorder server output.
            self._table.setSortingEnabled(False)

            header = self._table.horizontalHeader()
            header.setStretchLastSection(True)
            header.setSectionResizeMode(QHeaderView.Interactive)

            root.addWidget(self._table, 1)

        # --------------------------------------------------------------
        # Filter accessors
        # --------------------------------------------------------------

        def selected_action(self) -> Optional[str]:
            data = self._action_combo.currentData()
            return None if data is None else str(data)

        def selected_target(self) -> Optional[str]:
            data = self._target_combo.currentData()
            return None if data is None else str(data)

        def selected_from(self) -> datetime:
            qd = self._from_edit.date()
            return datetime(qd.year(), qd.month(), qd.day())

        def selected_to_exclusive(self) -> datetime:
            """Return the upper bound as a midnight-of-next-day exclusive value.

            The repository's ``THOIGIAN < ?`` predicate expects an exclusive
            upper bound, so a date picker pointing at "today" must include
            every entry from today.
            """
            qd = self._to_edit.date().addDays(1)
            return datetime(qd.year(), qd.month(), qd.day())

        # --------------------------------------------------------------
        # Data loading
        # --------------------------------------------------------------

        def set_rows(self, rows: Sequence[Nhatky]) -> None:
            """Render ``rows`` exactly in the order they were supplied.

            Used by tests, by the in-memory fallback path, and by callers
            that want to bypass the loader (e.g. when the data already
            lives in memory).
            """
            self._rows = list(rows)
            self._render(self._rows)

        @pyqtSlot()
        def reload(self) -> None:
            """Re-fetch rows using the configured loader and current filters.

            When no loader is configured the existing in-memory rows are
            re-filtered using :func:`apply_filter` so the page remains
            usable for previews and tests.
            """
            action = self.selected_action()
            target = self.selected_target()
            frm = self.selected_from()
            to_excl = self.selected_to_exclusive()

            if self._loader is not None:
                rows = self._loader(
                    action=action,
                    target_type=target,
                    frm=frm,
                    to=to_excl,
                )
                self._render(list(rows))
                return

            filtered = apply_filter(
                self._rows,
                action=action,
                target_type=target,
                frm=frm,
                to=to_excl,
            )
            self._render(filtered)

        # --------------------------------------------------------------
        # Read-only accessors (used by tests)
        # --------------------------------------------------------------

        @property
        def table(self) -> QTableWidget:
            return self._table

        @property
        def action_combo(self) -> QComboBox:
            return self._action_combo

        @property
        def target_combo(self) -> QComboBox:
            return self._target_combo

        @property
        def from_edit(self) -> QDateEdit:
            return self._from_edit

        @property
        def to_edit(self) -> QDateEdit:
            return self._to_edit

        @property
        def refresh_button(self) -> QPushButton:
            return self._refresh_button

        # --------------------------------------------------------------
        # Internals
        # --------------------------------------------------------------

        def _render(self, rows: Sequence[Nhatky]) -> None:
            self._table.setRowCount(len(rows))
            for r, row in enumerate(rows):
                for c, value in enumerate(_row_to_columns(row)):
                    item = QTableWidgetItem(value)
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    self._table.setItem(r, c, item)

else:  # pragma: no cover - exercised when PyQt5 is unavailable.

    class ActivityHistoryPage:  # type: ignore[no-redef]
        """Stub raised when :mod:`PyQt5` is missing."""

        def __init__(self, *args, **kwargs) -> None:
            raise ImportError(
                "ActivityHistoryPage requires PyQt5 to be installed. "
                "Install the server requirements (`pip install -r "
                "server/requirements.txt`) before instantiating the widget."
            )


__all__ = [
    "ActivityHistoryPage",
    "ALL_LABEL",
    "COLUMN_HEADERS",
    "apply_filter",
]
