"""Unit tests for ``server.app.views.sessions_page``.

Two layers of coverage:

1. **Pure helper tests** for :func:`format_elapsed`,
   :func:`compute_accumulated_cost`, :func:`format_currency` — these run
   without Qt so they execute in any environment.
2. **Widget smoke tests** for :class:`SessionsPage` — guarded by
   ``pytest.importorskip("PyQt5")`` and require a Qt platform plugin
   (``offscreen`` is sufficient on CI).

The module is loaded by file path to bypass ``server/app/views/__init__.py``,
which currently imports legacy modules with their own dependencies. The
same loading trick is used by ``tests/unit/test_machine_card.py``.

Validates: Requirements 3.3
"""
from __future__ import annotations

import importlib.util
import os
import sys
from datetime import datetime, timedelta, timezone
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
    / "sessions_page.py"
)


def _load_sessions_page_module():
    spec = importlib.util.spec_from_file_location("sessions_page", _MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # ``dataclass(frozen=True)`` looks the module up in ``sys.modules`` to
    # resolve forward references, so register before exec.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


sessions_page = _load_sessions_page_module()
SessionRow = sessions_page.SessionRow
format_elapsed = sessions_page.format_elapsed
compute_accumulated_cost = sessions_page.compute_accumulated_cost
format_currency = sessions_page.format_currency
format_customer = sessions_page.format_customer
COLUMN_HEADERS = sessions_page.COLUMN_HEADERS
DEFAULT_REFRESH_MS = sessions_page.DEFAULT_REFRESH_MS


# ===========================================================================
# Pure helper tests — no Qt required.
# ===========================================================================


class TestFormatElapsed:
    def test_zero_delta_renders_zero(self) -> None:
        now = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        assert format_elapsed(now, now) == "00:00:00"

    def test_seconds_only(self) -> None:
        start = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        now = start + timedelta(seconds=42)
        assert format_elapsed(start, now) == "00:00:42"

    def test_minutes_and_seconds(self) -> None:
        start = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        now = start + timedelta(minutes=5, seconds=7)
        assert format_elapsed(start, now) == "00:05:07"

    def test_multi_hour(self) -> None:
        start = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        now = start + timedelta(hours=2, minutes=15, seconds=30)
        assert format_elapsed(start, now) == "02:15:30"

    def test_negative_delta_clamps_to_zero(self) -> None:
        # Clock skew or mis-ordered timestamps must never render negatives.
        start = datetime(2024, 1, 1, 12, 0, 10, tzinfo=timezone.utc)
        now = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        assert format_elapsed(start, now) == "00:00:00"

    def test_naive_datetimes_are_treated_as_utc(self) -> None:
        start = datetime(2024, 1, 1, 12, 0, 0)  # naive
        now = datetime(2024, 1, 1, 12, 1, 0, tzinfo=timezone.utc)
        assert format_elapsed(start, now) == "00:01:00"


class TestComputeAccumulatedCost:
    def test_zero_elapsed_costs_zero(self) -> None:
        now = datetime(2024, 1, 1, tzinfo=timezone.utc)
        assert compute_accumulated_cost(now, now, Decimal("10000")) == Decimal("0")

    def test_one_full_hour(self) -> None:
        start = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        now = start + timedelta(hours=1)
        assert compute_accumulated_cost(start, now, Decimal("10000")) == Decimal(
            "10000"
        )

    def test_partial_hour_rounds_to_dong(self) -> None:
        start = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        # 30 minutes at 10000đ/hour -> 5000đ.
        now = start + timedelta(minutes=30)
        assert compute_accumulated_cost(start, now, Decimal("10000")) == Decimal(
            "5000"
        )

    def test_arbitrary_duration_is_proportional(self) -> None:
        start = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        # 90 minutes at 8000đ/hour -> 12000đ.
        now = start + timedelta(minutes=90)
        assert compute_accumulated_cost(start, now, Decimal("8000")) == Decimal(
            "12000"
        )

    def test_negative_delta_clamps_to_zero_cost(self) -> None:
        start = datetime(2024, 1, 1, 12, 0, 10, tzinfo=timezone.utc)
        now = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        assert compute_accumulated_cost(start, now, Decimal("10000")) == Decimal(
            "0"
        )


class TestFormatCurrency:
    def test_thousands_separator_and_suffix(self) -> None:
        assert format_currency(Decimal("12345")) == "12,345 đ"

    def test_zero(self) -> None:
        assert format_currency(Decimal("0")) == "0 đ"

    def test_invalid_renders_em_dash(self) -> None:
        assert format_currency("not-a-number") == "—"  # type: ignore[arg-type]


class TestFormatCustomer:
    def test_none_renders_em_dash(self) -> None:
        assert format_customer(None) == "—"

    def test_blank_renders_em_dash(self) -> None:
        assert format_customer("   ") == "—"

    def test_strips_whitespace(self) -> None:
        assert format_customer("  Nguyễn Văn A  ") == "Nguyễn Văn A"


class TestColumnHeaders:
    def test_column_headers_match_required_fields(self) -> None:
        # The page must surface elapsed time, hourly rate and accumulated
        # cost (Req 3.3). The other three columns identify which session
        # the operator is looking at.
        assert "Thời gian chơi" in COLUMN_HEADERS
        assert "Đơn giá / giờ" in COLUMN_HEADERS
        assert "Tổng tiền" in COLUMN_HEADERS
        # Six columns total — see ``sessions_page.COLUMN_HEADERS``.
        assert len(COLUMN_HEADERS) == 6


class TestDefaultRefreshInterval:
    def test_default_is_5_seconds(self) -> None:
        # Requirement 3.3 mandates "at least once every 5 seconds".
        assert DEFAULT_REFRESH_MS == 5000


# ===========================================================================
# Widget smoke tests — guarded by PyQt5 availability.
# ===========================================================================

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
    # Do not call app.quit() — pytest may run other Qt tests in the same
    # process and they share the application instance.


def _row(
    *,
    maphien: int = 1,
    mamay: int = 1,
    tenmay: str = "MAY-01",
    makhachhang: int = 100,
    customer_name: str = "Nguyễn Văn A",
    start: datetime,
    dongiagio: Decimal = Decimal("10000"),
) -> "SessionRow":
    return SessionRow(
        maphien=maphien,
        mamay=mamay,
        tenmay=tenmay,
        makhachhang=makhachhang,
        customer_name=customer_name,
        thoigianbatdau=start,
        dongiagio=dongiagio,
    )


class TestSessionsPageWidget:
    def test_constructor_uses_5_second_default_interval(self, qapp) -> None:
        page = sessions_page.SessionsPage()
        assert page.refresh_interval_ms == DEFAULT_REFRESH_MS == 5000
        # Timer must not auto-start; the controller decides when to begin.
        assert page.is_auto_refresh_running is False

    def test_table_has_required_columns(self, qapp) -> None:
        page = sessions_page.SessionsPage()
        assert page._table.columnCount() == len(COLUMN_HEADERS)
        headers = [
            page._table.horizontalHeaderItem(i).text()
            for i in range(page._table.columnCount())
        ]
        assert headers == list(COLUMN_HEADERS)

    def test_set_sessions_populates_required_fields(self, qapp) -> None:
        now = datetime(2024, 1, 1, 12, 30, 0, tzinfo=timezone.utc)
        start = now - timedelta(minutes=30)

        page = sessions_page.SessionsPage(clock=lambda: now)
        page.set_sessions(
            [
                _row(
                    tenmay="MAY-01",
                    customer_name="Nguyễn Văn A",
                    start=start,
                    dongiagio=Decimal("10000"),
                )
            ]
        )

        assert page._table.rowCount() == 1
        # Column order: máy | khách | bắt đầu | thời gian | đơn giá | tổng.
        assert page._table.item(0, 0).text() == "MAY-01"
        assert page._table.item(0, 1).text() == "Nguyễn Văn A"
        assert page._table.item(0, 3).text() == "00:30:00"
        assert page._table.item(0, 4).text() == "10,000 đ"
        # 30 minutes at 10000đ/hour = 5000đ.
        assert page._table.item(0, 5).text() == "5,000 đ"

    def test_set_sessions_replaces_previous_rows(self, qapp) -> None:
        now = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        page = sessions_page.SessionsPage(clock=lambda: now)

        page.set_sessions(
            [
                _row(maphien=1, tenmay="MAY-01", start=now),
                _row(maphien=2, tenmay="MAY-02", start=now),
            ]
        )
        assert page._table.rowCount() == 2

        page.set_sessions([_row(maphien=3, tenmay="MAY-03", start=now)])
        assert page._table.rowCount() == 1
        assert page._table.item(0, 0).text() == "MAY-03"

    def test_empty_state_renders_no_rows(self, qapp) -> None:
        page = sessions_page.SessionsPage()
        page.set_sessions([])
        assert page._table.rowCount() == 0
        assert "0" in page._summary_label.text()

    def test_refresh_pulls_from_data_provider(self, qapp) -> None:
        now = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        provider_calls: list[int] = []
        rows = [
            _row(maphien=1, tenmay="MAY-01", start=now),
            _row(maphien=2, tenmay="MAY-02", start=now),
        ]

        def provider():
            provider_calls.append(1)
            return rows

        page = sessions_page.SessionsPage(
            data_provider=provider, clock=lambda: now
        )
        # Constructor renders an empty state but does not call the provider.
        assert provider_calls == []

        page.refresh()
        assert provider_calls == [1]
        assert page._table.rowCount() == 2

    def test_refresh_without_provider_re_renders_existing_rows(self, qapp) -> None:
        # Without a provider, ``refresh`` should still update derived
        # columns (elapsed / cost) against the latest clock reading.
        clock_t = [datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)]
        page = sessions_page.SessionsPage(clock=lambda: clock_t[0])
        start = clock_t[0]
        page.set_sessions([_row(start=start, dongiagio=Decimal("10000"))])
        # Initial render: 0 elapsed.
        assert page._table.item(0, 3).text() == "00:00:00"

        # Advance the clock by 1 hour and re-refresh.
        clock_t[0] = start + timedelta(hours=1)
        page.refresh()
        assert page._table.item(0, 3).text() == "01:00:00"
        assert page._table.item(0, 5).text() == "10,000 đ"

    def test_start_and_stop_auto_refresh_toggle_timer(self, qapp) -> None:
        page = sessions_page.SessionsPage()
        assert page.is_auto_refresh_running is False

        page.start_auto_refresh()
        assert page.is_auto_refresh_running is True

        # Idempotent.
        page.start_auto_refresh()
        assert page.is_auto_refresh_running is True

        page.stop_auto_refresh()
        assert page.is_auto_refresh_running is False

        # Idempotent.
        page.stop_auto_refresh()
        assert page.is_auto_refresh_running is False

    def test_timer_interval_below_one_second_is_rejected(self, qapp) -> None:
        with pytest.raises(ValueError):
            sessions_page.SessionsPage(refresh_interval_ms=999)

    def test_custom_refresh_interval(self, qapp) -> None:
        page = sessions_page.SessionsPage(refresh_interval_ms=3000)
        assert page.refresh_interval_ms == 3000

    def test_object_name_matches_qss_selector(self, qapp) -> None:
        page = sessions_page.SessionsPage()
        assert page.objectName() == "SessionsPage"

    def test_sessions_property_returns_copy(self, qapp) -> None:
        now = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        page = sessions_page.SessionsPage(clock=lambda: now)
        page.set_sessions([_row(start=now)])

        snapshot = page.sessions
        assert len(snapshot) == 1
        # Mutating the returned list must not corrupt the page state.
        snapshot.clear()
        assert len(page.sessions) == 1
