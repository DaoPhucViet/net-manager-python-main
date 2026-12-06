"""Unit tests for ``server.app.views.revenue_page``.

Covers task 13.7 of the Game Cafe System Revamp spec:

* The pure helpers :func:`daily_total` and :func:`monthly_total` aggregate
  invoice rows by ``HOADON.NGAYLAP`` over an inclusive ``[from, to]``
  range.
* The Qt widget renders the two totals in ``QTableWidget`` instances and
  re-renders whenever the operator changes the range.

The Qt-side tests are skipped automatically when PyQt5 is not installed
in the test environment, mirroring the convention used by
``tests/unit/test_main_window.py``.

Requirements: 3.4
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import List

import pytest


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Test fixtures
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _DataclassInvoice:
    """Mimics the production ``Hoadon`` repository dataclass shape."""

    ngaylap: datetime
    tongtien: Decimal


def _mapping_invoice(ngaylap, tongtien):
    """Mimics raw ``pyodbc.Row`` / dict-shaped invoice rows."""
    return {"NGAYLAP": ngaylap, "TONGTIEN": Decimal(tongtien)}


# ---------------------------------------------------------------------------
# Pure helpers — daily_total
# ---------------------------------------------------------------------------


class TestDailyTotal:
    def test_empty_list_returns_zero_decimal(self) -> None:
        from server.app.views.revenue_page import daily_total

        result = daily_total([], date(2024, 1, 1), date(2024, 1, 31))

        assert result == Decimal("0")
        assert isinstance(result, Decimal)

    def test_sums_invoices_inside_inclusive_range(self) -> None:
        from server.app.views.revenue_page import daily_total

        invoices = [
            _DataclassInvoice(datetime(2024, 6, 1, 9, 0), Decimal("50000")),
            _DataclassInvoice(datetime(2024, 6, 15, 18, 30), Decimal("75000")),
            _DataclassInvoice(datetime(2024, 6, 30, 23, 59), Decimal("125000")),
        ]

        result = daily_total(invoices, date(2024, 6, 1), date(2024, 6, 30))

        assert result == Decimal("250000")

    def test_excludes_invoices_outside_range(self) -> None:
        from server.app.views.revenue_page import daily_total

        invoices = [
            _DataclassInvoice(datetime(2024, 5, 31, 12, 0), Decimal("10000")),  # before
            _DataclassInvoice(datetime(2024, 6, 15, 12, 0), Decimal("20000")),  # in
            _DataclassInvoice(datetime(2024, 7, 1, 0, 0), Decimal("30000")),    # after
        ]

        result = daily_total(invoices, date(2024, 6, 1), date(2024, 6, 30))

        assert result == Decimal("20000")

    def test_inclusive_on_both_endpoints(self) -> None:
        from server.app.views.revenue_page import daily_total

        invoices = [
            _DataclassInvoice(datetime(2024, 6, 1, 0, 0), Decimal("100")),
            _DataclassInvoice(datetime(2024, 6, 30, 23, 59, 59), Decimal("200")),
        ]

        result = daily_total(invoices, date(2024, 6, 1), date(2024, 6, 30))

        assert result == Decimal("300")

    def test_accepts_mapping_shaped_invoices(self) -> None:
        from server.app.views.revenue_page import daily_total

        invoices = [
            _mapping_invoice(date(2024, 6, 5), 1500),
            _mapping_invoice(datetime(2024, 6, 10, 14, 0), "2500"),
        ]

        result = daily_total(invoices, date(2024, 6, 1), date(2024, 6, 30))

        assert result == Decimal("4000")

    def test_inverted_range_returns_zero(self) -> None:
        from server.app.views.revenue_page import daily_total

        invoices = [
            _DataclassInvoice(datetime(2024, 6, 15, 12, 0), Decimal("500")),
        ]

        # to < frm — symmetric with the SQL ``BETWEEN`` predicate.
        result = daily_total(invoices, date(2024, 6, 30), date(2024, 6, 1))

        assert result == Decimal("0")

    def test_skips_invoices_with_missing_date(self) -> None:
        from server.app.views.revenue_page import daily_total

        invoices = [
            _DataclassInvoice(datetime(2024, 6, 5, 9, 0), Decimal("1000")),
            {"NGAYLAP": None, "TONGTIEN": Decimal("9999")},
        ]

        result = daily_total(invoices, date(2024, 6, 1), date(2024, 6, 30))

        assert result == Decimal("1000")

    def test_treats_missing_amount_as_zero(self) -> None:
        from server.app.views.revenue_page import daily_total

        invoices = [
            {"NGAYLAP": date(2024, 6, 5), "TONGTIEN": None},
            {"NGAYLAP": date(2024, 6, 10), "TONGTIEN": Decimal("750")},
        ]

        result = daily_total(invoices, date(2024, 6, 1), date(2024, 6, 30))

        assert result == Decimal("750")


# ---------------------------------------------------------------------------
# Pure helpers — monthly_total
# ---------------------------------------------------------------------------


class TestMonthlyTotal:
    def test_empty_list_returns_empty_ordered_dict(self) -> None:
        from server.app.views.revenue_page import monthly_total

        result = monthly_total([], date(2024, 1, 1), date(2024, 12, 31))

        assert isinstance(result, OrderedDict)
        assert result == OrderedDict()

    def test_groups_invoices_by_year_and_month(self) -> None:
        from server.app.views.revenue_page import monthly_total

        invoices = [
            _DataclassInvoice(datetime(2024, 6, 1, 9, 0), Decimal("100")),
            _DataclassInvoice(datetime(2024, 6, 15, 9, 0), Decimal("200")),
            _DataclassInvoice(datetime(2024, 7, 5, 9, 0), Decimal("300")),
            _DataclassInvoice(datetime(2024, 7, 25, 9, 0), Decimal("400")),
        ]

        result = monthly_total(invoices, date(2024, 6, 1), date(2024, 7, 31))

        assert result == OrderedDict(
            [
                ((2024, 6), Decimal("300")),
                ((2024, 7), Decimal("700")),
            ]
        )

    def test_groups_across_year_boundaries(self) -> None:
        from server.app.views.revenue_page import monthly_total

        invoices = [
            _DataclassInvoice(datetime(2023, 12, 30, 12, 0), Decimal("50")),
            _DataclassInvoice(datetime(2024, 1, 5, 12, 0), Decimal("75")),
        ]

        result = monthly_total(invoices, date(2023, 12, 1), date(2024, 1, 31))

        assert list(result.keys()) == [(2023, 12), (2024, 1)]
        assert result[(2023, 12)] == Decimal("50")
        assert result[(2024, 1)] == Decimal("75")

    def test_returned_keys_are_sorted_chronologically(self) -> None:
        from server.app.views.revenue_page import monthly_total

        # Out-of-order input should still produce an ascending key sequence
        # so callers can render rows without re-sorting.
        invoices = [
            _DataclassInvoice(datetime(2024, 8, 1, 12, 0), Decimal("80")),
            _DataclassInvoice(datetime(2024, 5, 1, 12, 0), Decimal("50")),
            _DataclassInvoice(datetime(2024, 7, 1, 12, 0), Decimal("70")),
            _DataclassInvoice(datetime(2024, 6, 1, 12, 0), Decimal("60")),
        ]

        result = monthly_total(invoices, date(2024, 1, 1), date(2024, 12, 31))

        assert list(result.keys()) == [(2024, 5), (2024, 6), (2024, 7), (2024, 8)]

    def test_excludes_invoices_outside_range(self) -> None:
        from server.app.views.revenue_page import monthly_total

        invoices = [
            _DataclassInvoice(datetime(2024, 5, 31, 12, 0), Decimal("10")),  # before
            _DataclassInvoice(datetime(2024, 6, 15, 12, 0), Decimal("20")),  # in
            _DataclassInvoice(datetime(2024, 7, 1, 0, 0), Decimal("30")),    # after
        ]

        result = monthly_total(invoices, date(2024, 6, 1), date(2024, 6, 30))

        assert result == OrderedDict([((2024, 6), Decimal("20"))])

    def test_total_matches_sum_of_buckets(self) -> None:
        """Property 33 invariant: daily_total == sum(monthly_total.values())."""
        from server.app.views.revenue_page import daily_total, monthly_total

        invoices: List[_DataclassInvoice] = [
            _DataclassInvoice(datetime(2024, 6, 5, 9, 0), Decimal("100")),
            _DataclassInvoice(datetime(2024, 6, 20, 9, 0), Decimal("200")),
            _DataclassInvoice(datetime(2024, 7, 10, 9, 0), Decimal("300")),
            _DataclassInvoice(datetime(2024, 8, 1, 9, 0), Decimal("400")),
        ]
        frm, to = date(2024, 6, 1), date(2024, 8, 31)

        total = daily_total(invoices, frm, to)
        buckets = monthly_total(invoices, frm, to)

        assert total == sum(buckets.values(), Decimal("0"))


# ---------------------------------------------------------------------------
# Qt widget
# ---------------------------------------------------------------------------


def test_module_imports_without_pyqt5() -> None:
    """The pure helpers must always be importable, even sans PyQt5."""
    from server.app.views import revenue_page  # noqa: F401  (side-effect import)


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


def _row_text(table, row, column):
    item = table.item(row, column)
    return item.text() if item is not None else ""


class TestRevenuePageWidget:
    def test_widget_renders_default_tables(self, qapp) -> None:
        from server.app.views.revenue_page import RevenuePage

        page = RevenuePage()
        try:
            # Two tables exist with the expected column counts.
            assert page.daily_table.columnCount() == 3
            assert page.monthly_table.columnCount() == 3
            # Daily table always has exactly one row showing the range total.
            assert page.daily_table.rowCount() == 1
        finally:
            page.deleteLater()

    def test_widget_renders_invoices_after_set_invoices(self, qapp) -> None:
        from server.app.views.revenue_page import RevenuePage, format_amount_vnd
        from decimal import Decimal as D

        page = RevenuePage()
        try:
            page.set_range(date(2024, 6, 1), date(2024, 7, 31))
            page.set_invoices(
                [
                    _DataclassInvoice(datetime(2024, 6, 5, 9, 0), D("100")),
                    _DataclassInvoice(datetime(2024, 6, 20, 9, 0), D("200")),
                    _DataclassInvoice(datetime(2024, 7, 10, 9, 0), D("300")),
                ]
            )

            # Daily total cell is the sum across the range.
            assert _row_text(page.daily_table, 0, 2) == format_amount_vnd(D("600"))

            # Monthly table has one row per (year, month) bucket, sorted asc.
            assert page.monthly_table.rowCount() == 2
            assert _row_text(page.monthly_table, 0, 0) == "2024"
            assert _row_text(page.monthly_table, 0, 1) == "06"
            assert _row_text(page.monthly_table, 0, 2) == format_amount_vnd(D("300"))
            assert _row_text(page.monthly_table, 1, 0) == "2024"
            assert _row_text(page.monthly_table, 1, 1) == "07"
            assert _row_text(page.monthly_table, 1, 2) == format_amount_vnd(D("300"))
        finally:
            page.deleteLater()

    def test_widget_re_renders_when_range_changes(self, qapp) -> None:
        from server.app.views.revenue_page import RevenuePage, format_amount_vnd
        from decimal import Decimal as D

        page = RevenuePage()
        try:
            page.set_invoices(
                [
                    _DataclassInvoice(datetime(2024, 6, 5, 9, 0), D("100")),
                    _DataclassInvoice(datetime(2024, 7, 10, 9, 0), D("300")),
                ]
            )

            # Narrow the range to June only and assert the daily cell follows.
            page.set_range(date(2024, 6, 1), date(2024, 6, 30))
            assert _row_text(page.daily_table, 0, 2) == format_amount_vnd(D("100"))

            # Broaden to include both invoices.
            page.set_range(date(2024, 6, 1), date(2024, 7, 31))
            assert _row_text(page.daily_table, 0, 2) == format_amount_vnd(D("400"))
        finally:
            page.deleteLater()

    def test_current_range_returns_dates_matching_qdateedits(self, qapp) -> None:
        from server.app.views.revenue_page import RevenuePage

        page = RevenuePage()
        try:
            page.set_range(date(2024, 1, 5), date(2024, 2, 15))
            frm, to = page.current_range()
            assert frm == date(2024, 1, 5)
            assert to == date(2024, 2, 15)
        finally:
            page.deleteLater()

    def test_range_changed_signal_fires_on_set_range(self, qapp) -> None:
        from server.app.views.revenue_page import RevenuePage

        page = RevenuePage()
        try:
            captured: List = []
            page.rangeChanged.connect(lambda frm, to: captured.append((frm, to)))

            page.set_range(date(2024, 3, 1), date(2024, 3, 31))

            assert captured, "rangeChanged should fire when the range is updated"
            frm, to = captured[-1]
            assert frm == date(2024, 3, 1)
            assert to == date(2024, 3, 31)
        finally:
            page.deleteLater()
