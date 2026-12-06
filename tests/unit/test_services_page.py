"""Unit tests for ``server.app.views.services_page``.

Two layers of coverage:

1. **Pure helper tests** for :func:`group_by_mamay` — no Qt required,
   so they run on any environment.
2. **Widget smoke tests** for :class:`ServicesPage` — guarded by
   ``pytest.importorskip("PyQt5")``. Validate that the widget renders
   the two ``QTableWidget`` panels described by Req 3.6 and that the
   destructive actions go through a confirmation dialog (Req 3.7).

The module is loaded by file path to bypass
``server/app/views/__init__.py`` which currently imports the legacy
``main_window`` module — the same pattern used by
``tests/unit/test_machine_card.py``.

Validates: Requirements 3.6, 3.7
"""
from __future__ import annotations

import importlib.util
import os
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Module loading helper
# ---------------------------------------------------------------------------

_MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "server"
    / "app"
    / "views"
    / "services_page.py"
)


def _load_services_page_module():
    """Load ``services_page`` by file path, bypassing the package ``__init__``.

    The module is registered in ``sys.modules`` *before* its body is
    executed because Python 3.12+ ``dataclasses`` resolves
    ``cls.__module__`` via ``sys.modules`` while the decorator runs.
    """
    module_name = "services_page_under_test"
    spec = importlib.util.spec_from_file_location(module_name, _MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return module


services_page = _load_services_page_module()
group_by_mamay = services_page.group_by_mamay
DondichvuRow = services_page.DondichvuRow
DICHVU_COLUMNS = services_page.DICHVU_COLUMNS
DONDICHVU_COLUMNS = services_page.DONDICHVU_COLUMNS


# ---------------------------------------------------------------------------
# Pure helper tests for group_by_mamay
# ---------------------------------------------------------------------------


def _row(madondichvu: int, mamay):
    """Build a minimal ``DondichvuRow`` with sensible defaults."""
    return DondichvuRow(
        madondichvu=madondichvu,
        mamay=mamay,
        makhachhang=None,
        maphien=None,
        thoigiangoi=None,
        tongtien=Decimal("0"),
        trangthai="ĐÃ GỌI",
    )


class TestGroupByMamay:
    """Validate the contract documented on :func:`group_by_mamay`."""

    def test_empty_input_returns_empty_list(self) -> None:
        assert group_by_mamay([]) == []

    def test_single_row_is_returned_unchanged(self) -> None:
        rows = [_row(1, 5)]
        assert group_by_mamay(rows) == rows

    def test_already_grouped_rows_are_preserved(self) -> None:
        rows = [_row(1, 1), _row(2, 1), _row(3, 2), _row(4, 2)]
        assert group_by_mamay(rows) == rows

    def test_interleaved_rows_become_contiguous(self) -> None:
        rows = [_row(1, 1), _row(2, 2), _row(3, 1), _row(4, 2), _row(5, 1)]
        result = group_by_mamay(rows)
        # Mamay 1 group first (first-seen), then mamay 2 group.
        assert [r.madondichvu for r in result] == [1, 3, 5, 2, 4]

    def test_first_seen_order_controls_groups(self) -> None:
        rows = [_row(1, 7), _row(2, 3), _row(3, 7), _row(4, 3)]
        result = group_by_mamay(rows)
        assert [r.mamay for r in result] == [7, 7, 3, 3]
        # Within each group the original relative order is preserved.
        assert [r.madondichvu for r in result] == [1, 3, 2, 4]

    def test_none_mamay_is_a_valid_grouping_key(self) -> None:
        rows = [_row(1, None), _row(2, 5), _row(3, None), _row(4, 5)]
        result = group_by_mamay(rows)
        assert [r.madondichvu for r in result] == [1, 3, 2, 4]

    def test_every_input_row_appears_exactly_once(self) -> None:
        rows = [_row(i, i % 3) for i in range(20)]
        result = group_by_mamay(rows)
        assert sorted(r.madondichvu for r in result) == sorted(
            r.madondichvu for r in rows
        )
        assert len(result) == len(rows)

    def test_equal_mamay_rows_are_contiguous(self) -> None:
        rows = [_row(i, i % 4) for i in range(16)]
        result = group_by_mamay(rows)
        # Walk the result and assert that once a mamay key changes it
        # never reappears later.
        seen = set()
        prev = object()  # sentinel that cannot equal any int
        for row in result:
            if row.mamay != prev:
                assert row.mamay not in seen, (
                    f"mamay {row.mamay!r} reappeared after group switch"
                )
                seen.add(row.mamay)
                prev = row.mamay

    def test_input_list_is_not_mutated(self) -> None:
        rows = [_row(1, 2), _row(2, 1), _row(3, 2)]
        snapshot = list(rows)
        group_by_mamay(rows)
        assert rows == snapshot

    def test_accepts_dict_rows_with_uppercase_key(self) -> None:
        rows = [
            {"MADONDICHVU": 1, "MAMAY": 2},
            {"MADONDICHVU": 2, "MAMAY": 1},
            {"MADONDICHVU": 3, "MAMAY": 2},
        ]
        result = group_by_mamay(rows)
        assert [r["MADONDICHVU"] for r in result] == [1, 3, 2]

    def test_accepts_dict_rows_with_lowercase_key(self) -> None:
        rows = [
            {"madondichvu": 1, "mamay": 2},
            {"madondichvu": 2, "mamay": 1},
            {"madondichvu": 3, "mamay": 2},
        ]
        result = group_by_mamay(rows)
        assert [r["madondichvu"] for r in result] == [1, 3, 2]

    def test_rejects_rows_without_mamay_field(self) -> None:
        with pytest.raises(AttributeError):
            group_by_mamay([{"foo": "bar"}])


class TestColumnDefinitions:
    """The exported column tuples must match the persisted schema."""

    def test_dichvu_columns_match_table(self) -> None:
        assert DICHVU_COLUMNS == (
            "MADICHVU",
            "TENDICHVU",
            "LOAIDICHVU",
            "DONGIA",
            "SOLUONGTON",
            "TRANGTHAI",
        )

    def test_dondichvu_columns_include_mamay_for_grouping(self) -> None:
        assert "MAMAY" in DONDICHVU_COLUMNS
        assert DONDICHVU_COLUMNS[0] == "MADONDICHVU"


# ---------------------------------------------------------------------------
# Widget smoke tests — guarded by PyQt5 availability.
# ---------------------------------------------------------------------------

# Use the offscreen platform so the widget tests can run on headless CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def qapp():
    """Provide a single ``QApplication`` for every smoke test in this module."""
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv[:1])
    yield app


