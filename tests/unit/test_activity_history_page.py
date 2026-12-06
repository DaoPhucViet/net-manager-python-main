"""Unit tests for ``server.app.views.activity_history_page``.

Three layers of coverage:

1. **Pure helper tests** for :func:`apply_filter` — these run without Qt
   and validate that filter predicates do not reorder rows and correctly
   exclude rows outside the supplied bounds.
2. **Widget smoke tests** for :class:`ActivityHistoryPage` — guarded by
   ``pytest.importorskip("PyQt5")``.
3. **Loader-integration smoke** that verifies the page calls the loader
   with the expected filter values and renders the rows it returns
   without re-sorting them.

Validates: Requirements 3.5
"""
from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Module loading helper — bypass server.app.views.__init__ which imports the
# PyQt5-only MainWindow on import.
# ---------------------------------------------------------------------------

_MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "server"
    / "app"
    / "views"
    / "activity_history_page.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "activity_history_page", _MODULE_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_module = _load_module()
apply_filter = _module.apply_filter

# Reuse the canonical Nhatky dataclass from the repository module.
from server.app.repositories.nhatkyhethong_repo import Nhatky  # noqa: E402


def _make(
    manhatky: int,
    hanhdong: str,
    doituong: str | None,
    thoigian: datetime,
    madoituong: int | None = None,
    noidung: str | None = None,
) -> Nhatky:
    return Nhatky(
        manhatky=manhatky,
        hanhdong=hanhdong,
        doituong=doituong,
        madoituong=madoituong,
        thoigian=thoigian,
        noidung=noidung,
    )


# ===========================================================================
# Pure helper — apply_filter
# ===========================================================================


def _sample_rows() -> list[Nhatky]:
    """Return a list already sorted by THOIGIAN descending."""
    base = datetime(2025, 1, 10, 12, 0, 0)
    return [
        _make(5, "SESSION_END", "PHIENCHOI", base),
        _make(4, "SESSION_START", "PHIENCHOI", base - timedelta(hours=1)),
        _make(3, "DEPOSIT", "KHACHHANG", base - timedelta(hours=2)),
        _make(2, "ORDER_CREATE", "DONDICHVU", base - timedelta(days=1)),
        _make(1, "SESSION_START", "PHIENCHOI", base - timedelta(days=3)),
    ]


def test_apply_filter_returns_input_unchanged_when_no_filters():
    rows = _sample_rows()
    out = apply_filter(rows)
    assert out == rows
    # Order is preserved (descending by THOIGIAN).
    assert [r.manhatky for r in out] == [5, 4, 3, 2, 1]


def test_apply_filter_does_not_mutate_input():
    rows = _sample_rows()
    snapshot = list(rows)
    _ = apply_filter(rows, action="SESSION_START")
    assert rows == snapshot


def test_apply_filter_by_action():
    out = apply_filter(_sample_rows(), action="SESSION_START")
    assert [r.manhatky for r in out] == [4, 1]


def test_apply_filter_by_target_type():
    out = apply_filter(_sample_rows(), target_type="PHIENCHOI")
    assert [r.manhatky for r in out] == [5, 4, 1]


def test_apply_filter_combines_action_and_target_type():
    rows = _sample_rows() + [
        _make(
            6,
            "SESSION_START",
            "MAYTRAM",
            datetime(2025, 1, 10, 13, 0, 0),
        )
    ]
    rows.sort(key=lambda r: r.thoigian, reverse=True)
    out = apply_filter(rows, action="SESSION_START", target_type="PHIENCHOI")
    assert [r.manhatky for r in out] == [4, 1]


def test_apply_filter_inclusive_lower_bound():
    base = datetime(2025, 1, 10, 12, 0, 0)
    rows = _sample_rows()
    out = apply_filter(rows, frm=base - timedelta(hours=2))
    # frm is inclusive — manhatky 3 sits exactly on the boundary.
    assert [r.manhatky for r in out] == [5, 4, 3]


def test_apply_filter_exclusive_upper_bound():
    base = datetime(2025, 1, 10, 12, 0, 0)
    rows = _sample_rows()
    out = apply_filter(rows, to=base)
    # to is exclusive — manhatky 5 sits on the boundary and is excluded.
    assert [r.manhatky for r in out] == [4, 3, 2, 1]


def test_apply_filter_accepts_date_for_bounds():
    from datetime import date

    rows = _sample_rows()
    out = apply_filter(rows, frm=date(2025, 1, 10), to=date(2025, 1, 11))
    # The two entries from 2025-01-10 must appear in their original order.
    assert [r.manhatky for r in out] == [5, 4, 3]


