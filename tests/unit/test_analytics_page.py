"""Unit tests for ``server.app.views.analytics_page``.

Two layers of coverage:

1. **Pure helper tests** for the ``format_*`` and ``normalise_*``
   helpers — these run without Qt so they execute in any environment.
2. **Widget smoke tests** for :class:`AnalyticsPage` — guarded by
   ``pytest.importorskip("PyQt5")`` and the offscreen Qt platform
   plugin so they run on headless CI, mirroring the convention used by
   ``tests/unit/test_revenue_page.py``.

Validates: Requirements 11.7, 11.8, 11.9
"""
from __future__ import annotations

import importlib.util
import os
import sys
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import List

import pytest


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Module loading helper — load by file path so the package ``__init__``
# (which still imports the legacy ``main_window`` flow) does not interfere.
# ---------------------------------------------------------------------------

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_MODULE_PATH = (
    _PROJECT_ROOT / "server" / "app" / "views" / "analytics_page.py"
)


def _load_analytics_page_module():
    if str(_PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(_PROJECT_ROOT))

    spec = importlib.util.spec_from_file_location(
        "analytics_page_under_test", _MODULE_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


analytics_page = _load_analytics_page_module()
AI_UNAVAILABLE_TEXT = analytics_page.AI_UNAVAILABLE_TEXT
HOUR_BINS = analytics_page.HOUR_BINS
FORECAST_HORIZON_DAYS = analytics_page.FORECAST_HORIZON_DAYS
format_amount_vnd = analytics_page.format_amount_vnd
format_minutes = analytics_page.format_minutes
format_quantity = analytics_page.format_quantity
format_hour_label = analytics_page.format_hour_label
format_forecast_day_label = analytics_page.format_forecast_day_label
format_top_item_row = analytics_page.format_top_item_row
format_service_per_customer_row = analytics_page.format_service_per_customer_row
format_top_machine_row = analytics_page.format_top_machine_row
format_top_depositor_row = analytics_page.format_top_depositor_row
normalise_hour_histogram = analytics_page.normalise_hour_histogram
normalise_forecast = analytics_page.normalise_forecast


# ---------------------------------------------------------------------------
# Stand-in dataclasses mirroring the analytics engine result shapes.  The
# page must accept both these dataclass-shaped rows and plain mappings,
# so each panel is exercised against both.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _ItemStat:
    madichvu: int
    tendichvu: str
    total_quantity: int
    total_revenue: Decimal


@dataclass(frozen=True)
class _ServiceStat:
    loaidichvu: str
    total_quantity: int


@dataclass(frozen=True)
class _MachineStat:
    mamay: int
    tenmay: str
    total_minutes: int


@dataclass(frozen=True)
class _DepositStat:
    makhachhang: int
    hoten: str
    total_amount: Decimal


# ---------------------------------------------------------------------------
# Pure helpers — formatting
# ---------------------------------------------------------------------------


class TestFormatAmountVnd:
    def test_renders_integer_with_thousands_separator(self) -> None:
        assert format_amount_vnd(Decimal("1234567")) == "1,234,567 đ"

    def test_renders_decimal_rounded_to_integer(self) -> None:
        assert format_amount_vnd(Decimal("1234.49")) == "1,234 đ"

    def test_renders_string_amount(self) -> None:
        assert format_amount_vnd("9876") == "9,876 đ"

    def test_none_renders_zero(self) -> None:
        assert format_amount_vnd(None) == "0 đ"

    def test_unparseable_returns_em_dash(self) -> None:
        assert format_amount_vnd(object()) == "—"


class TestFormatMinutes:
    def test_renders_integer(self) -> None:
        assert format_minutes(125) == "125 min"

    def test_none_returns_em_dash(self) -> None:
        assert format_minutes(None) == "—"

    def test_unparseable_returns_em_dash(self) -> None:
        assert format_minutes("not-a-number") == "—"


class TestFormatQuantity:
    def test_renders_integer_with_separator(self) -> None:
        assert format_quantity(12345) == "12,345"

    def test_none_returns_zero(self) -> None:
        assert format_quantity(None) == "0"


class TestFormatHourLabel:
    def test_renders_each_bucket(self) -> None:
        assert format_hour_label(0) == "00:00"
        assert format_hour_label(9) == "09:00"
        assert format_hour_label(23) == "23:00"

    def test_out_of_range_returns_em_dash(self) -> None:
        assert format_hour_label(24) == "—"
        assert format_hour_label(-1) == "—"


class TestFormatForecastDayLabel:
    def test_first_index_is_d_plus_one(self) -> None:
        assert format_forecast_day_label(0) == "D+1"

    def test_last_index_is_d_plus_seven(self) -> None:
        assert format_forecast_day_label(FORECAST_HORIZON_DAYS - 1) == "D+7"


# ---------------------------------------------------------------------------
# Pure helpers — row extractors
# ---------------------------------------------------------------------------


class TestRowExtractors:
    def test_top_item_row_from_dataclass(self) -> None:
        stat = _ItemStat(
            madichvu=42,
            tendichvu="Coca-Cola",
            total_quantity=15,
            total_revenue=Decimal("150000"),
        )
        assert format_top_item_row(stat) == (
            "42",
            "Coca-Cola",
            "15",
            "150,000 đ",
        )

    def test_top_item_row_from_mapping(self) -> None:
        row = {
            "MADICHVU": 7,
            "TENDICHVU": "Mì gói",
            "TOTAL_QUANTITY": 9,
            "TOTAL_REVENUE": Decimal("90000"),
        }
        assert format_top_item_row(row) == ("7", "Mì gói", "9", "90,000 đ")

    def test_service_per_customer_row(self) -> None:
        assert format_service_per_customer_row(
            _ServiceStat(loaidichvu="Đồ uống", total_quantity=12)
        ) == ("Đồ uống", "12")

    def test_top_machine_row(self) -> None:
        assert format_top_machine_row(
            _MachineStat(mamay=3, tenmay="PC-03", total_minutes=480)
        ) == ("3", "PC-03", "480 min")

    def test_top_depositor_row(self) -> None:
        assert format_top_depositor_row(
            _DepositStat(
                makhachhang=11,
                hoten="Nguyễn Văn A",
                total_amount=Decimal("500000"),
            )
        ) == ("11", "Nguyễn Văn A", "500,000 đ")

    def test_row_with_missing_fields_yields_blank_strings(self) -> None:
        # A mapping missing every documented field produces empty
        # display strings rather than raising — the page should remain
        # renderable when the engine returns sparse rows.
        assert format_top_item_row({}) == ("", "", "0", "0 đ")
        assert format_service_per_customer_row({}) == ("", "0")
        assert format_top_machine_row({}) == ("", "", "—")
        assert format_top_depositor_row({}) == ("", "", "0 đ")


# ---------------------------------------------------------------------------
# Pure helpers — normalisers
# ---------------------------------------------------------------------------


class TestNormaliseHourHistogram:
    def test_returns_exactly_24_entries(self) -> None:
        out = normalise_hour_histogram([1, 2, 3])
        assert len(out) == HOUR_BINS
        assert out[:3] == [1, 2, 3]
        assert out[3:] == [0] * (HOUR_BINS - 3)

    def test_truncates_when_input_too_long(self) -> None:
        long_input = list(range(40))
        out = normalise_hour_histogram(long_input)
        assert len(out) == HOUR_BINS
        assert out == list(range(HOUR_BINS))

    def test_negative_or_unparseable_become_zero(self) -> None:
        out = normalise_hour_histogram([-1, "x", None, 5])
        assert out[:4] == [0, 0, 0, 5]


class TestNormaliseForecast:
    def test_returns_exactly_seven_entries(self) -> None:
        out = normalise_forecast([Decimal("100")])
        assert len(out) == FORECAST_HORIZON_DAYS
        assert out[0] == Decimal("100")
        assert all(v == Decimal("0") for v in out[1:])

    def test_accepts_int_and_str(self) -> None:
        out = normalise_forecast([1, "2", 3.0])
        assert out[:3] == [Decimal("1"), Decimal("2"), Decimal("3")]


# ---------------------------------------------------------------------------
# Qt widget — smoke tests
# ---------------------------------------------------------------------------


def test_module_imports_without_pyqt5() -> None:
    """The pure helpers must always be importable, even sans PyQt5."""
    # The helper-only module load above already proves importability;
    # this test pins the contract so a regression cannot slip in.
    assert AI_UNAVAILABLE_TEXT == "AI summary unavailable"


@pytest.fixture(scope="module")
def qapp():
    pytest.importorskip("PyQt5", reason="PyQt5 not installed.")
    # Force the offscreen platform so headless CI nodes don't need an X
    # server.  ``setdefault`` avoids stomping on an explicit override
    # supplied by the developer.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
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


class TestAnalyticsPageWidget:
    def test_widget_constructs_with_expected_panels(self, qapp) -> None:
        pytest.importorskip("PyQt5")
        from server.app.views.analytics_page import AnalyticsPage

        page = AnalyticsPage()
        try:
            assert page.top_items_table.columnCount() == 4
            assert page.services_table.columnCount() == 2
            # Hour histogram always shows 24 rows from construction.
            assert page.hour_table.rowCount() == HOUR_BINS
            assert page.hour_table.columnCount() == 2
            assert page.top_machines_table.columnCount() == 3
            # Forecast always shows 7 rows from construction.
            assert page.forecast_table.rowCount() == FORECAST_HORIZON_DAYS
            assert page.forecast_table.columnCount() == 2
            assert page.top_depositors_table.columnCount() == 3
            # AI summary defaults to the unavailable placeholder so the
            # panel is never blank before the engine runs.
            assert page.ai_summary_label.text() == AI_UNAVAILABLE_TEXT
        finally:
            page.deleteLater()

    def test_set_top_items_populates_table(self, qapp) -> None:
        pytest.importorskip("PyQt5")
        from server.app.views.analytics_page import AnalyticsPage

        page = AnalyticsPage()
        try:
            page.set_top_items(
                [
                    _ItemStat(1, "Coca", 10, Decimal("100000")),
                    _ItemStat(2, "Pepsi", 7, Decimal("70000")),
                ]
            )
            assert page.top_items_table.rowCount() == 2
            assert _row_text(page.top_items_table, 0, 1) == "Coca"
            assert _row_text(page.top_items_table, 0, 2) == "10"
            assert _row_text(page.top_items_table, 0, 3) == "100,000 đ"
        finally:
            page.deleteLater()

    def test_set_services_per_customer_populates_table(self, qapp) -> None:
        pytest.importorskip("PyQt5")
        from server.app.views.analytics_page import AnalyticsPage

        page = AnalyticsPage()
        try:
            page.set_services_per_customer(
                [
                    _ServiceStat("Đồ uống", 12),
                    _ServiceStat("Đồ ăn", 4),
                ]
            )
            assert page.services_table.rowCount() == 2
            assert _row_text(page.services_table, 0, 0) == "Đồ uống"
            assert _row_text(page.services_table, 1, 1) == "4"
        finally:
            page.deleteLater()

    def test_set_session_starts_by_hour_renders_24_rows(self, qapp) -> None:
        pytest.importorskip("PyQt5")
        from server.app.views.analytics_page import AnalyticsPage

        page = AnalyticsPage()
        try:
            buckets = [0] * HOUR_BINS
            buckets[9] = 5
            buckets[18] = 12
            page.set_session_starts_by_hour(buckets)

            assert page.hour_table.rowCount() == HOUR_BINS
            assert _row_text(page.hour_table, 0, 0) == "00:00"
            assert _row_text(page.hour_table, 9, 1) == "5"
            assert _row_text(page.hour_table, 18, 1) == "12"
            assert _row_text(page.hour_table, 23, 0) == "23:00"
        finally:
            page.deleteLater()

    def test_set_top_machines_populates_table(self, qapp) -> None:
        pytest.importorskip("PyQt5")
        from server.app.views.analytics_page import AnalyticsPage

        page = AnalyticsPage()
        try:
            page.set_top_machines(
                [
                    _MachineStat(1, "PC-01", 600),
                    _MachineStat(2, "PC-02", 480),
                ]
            )
            assert page.top_machines_table.rowCount() == 2
            assert _row_text(page.top_machines_table, 0, 1) == "PC-01"
            assert _row_text(page.top_machines_table, 0, 2) == "600 min"
        finally:
            page.deleteLater()

    def test_set_revenue_forecast_renders_seven_rows(self, qapp) -> None:
        pytest.importorskip("PyQt5")
        from server.app.views.analytics_page import AnalyticsPage

        page = AnalyticsPage()
        try:
            forecast = [Decimal("123456")] * FORECAST_HORIZON_DAYS
            page.set_revenue_forecast(forecast)

            assert page.forecast_table.rowCount() == FORECAST_HORIZON_DAYS
            assert _row_text(page.forecast_table, 0, 0) == "D+1"
            assert _row_text(page.forecast_table, 0, 1) == "123,456 đ"
            assert _row_text(page.forecast_table, 6, 0) == "D+7"
        finally:
            page.deleteLater()

    def test_set_top_depositors_populates_table(self, qapp) -> None:
        pytest.importorskip("PyQt5")
        from server.app.views.analytics_page import AnalyticsPage

        page = AnalyticsPage()
        try:
            page.set_top_depositors(
                [
                    _DepositStat(11, "Nguyễn Văn A", Decimal("500000")),
                    _DepositStat(12, "Trần Thị B", Decimal("300000")),
                ]
            )
            assert page.top_depositors_table.rowCount() == 2
            assert _row_text(page.top_depositors_table, 0, 1) == "Nguyễn Văn A"
            assert _row_text(page.top_depositors_table, 0, 2) == "500,000 đ"
        finally:
            page.deleteLater()

    def test_set_ai_summary_with_text(self, qapp) -> None:
        pytest.importorskip("PyQt5")
        from server.app.views.analytics_page import AnalyticsPage

        page = AnalyticsPage()
        try:
            page.set_ai_summary("Doanh thu tăng đều trong tuần qua.")
            assert (
                page.ai_summary_label.text()
                == "Doanh thu tăng đều trong tuần qua."
            )
        finally:
            page.deleteLater()

    def test_set_ai_summary_with_none_uses_fallback(self, qapp) -> None:
        """Validates Requirement 11.9: numeric panels remain populated and
        the AI panel falls back to the documented unavailable string when
        the engine returns ``None``."""
        pytest.importorskip("PyQt5")
        from server.app.views.analytics_page import AnalyticsPage

        page = AnalyticsPage()
        try:
            # Populate every numeric panel first so we can assert that
            # the AI fallback does not blank them.
            page.set_top_items([_ItemStat(1, "Coca", 5, Decimal("50000"))])
            page.set_services_per_customer([_ServiceStat("Đồ uống", 5)])
            buckets = [0] * HOUR_BINS
            buckets[9] = 3
            page.set_session_starts_by_hour(buckets)
            page.set_top_machines([_MachineStat(1, "PC-01", 200)])
            page.set_revenue_forecast(
                [Decimal("10000")] * FORECAST_HORIZON_DAYS
            )
            page.set_top_depositors(
                [_DepositStat(11, "Khách A", Decimal("100000"))]
            )

            page.set_ai_summary(None)

            assert page.ai_summary_label.text() == AI_UNAVAILABLE_TEXT
            # Every numeric panel must still display its data after the
            # AI summary falls back — Req 11.9 is explicit about this.
            assert page.top_items_table.rowCount() == 1
            assert page.services_table.rowCount() == 1
            assert page.hour_table.rowCount() == HOUR_BINS
            assert _row_text(page.hour_table, 9, 1) == "3"
            assert page.top_machines_table.rowCount() == 1
            assert page.forecast_table.rowCount() == FORECAST_HORIZON_DAYS
            assert page.top_depositors_table.rowCount() == 1
        finally:
            page.deleteLater()

    def test_set_ai_summary_with_blank_uses_fallback(self, qapp) -> None:
        pytest.importorskip("PyQt5")
        from server.app.views.analytics_page import AnalyticsPage

        page = AnalyticsPage()
        try:
            page.set_ai_summary("   ")
            assert page.ai_summary_label.text() == AI_UNAVAILABLE_TEXT
        finally:
            page.deleteLater()
