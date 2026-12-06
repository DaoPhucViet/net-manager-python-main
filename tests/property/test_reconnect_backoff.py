"""Property test for the client-side reconnect backoff schedule.

Covers task 5.8 of the ``game-cafe-system-revamp`` spec.

**Property 3: Reconnect backoff schedule**

For any positive attempt ``n``::

    reconnect_delay(n) == clamp(2 * 2**(n-1), 2, 30)

This is the exponential-backoff formula specified in task 5.7 (Req 4.6)
and implemented by :func:`client.app.socket.client.reconnect_delay`.
The property test below uses Hypothesis to generate attempt numbers and
verifies the helper matches the formula exactly across the full integer
range, including the saturation regime where ``2 * 2**(n-1)`` exceeds
the upper bound of 30 seconds.

**Validates: Requirements 4.6**
"""
from __future__ import annotations

import pytest
from hypothesis import given, strategies as st

from client.app.socket.client import reconnect_delay


_MIN_DELAY = 2
_MAX_DELAY = 30


def _expected_delay(attempt: int) -> int:
    """Reference implementation: ``clamp(2 * 2**(n-1), 2, 30)``.

    Defined independently of the production helper so the property test
    actually compares two implementations rather than tautologically
    re-deriving the same expression.
    """
    raw = 2 * (2 ** (attempt - 1))
    if raw < _MIN_DELAY:
        return _MIN_DELAY
    if raw > _MAX_DELAY:
        return _MAX_DELAY
    return raw


# Hypothesis strategy: positive attempt numbers.  The upper bound is
# generous enough to drive the helper deep into the saturation regime
# (``n >= 5`` already saturates at 30s) without producing absurdly large
# integers that slow shrinking.
_ATTEMPT_STRATEGY = st.integers(min_value=1, max_value=200)


@pytest.mark.property
@given(attempt=_ATTEMPT_STRATEGY)
def test_reconnect_delay_matches_clamp_formula(attempt: int) -> None:
    """``reconnect_delay(n)`` must equal ``clamp(2 * 2**(n-1), 2, 30)``."""
    assert reconnect_delay(attempt) == _expected_delay(attempt)


@pytest.mark.property
@given(attempt=_ATTEMPT_STRATEGY)
def test_reconnect_delay_within_bounds(attempt: int) -> None:
    """Every emitted delay must lie in the inclusive interval ``[2, 30]``."""
    delay = reconnect_delay(attempt)
    assert _MIN_DELAY <= delay <= _MAX_DELAY


@pytest.mark.property
@given(attempt=_ATTEMPT_STRATEGY)
def test_reconnect_delay_is_monotonic_until_cap(attempt: int) -> None:
    """The schedule is non-decreasing: ``delay(n) <= delay(n + 1)``."""
    assert reconnect_delay(attempt) <= reconnect_delay(attempt + 1)
