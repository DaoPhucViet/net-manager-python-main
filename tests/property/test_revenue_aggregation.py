"""Property test for revenue aggregation helpers.

Covers task 13.8 of the game-cafe-system-revamp spec.

**Property 33: Revenue aggregation**

For any list of invoices and any pair of dates ``(frm, to)``:

* ``daily_total(invoices, frm, to)`` equals
  ``sum(monthly_total(invoices, frm, to).values())`` — the daily total is
  the algebraic sum of the per-month buckets.
* Both helpers ignore invoices whose ``NGAYLAP`` falls outside the
  inclusive ``[frm, to]`` range.
* When ``frm > to``, ``daily_total`` returns ``Decimal('0')`` and
  ``monthly_total`` returns an empty mapping.

The helpers under test are :func:`server.app.views.revenue_page.daily_total`
and :func:`server.app.views.revenue_page.monthly_total`.

**Validates: Requirements 3.4**
"""
from __future__ import annotations

from collections import OrderedDict
from datetime import date, timedelta
from decimal import Decimal
from typing import List, Tuple

import pytest
from hypothesis import given, strategies as st

from server.app.views.revenue_page import daily_total, monthly_total


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Bound the date space to a reasonable window so hypothesis spends its
# budget on edge cases around the chosen ``[frm, to]`` range rather than
# generating dates centuries apart.
_MIN_DATE = date(2000, 1, 1)
_MAX_DATE = date(2100, 12, 31)

_dates = st.dates(min_value=_MIN_DATE, max_value=_MAX_DATE)

# Invoice amounts: use small-scale Decimals that exercise both positive
# revenue (the realistic case) and zero-valued invoices.  A two-decimal
# precision is sufficient for SQL Server ``MONEY`` semantics.
_amounts = st.decimals(
    min_value=Decimal("0"),
    max_value=Decimal("10000000"),
    allow_nan=False,
    allow_infinity=False,
    places=2,
)


def _invoice(d: date, amount: Decimal) -> dict:
    """Return a mapping-shaped invoice fixture accepted by the helpers."""
    return {"NGAYLAP": d, "TONGTIEN": amount}


_invoices = st.lists(
    st.builds(_invoice, _dates, _amounts),
    min_size=0,
    max_size=50,
)


# Strategy that produces a ``(frm, to)`` pair where ``frm`` may be
# greater, equal or less than ``to`` so the inverted-range branch gets
# exercised too.
_range_pairs = st.tuples(_dates, _dates)


# ---------------------------------------------------------------------------
# Property 33
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(invoices=_invoices, range_pair=_range_pairs)
def test_daily_total_equals_sum_of_monthly_totals(
    invoices: List[dict], range_pair: Tuple[date, date]
) -> None:
    """daily_total == sum(monthly_total.values()) for every (invoices, frm, to)."""
    frm, to = range_pair

    daily = daily_total(invoices, frm, to)
    monthly = monthly_total(invoices, frm, to)

    assert daily == sum(monthly.values(), Decimal("0"))


@pytest.mark.property
@given(invoices=_invoices, range_pair=_range_pairs)
def test_helpers_exclude_invoices_outside_range(
    invoices: List[dict], range_pair: Tuple[date, date]
) -> None:
    """Invoices outside ``[frm, to]`` must not contribute to either helper."""
    frm, to = range_pair

    # Reference total computed by an independent filter so the test does
    # not rely on the helpers' internal iteration logic.
    if frm > to:
        expected_total = Decimal("0")
    else:
        expected_total = sum(
            (Decimal(inv["TONGTIEN"]) for inv in invoices if frm <= inv["NGAYLAP"] <= to),
            Decimal("0"),
        )

    assert daily_total(invoices, frm, to) == expected_total
    assert sum(monthly_total(invoices, frm, to).values(), Decimal("0")) == expected_total


@pytest.mark.property
@given(invoices=_invoices, range_pair=_range_pairs)
def test_monthly_buckets_only_contain_in_range_months(
    invoices: List[dict], range_pair: Tuple[date, date]
) -> None:
    """Every (year, month) key returned must contain at least one in-range invoice."""
    frm, to = range_pair
    buckets = monthly_total(invoices, frm, to)

    if frm > to:
        assert buckets == OrderedDict()
        return

    for (year, month), amount in buckets.items():
        # The bucket key must correspond to at least one invoice that
        # actually lies in ``[frm, to]`` and shares the same year/month.
        matching = [
            inv
            for inv in invoices
            if frm <= inv["NGAYLAP"] <= to
            and inv["NGAYLAP"].year == year
            and inv["NGAYLAP"].month == month
        ]
        assert matching, f"bucket ({year}, {month}) has no in-range invoices"
        assert amount == sum(
            (Decimal(inv["TONGTIEN"]) for inv in matching), Decimal("0")
        )


@pytest.mark.property
@given(
    invoices=_invoices,
    frm=_dates,
    delta=st.integers(min_value=1, max_value=3650),
)
def test_inverted_range_returns_zero_and_empty(
    invoices: List[dict], frm: date, delta: int
) -> None:
    """``frm > to`` yields ``Decimal('0')`` and an empty mapping."""
    # Construct ``to`` strictly less than ``frm`` (skip days that would
    # fall before the minimum supported date).
    if (frm - _MIN_DATE).days < delta:
        # Cannot build an earlier ``to``; skip this example.
        return
    to = frm - timedelta(days=delta)
    assert to < frm

    assert daily_total(invoices, frm, to) == Decimal("0")
    assert monthly_total(invoices, frm, to) == OrderedDict()