def _dichvu(madichvu: int, tendichvu: str = "Coca", trangthai: str = "ĐANG BÁN"):
    """Build a minimal ``DICHVU`` row as a dict (mirrors pyodbc output)."""
    return {
        "MADICHVU": madichvu,
        "TENDICHVU": tendichvu,
        "LOAIDICHVU": "Đồ uống",
        "DONGIA": Decimal("15000"),
        "SOLUONGTON": 100,
        "TRANGTHAI": trangthai,
    }


class TestServicesPageWidget:
    """Smoke tests for :class:`server.app.views.services_page.ServicesPage`."""

    def test_widget_constructs_two_tables(self, qapp) -> None:
        page = services_page.ServicesPage()
        try:
            assert page.dichvu_table.columnCount() == len(DICHVU_COLUMNS)
            assert page.dondichvu_table.columnCount() == len(DONDICHVU_COLUMNS)
            # Headers match the documented columns.
            dichvu_headers = [
                page.dichvu_table.horizontalHeaderItem(c).text()
                for c in range(page.dichvu_table.columnCount())
            ]
            dondichvu_headers = [
                page.dondichvu_table.horizontalHeaderItem(c).text()
                for c in range(page.dondichvu_table.columnCount())
            ]
            assert dichvu_headers == list(DICHVU_COLUMNS)
            assert dondichvu_headers == list(DONDICHVU_COLUMNS)
        finally:
            page.deleteLater()

    def test_set_dichvu_rows_renders_each_row(self, qapp) -> None:
        page = services_page.ServicesPage()
        try:
            page.set_dichvu_rows([
                _dichvu(1, "Coca"),
                _dichvu(2, "Mì gói"),
            ])
            assert page.dichvu_table.rowCount() == 2
            assert page.dichvu_table.item(0, 0).text() == "1"
            assert page.dichvu_table.item(0, 1).text() == "Coca"
            assert page.dichvu_table.item(1, 1).text() == "Mì gói"
        finally:
            page.deleteLater()

    def test_set_dondichvu_rows_groups_by_mamay(self, qapp) -> None:
        page = services_page.ServicesPage()
        try:
            page.set_dondichvu_rows([
                _row(1, 1),
                _row(2, 2),
                _row(3, 1),
                _row(4, 2),
            ])
            # Internal cache reflects grouped order so action handlers
            # resolve the correct record from a row index.
            assert [r.madondichvu for r in page.dondichvu_rows] == [1, 3, 2, 4]
            # Table content matches the cache.
            assert page.dondichvu_table.rowCount() == 4
            assert page.dondichvu_table.item(0, 0).text() == "1"
            assert page.dondichvu_table.item(1, 0).text() == "3"
            assert page.dondichvu_table.item(2, 0).text() == "2"
            assert page.dondichvu_table.item(3, 0).text() == "4"
        finally:
            page.deleteLater()

    def test_delete_service_button_disabled_without_callback(self, qapp) -> None:
        page = services_page.ServicesPage()
        try:
            assert page._delete_service_btn.isEnabled() is False
            assert page._cancel_order_btn.isEnabled() is False
        finally:
            page.deleteLater()

    def test_delete_service_requires_confirmation(self, qapp) -> None:
        deleted: list = []
        confirms: list = []

        def confirm(message: str) -> bool:
            confirms.append(message)
            return True

        page = services_page.ServicesPage(
            confirm_destructive=confirm,
            on_delete_service=lambda madichvu: deleted.append(madichvu),
        )
        try:
            page.set_dichvu_rows([_dichvu(7, "Trà sữa")])
            page.dichvu_table.selectRow(0)

            page._handle_delete_service()

            assert len(confirms) == 1
            # Req 3.7 — the dialog text must reference the affected record id.
            assert "MADICHVU=7" in confirms[0]
            assert deleted == [7]
        finally:
            page.deleteLater()

    def test_delete_service_aborts_when_confirmation_declined(self, qapp) -> None:
        deleted: list = []
        page = services_page.ServicesPage(
            confirm_destructive=lambda message: False,
            on_delete_service=lambda madichvu: deleted.append(madichvu),
        )
        try:
            page.set_dichvu_rows([_dichvu(9)])
            page.dichvu_table.selectRow(0)

            page._handle_delete_service()

            assert deleted == []
        finally:
            page.deleteLater()

    def test_cancel_order_requires_confirmation_and_uses_grouped_index(self, qapp) -> None:
        cancelled: list = []
        confirms: list = []

        page = services_page.ServicesPage(
            confirm_destructive=lambda msg: confirms.append(msg) or True,
            on_cancel_order=lambda madondichvu: cancelled.append(madondichvu),
        )
        try:
            page.set_dondichvu_rows([
                _row(10, 1),
                _row(20, 2),
                _row(30, 1),
            ])
            # Grouped order: 10, 30, 20 — selecting visual row 1 must
            # resolve to MADONDICHVU=30, not the original index.
            page.dondichvu_table.selectRow(1)

            page._handle_cancel_order()

            assert len(confirms) == 1
            assert "MADONDICHVU=30" in confirms[0]
            assert cancelled == [30]
        finally:
            page.deleteLater()

    def test_handlers_noop_without_selection(self, qapp, monkeypatch) -> None:
        deleted: list = []
        cancelled: list = []
        confirms: list = []
        info_msgs: list = []

        # ``QMessageBox.information`` is the default fallback when no
        # row is selected. Stub it out so the offscreen Qt platform
        # never tries to render a real modal dialog.
        from PyQt5.QtWidgets import QMessageBox

        monkeypatch.setattr(
            QMessageBox,
            "information",
            staticmethod(lambda *a, **kw: info_msgs.append(a[2] if len(a) > 2 else "") or QMessageBox.Ok),
        )

        page = services_page.ServicesPage(
            confirm_destructive=lambda msg: confirms.append(msg) or True,
            on_delete_service=lambda i: deleted.append(i),
            on_cancel_order=lambda i: cancelled.append(i),
        )
        try:
            # No selection -> handlers must not call the destructive
            # callback nor the confirmation dialog. They may surface an
            # info message which the stub above captures.
            page._handle_delete_service()
            page._handle_cancel_order()
            assert deleted == []
            assert cancelled == []
            assert confirms == []
            assert len(info_msgs) == 2
        finally:
            page.deleteLater()