def test_apply_filter_preserves_descending_order_when_filtering():
    """Property: filtering must not reorder rows.

    We construct an input where THOIGIAN is strictly decreasing, apply
    every combination of filters, and assert the surviving rows still
    appear in the same descending order.
    """
    rows = _sample_rows()
    cases = [
        {},
        {"action": "SESSION_START"},
        {"target_type": "PHIENCHOI"},
        {"action": "SESSION_START", "target_type": "PHIENCHOI"},
        {"frm": datetime(2025, 1, 9, 0, 0)},
        {"to": datetime(2025, 1, 10, 12, 0)},
        {
            "action": "SESSION_START",
            "frm": datetime(2025, 1, 1, 0, 0),
            "to": datetime(2025, 1, 31, 0, 0),
        },
    ]
    for kwargs in cases:
        out = apply_filter(rows, **kwargs)
        timestamps = [r.thoigian for r in out]
        assert timestamps == sorted(timestamps, reverse=True), (
            f"order changed for {kwargs!r}"
        )


def test_apply_filter_rejects_invalid_bound_type():
    with pytest.raises(TypeError):
        apply_filter(_sample_rows(), frm="2025-01-10")


# ===========================================================================
# Widget smoke tests — only run if PyQt5 is installed.
# ===========================================================================


@pytest.fixture(scope="module")
def qapp():
    pytest.importorskip("PyQt5", reason="PyQt5 not installed.")
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance()
    created_here = False
    if app is None:
        app = QApplication([])
        created_here = True
    yield app
    if created_here:
        app.processEvents()


def _load_page_class():
    pytest.importorskip("PyQt5", reason="PyQt5 not installed.")
    return _module.ActivityHistoryPage


def test_page_constructs_with_required_widgets(qapp):
    ActivityHistoryPage = _load_page_class()
    page = ActivityHistoryPage(
        action_choices=["SESSION_START", "SESSION_END"],
        target_choices=["PHIENCHOI", "KHACHHANG"],
    )
    try:
        # Filter widgets exist.
        assert page.action_combo is not None
        assert page.target_combo is not None
        assert page.from_edit is not None
        assert page.to_edit is not None
        assert page.refresh_button is not None

        # The "All" sentinel is the first option.
        assert page.action_combo.itemData(0) is None
        assert page.target_combo.itemData(0) is None
        # Custom choices are appended after it.
        assert page.action_combo.count() == 3
        assert page.target_combo.count() == 3

        # Table starts with no rows but the configured columns.
        assert page.table.rowCount() == 0
        assert page.table.columnCount() == len(_module.COLUMN_HEADERS)
        # Client-side sorting is disabled to avoid reordering server output.
        assert page.table.isSortingEnabled() is False
    finally:
        page.deleteLater()


def test_page_set_rows_renders_in_supplied_order(qapp):
    ActivityHistoryPage = _load_page_class()
    page = ActivityHistoryPage()
    try:
        rows = _sample_rows()  # already descending by THOIGIAN
        page.set_rows(rows)

        assert page.table.rowCount() == len(rows)
        # First column is MANHATKY — verify the rendered order matches input.
        rendered_ids = [
            page.table.item(r, 0).text() for r in range(page.table.rowCount())
        ]
        assert rendered_ids == [str(r.manhatky) for r in rows]
    finally:
        page.deleteLater()


def test_page_reload_calls_loader_with_filter_values(qapp):
    ActivityHistoryPage = _load_page_class()

    captured = {}

    def loader(*, action, target_type, frm, to):
        captured["action"] = action
        captured["target_type"] = target_type
        captured["frm"] = frm
        captured["to"] = to
        return _sample_rows()

    page = ActivityHistoryPage(
        action_choices=["SESSION_START"],
        target_choices=["PHIENCHOI"],
        loader=loader,
    )
    try:
        # Default filters: All / All / today-7 .. today (exclusive next day).
        page.reload()
        assert captured["action"] is None
        assert captured["target_type"] is None
        assert captured["frm"] is not None
        assert captured["to"] > captured["frm"]

        # Select specific action & target.
        page.action_combo.setCurrentIndex(1)  # "SESSION_START"
        page.target_combo.setCurrentIndex(1)  # "PHIENCHOI"
        page.reload()
        assert captured["action"] == "SESSION_START"
        assert captured["target_type"] == "PHIENCHOI"

        # Loader output is rendered without re-sorting.
        ids = [
            page.table.item(r, 0).text() for r in range(page.table.rowCount())
        ]
        assert ids == [str(r.manhatky) for r in _sample_rows()]
    finally:
        page.deleteLater()


def test_page_reload_falls_back_to_in_memory_filter(qapp):
    from PyQt5.QtCore import QDate

    ActivityHistoryPage = _load_page_class()
    page = ActivityHistoryPage(action_choices=["SESSION_START", "SESSION_END"])
    try:
        page.set_rows(_sample_rows())
        # Widen the date range to cover the sample rows (2025-01-10 ± a week).
        page.from_edit.setDate(QDate(2025, 1, 1))
        page.to_edit.setDate(QDate(2025, 1, 31))
        page.action_combo.setCurrentIndex(1)  # "SESSION_START"
        page.reload()
        ids = [
            page.table.item(r, 0).text() for r in range(page.table.rowCount())
        ]
        # apply_filter preserves descending order.
        assert ids == ["4", "1"]
    finally:
        page.deleteLater()
