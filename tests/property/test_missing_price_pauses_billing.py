"""Property test: missing BANGGIA pauses billing exactly once.

Covers task 7.4 of the game-cafe-system-revamp spec.

**Property 21: Missing price pauses billing**

For any active session whose mid-session ``BANGGIA`` lookup returns
``None`` at some point during ``BillingTimer.run`` execution:

* the run loop performs **no further** ``deduct_balance`` calls after the
  first ``None`` lookup (deduction is paused);
* exactly **one** ``BILLING_PRICE_MISSING`` row is appended to
  ``NHATKYHETHONG`` for the lifetime of the timer, regardless of how many
  ticks the loop survives after the pause;
* exactly **one** ``notification`` is emitted on the operator namespace
  for the lifetime of the timer.

Hypothesis drives sequences of per-tick ``BANGGIA`` lookup results: an
arbitrary number of valid rows followed by a ``None`` (the mid-session
loss of the price row).  The assertions hold for every sequence in which
at least one tick observes ``None``.

The test reuses the synthetic test doubles defined alongside the run-loop
unit tests in :mod:`tests.unit.test_billing_timer_run` so both suites
share the same harness and exercise identical glue code.

**Validates: Requirements 9.6**
"""
from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from typing import List

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.billing_engine import (
    BillingTimer,
    LOG_ACTION_PRICE_MISSING,
)
from tests.unit.test_billing_timer_run import (
    FakeBanggiaRepo,
    FakeKhachhangRepo,
    FakeLogService,
    FakeRealtimeServer,
    FakeSessionManager,
    _build,
    _run,
    _scripted_sleep,
)


# A lookup result is either a valid price row (truthy) or ``None``.
_VALID_ROW = st.builds(
    lambda v: SimpleNamespace(dongiagio=Decimal(v)),
    st.integers(min_value=1000, max_value=20_000),
)


@st.composite
def _price_sequences(draw: st.DrawFn) -> tuple:
    """Generate ``(total_ticks, valid_prefix, results)`` tuples.

    ``results`` is the queue handed to :class:`FakeBanggiaRepo`:

    * the first ``valid_prefix`` entries are valid price rows,
    * the entry at index ``valid_prefix`` is ``None`` (the trigger),
    * the remainder of the queue is padded with ``None`` so that any
      additional lookups (which the loop must *not* perform) would still
      observe a missing row.

    ``valid_prefix`` is constrained to ``[0, total_ticks - 1]`` so the
    pre-condition of the property -- that the loop sees at least one
    ``None`` -- always holds.
    """
    total_ticks = draw(st.integers(min_value=1, max_value=12))
    valid_prefix = draw(st.integers(min_value=0, max_value=total_ticks - 1))
    valid_rows: List = [draw(_VALID_ROW) for _ in range(valid_prefix)]
    # Pad with an extra ``None`` per remaining tick plus a small safety
    # margin; a correct loop never reads past the first ``None``.
    none_count = (total_ticks - valid_prefix) + 4
    results = valid_rows + [None] * none_count
    return total_ticks, valid_prefix, results


# Hypothesis settings: the loop body is very small (no real I/O) but every
# example spins an asyncio event loop, so cap the example count and
# silence the slow-test health check explicitly.
_SETTINGS = settings(
    max_examples=40,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)


