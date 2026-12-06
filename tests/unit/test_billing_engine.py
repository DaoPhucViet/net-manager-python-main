"""Unit tests for ``server.app.services.billing_engine``.

Covers the three pure helpers introduced by task 7.1:

* :meth:`BillingTimer.per_second_rate` - hourly to per-second conversion
  rounded to 4 dp.
* :meth:`BillingTimer.remaining_minutes` - integer minutes still affordable
  at the frozen rate.
* :meth:`BillingTimer.is_low_time` - threshold predicate for the
  ``low_time_warning`` message.

These are *example* tests; the matching property test (Property 10:
Low-time warning predicate) lives next to the engine under
``tests/property/`` and is delivered by task 7.2.

Requirements: 6.5, 9.1.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from server.app.services.billing_engine import (
    BillingTimer,
    LOW_TIME_THRESHOLD_MINUTES,
)


# ---------------------------------------------------------------------------
# per_second_rate
# ---------------------------------------------------------------------------


class TestPerSecondRate:
    """``DONGIAGIO / 3600`` quantised to 4 dp."""

    def test_typical_rate(self) -> None:
        # 10 000 VND / hour -> 2.7778 VND / second
        assert BillingTimer.per_second_rate(Decimal("10000")) == Decimal(
            "2.7778"
        )

    def test_evenly_divisible_rate(self) -> None:
        # 3600 / 3600 = 1.0000 with no rounding needed.
        assert BillingTimer.per_second_rate(Decimal("3600")) == Decimal(
            "1.0000"
        )

    def test_zero_rate(self) -> None:
        assert BillingTimer.per_second_rate(Decimal("0")) == Decimal(
            "0.0000"
        )

    def test_result_is_quantised_to_four_dp(self) -> None:
        # ``-exponent`` is 4 for any quantised Decimal regardless of
        # whether the result has trailing zeros.
        rate = BillingTimer.per_second_rate(Decimal("12345"))
        assert -rate.as_tuple().exponent == 4

    def test_rounding_is_half_up(self) -> None:
        # 1 / 3600 = 0.0002777... -> rounds to 0.0003.
        assert BillingTimer.per_second_rate(Decimal("1")) == Decimal(
            "0.0003"
        )

    def test_rejects_float(self) -> None:
        with pytest.raises(TypeError):
            BillingTimer.per_second_rate(10000.0)  # type: ignore[arg-type]

    def test_rejects_int(self) -> None:
        with pytest.raises(TypeError):
            BillingTimer.per_second_rate(10000)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# remaining_minutes
# ---------------------------------------------------------------------------


class TestRemainingMinutes:
    """``floor(balance / (dongiagio / 60))``."""

    def test_one_hour_at_six_thousand(self) -> None:
        # 6000 / (6000 / 60) = 6000 / 100 = 60 minutes.
        assert (
            BillingTimer.remaining_minutes(
                Decimal("6000"), Decimal("6000")
            )
            == 60
        )

    def test_floor_truncates_partial_minute(self) -> None:
        # 250 / (6000/60) = 250 / 100 = 2.5 -> floor = 2.
        assert (
            BillingTimer.remaining_minutes(
                Decimal("250"), Decimal("6000")
            )
            == 2
        )

    def test_below_one_minute(self) -> None:
        # 50 / 100 = 0.5 -> floor = 0.
        assert (
            BillingTimer.remaining_minutes(
                Decimal("50"), Decimal("6000")
            )
            == 0
        )

    def test_zero_balance(self) -> None:
        assert (
            BillingTimer.remaining_minutes(
                Decimal("0"), Decimal("6000")
            )
            == 0
        )

    def test_negative_balance_clamped_to_zero(self) -> None:
        assert (
            BillingTimer.remaining_minutes(
                Decimal("-1"), Decimal("6000")
            )
            == 0
        )

    def test_high_rate_high_balance(self) -> None:
        # 500 000 / (12 000 / 60) = 500 000 / 200 = 2 500 minutes.
        assert (
            BillingTimer.remaining_minutes(
                Decimal("500000"), Decimal("12000")
            )
            == 2500
        )

    def test_rejects_zero_dongiagio(self) -> None:
        with pytest.raises(ValueError):
            BillingTimer.remaining_minutes(Decimal("100"), Decimal("0"))

    def test_rejects_negative_dongiagio(self) -> None:
        with pytest.raises(ValueError):
            BillingTimer.remaining_minutes(
                Decimal("100"), Decimal("-1")
            )

    def test_rejects_float_balance(self) -> None:
        with pytest.raises(TypeError):
            BillingTimer.remaining_minutes(
                100.0, Decimal("6000")  # type: ignore[arg-type]
            )

    def test_rejects_float_dongiagio(self) -> None:
        with pytest.raises(TypeError):
            BillingTimer.remaining_minutes(
                Decimal("100"), 6000.0  # type: ignore[arg-type]
            )


# ---------------------------------------------------------------------------
# is_low_time
# ---------------------------------------------------------------------------


class TestIsLowTime:
    """Predicate: ``0 < remaining_minutes <= 5``."""

    @pytest.mark.parametrize("minutes", [1, 2, 3, 4, 5])
    def test_true_inside_window(self, minutes: int) -> None:
        assert BillingTimer.is_low_time(minutes) is True

    def test_false_at_zero(self) -> None:
        # Out-of-balance terminations are handled by the SODU<=0 branch,
        # not by ``low_time_warning``; zero must therefore be False.
        assert BillingTimer.is_low_time(0) is False

    def test_false_above_window(self) -> None:
        assert BillingTimer.is_low_time(6) is False

    def test_false_for_negative(self) -> None:
        assert BillingTimer.is_low_time(-1) is False

    def test_threshold_constant_is_five(self) -> None:
        # Locks the documented 5-minute threshold from Requirement 6.5.
        assert LOW_TIME_THRESHOLD_MINUTES == 5
