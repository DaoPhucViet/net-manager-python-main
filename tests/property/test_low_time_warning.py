"""Property test for the low-time warning predicate.

Covers task 7.2 of the game-cafe-system-revamp spec.

**Property 10: Low-time warning predicate**

For any integer ``remaining_minutes``:

    BillingTimer.is_low_time(remaining_minutes) is True
        iff 0 < remaining_minutes <= 5

The predicate is the gating function for ``low_time_warning`` emission in
:class:`server.app.services.billing_engine.BillingTimer`.  It must reject
zero, every negative integer and every integer strictly greater than the
five-minute threshold defined by Requirement 6.5.

**Validates: Requirements 6.5**
"""
from __future__ import annotations

import pytest
from hypothesis import given, strategies as st

from server.app.services.billing_engine import (
    LOW_TIME_THRESHOLD_MINUTES,
    BillingTimer,
)


# Use a wide-but-bounded integer range.  ``remaining_minutes`` is the
# return value of :meth:`BillingTimer.remaining_minutes`, which is bounded
# in practice by ``KHACHHANG.SODU // (DONGIAGIO / 60)``; ``int64`` is more
# than enough headroom and lets hypothesis explore both signs of zero
# crossings.
_REMAINING_MINUTES = st.integers(min_value=-(2**31), max_value=2**31 - 1)


@pytest.mark.property
@given(remaining_minutes=_REMAINING_MINUTES)
def test_is_low_time_matches_specification(remaining_minutes: int) -> None:
    """``is_low_time(m)`` must equal ``0 < m <= 5`` for every integer ``m``."""
    expected = 0 < remaining_minutes <= LOW_TIME_THRESHOLD_MINUTES

    assert BillingTimer.is_low_time(remaining_minutes) is expected


@pytest.mark.property
@given(remaining_minutes=st.integers(min_value=1, max_value=LOW_TIME_THRESHOLD_MINUTES))
def test_is_low_time_true_inside_threshold(remaining_minutes: int) -> None:
    """Every integer in ``(0, 5]`` must trigger the warning."""
    assert BillingTimer.is_low_time(remaining_minutes) is True


@pytest.mark.property
@given(remaining_minutes=st.integers(max_value=0))
def test_is_low_time_false_for_non_positive(remaining_minutes: int) -> None:
    """Zero and every negative integer must *not* trigger the warning."""
    assert BillingTimer.is_low_time(remaining_minutes) is False


@pytest.mark.property
@given(
    remaining_minutes=st.integers(
        min_value=LOW_TIME_THRESHOLD_MINUTES + 1, max_value=2**31 - 1
    )
)
def test_is_low_time_false_above_threshold(remaining_minutes: int) -> None:
    """Every integer strictly greater than 5 must *not* trigger the warning."""
    assert BillingTimer.is_low_time(remaining_minutes) is False