@pytest.mark.property
@_SETTINGS
@given(seq=_price_sequences())
def test_missing_price_pauses_deduction_and_logs_once(seq: tuple) -> None:
    """Property 21: pause + single log + single operator notification."""
    total_ticks, valid_prefix, results = seq

    # Use a generous balance so the loop never terminates on
    # out-of-balance during the pre-pause prefix.  The largest possible
    # deduction across the prefix is ``valid_prefix * (20_000 / 3600)``
    # which is at most a few cents per tick — well below the balance.
    huge_balance = Decimal("10_000_000_000")
    # ``dongiagio`` only matters for the per-second deduction; pick a
    # fixed mid-range value so the per-second rate is positive but the
    # balance never depletes within the bounded tick budget.
    dongiagio = Decimal("6000")

    khachhang = FakeKhachhangRepo(balance=huge_balance)
    banggia = FakeBanggiaRepo(results=list(results))
    log = FakeLogService()
    realtime = FakeRealtimeServer()
    sm = FakeSessionManager()

    timer = _build(
        repos=SimpleNamespace(khachhang=khachhang),
        realtime=realtime,
        log=log,
        sm=sm,
        banggia=banggia,
        dongiagio=dongiagio,
        balance=huge_balance,
    )
    timer._sleep_func = _scripted_sleep(timer, ticks=total_ticks)

    _run(timer.run())

    # 1) Deduction must stop at the first ``None`` tick.  The price check
    #    happens *before* the deduct call, so the ``None`` tick itself
    #    yields no ``deduct_balance`` invocation.
    assert len(khachhang.deduct_calls) == valid_prefix, (
        f"expected {valid_prefix} deductions before pause, "
        f"got {len(khachhang.deduct_calls)}"
    )

    # 2) BANGGIA must not be polled again once paused: the loop performs
    #    one lookup per tick until the first ``None``, and zero after.
    assert len(banggia.calls) == valid_prefix + 1, (
        f"expected {valid_prefix + 1} BANGGIA lookups, got {len(banggia.calls)}"
    )

    # 3) Exactly one BILLING_PRICE_MISSING row is appended.
    price_logs = [
        entry for entry in log.entries if entry["action"] == LOG_ACTION_PRICE_MISSING
    ]
    assert len(price_logs) == 1
    # The row must reference this session and be authored by SYSTEM so
    # operators can correlate it with the corresponding notification.
    assert price_logs[0]["target_type"] == "PHIENCHOI"
    assert price_logs[0]["target_id"] == timer.maphien
    assert price_logs[0]["actor"]["type"] == "SYSTEM"

    # 4) Exactly one operator notification is emitted.  The operator
    #    namespace receives no other events from the price-missing branch
    #    in this scenario (no DB failures occur, so no DB-pause emit).
    operator_notifications = [
        (event, data)
        for event, data in realtime.operator_emits
        if event == "notification"
    ]
    assert len(operator_notifications) == 1
    payload = operator_notifications[0][1]
    assert payload.get("maphien") == timer.maphien
    assert payload.get("mamay") == timer.mamay

    # 5) Sanity: the session was not force-ended -- the property is about
    #    pausing deduction, not terminating the session.
    assert sm.end_calls == []


@pytest.mark.property
@_SETTINGS
@given(extra_ticks=st.integers(min_value=1, max_value=20))
def test_log_and_notification_are_idempotent_across_long_runs(extra_ticks: int) -> None:
    """A persistently missing BANGGIA must not amplify logs or notifications.

    Once the loop pauses on the first ``None`` lookup, subsequent ticks
    must not retrigger the log or operator-notification side effects no
    matter how long the timer keeps ticking.
    """
    huge_balance = Decimal("10_000_000_000")
    dongiagio = Decimal("6000")

    khachhang = FakeKhachhangRepo(balance=huge_balance)
    # Every lookup returns ``None`` from the very first tick.
    banggia = FakeBanggiaRepo(results=[None] * (extra_ticks + 4))
    log = FakeLogService()
    realtime = FakeRealtimeServer()

    timer = _build(
        repos=SimpleNamespace(khachhang=khachhang),
        realtime=realtime,
        log=log,
        sm=FakeSessionManager(),
        banggia=banggia,
        dongiagio=dongiagio,
        balance=huge_balance,
    )
    timer._sleep_func = _scripted_sleep(timer, ticks=extra_ticks)

    _run(timer.run())

    # Deduction never happens because the very first lookup returns
    # ``None``.
    assert khachhang.deduct_calls == []

    price_logs = [
        entry for entry in log.entries if entry["action"] == LOG_ACTION_PRICE_MISSING
    ]
    assert len(price_logs) == 1

    operator_notifications = [
        (event, data)
        for event, data in realtime.operator_emits
        if event == "notification"
    ]
    assert len(operator_notifications) == 1
