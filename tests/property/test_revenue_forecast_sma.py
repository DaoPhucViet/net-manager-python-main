"""Property test: revenue forecast equals the SMA of the prior 30 days.

Covers task 14.4 of the game-cafe-system-revamp spec.

**Property 25: Revenue forecast = SMA-30**

For any ``anchor`` date and any ``window_total`` returned by the prior
30 days of ``HOADON`` rows, :meth:`AnalyticsEngine.revenue_forecast`
returns exactly ``FORECAST_HORIZON_DAYS`` (seven) entries, each equal to
``window_total / SMA_WINDOW_DAYS`` (thirty), quantised to two decimal
places.  The forecast is by definition a constant projection - all seven
values are identical - and the underlying SQL must read the
``[anchor - 30 days, anchor)`` window with parameter binding.

Hypothesis drives the ``(anchor, window_total)`` pair.  ``window_total``
covers the full domain that the database can return for
``COALESCE(SUM(TONGTHANHTOAN), 0)`` including ``None`` (which collapses
to zero per Requirement 11.5) and arbitrary ``Decimal`` values up to the
cafe's plausible 30-day revenue cap.

The test reuses the ``FakeCursor`` / ``FakeConnection`` doubles defined
alongside the unit tests for the same engine (see
``tests/unit/test_analytics_engine.py``) so both suites exercise the
identical glue code.

**Validates: Requirements 11.5**
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Tuple

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.analytics_engine import (
    AnalyticsEngine,
    FORECAST_HORIZON_DAYS,
    SMA_WINDOW_DAYS,
)
from tests.unit.test_analytics_engine import (
    _FakeConnection,
    _FakeCursor,
    _disabled_config,
    _make_db,
    _run,
)


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------


# Anchor dates span a wide but realistic range that crosses month and year
# boundaries so the ``[anchor - 30d, anchor)`` window calculation is
# exercised across DST-irrelevant calendar arithmetic edge cases.
_ANCHOR_DATES = st.dates(
    min_value=date(2000, 1, 31),
    max_value=date(2100, 12, 31),
)


# ``window_total`` mirrors the COALESCE(SUM(...), 0) projection.  The
# database returns either ``None`` (no invoices in the window) or a
# numeric value.  We model the numeric value as a non-negative
# ``Decimal`` with at most two fractional digits, capped at a plausible
# 30-day revenue ceiling for a single cafe (~10 billion VND).
_NUMERIC_TOTALS = st.decimals(
    min_value=Decimal("0"),
    max_value=Decimal("10000000000.00"),
    allow_nan=False,
    allow_infinity=False,
    places=2,
)
_WINDOW_TOTALS = st.one_of(st.none(), _NUMERIC_TOTALS)


def _build_engine(window_total: Decimal | None) -> Tuple[AnalyticsEngine, _FakeCursor]:
    """Construct an engine wired to a fake cursor scripted with one row."""
    cursor = _FakeCursor(
        ("WINDOW_TOTAL",),
        [(window_total,)],
    )
    db = _make_db(_FakeConnection([cursor]))
    engine = AnalyticsEngine(db, _disabled_config())
    return engine, cursor


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------


@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(anchor=_ANCHOR_DATES, window_total=_WINDOW_TOTALS)
def test_revenue_forecast_is_sma_30(
    anchor: date, window_total: Decimal | None
) -> None:
    """For any ``(anchor, window_total)``, the forecast is seven copies of
    ``window_total / 30`` (with ``None`` collapsing to zero)."""
    engine, cursor = _build_engine(window_total)

    result = _run(engine.revenue_forecast(anchor))

    # 1. Shape: exactly seven entries.
    assert len(result) == FORECAST_HORIZON_DAYS == 7

    # 2. Value: every entry equals ``window_total / 30`` quantised to 2 dp.
    raw = window_total if window_total is not None else Decimal("0")
    expected = (Decimal(raw) / Decimal(SMA_WINDOW_DAYS)).quantize(Decimal("0.01"))
    assert all(value == expected for value in result)

    # 3. All seven entries are identical (the SMA is a constant projection).
    assert len(set(result)) == 1

    # 4. The SQL reads the prior 30-day window with parameter binding.
    sql, params = cursor.executions[0]
    assert "FROM HOADON" in sql
    assert "?" in sql and "%s" not in sql and "{" not in sql
    expected_start = datetime.combine(
        anchor - timedelta(days=SMA_WINDOW_DAYS), datetime.min.time()
    )
    expected_end = datetime.combine(anchor, datetime.min.time())
    assert params == (expected_start, expected_end)
