"""Unit tests for ``BillingTimer.run`` (task 7.3).

The run loop is exercised with fully synthetic dependencies so each test
runs deterministically without a real event loop, database, Socket.IO
server or :class:`SessionManager`.

The injected ``time_func`` and ``sleep_func`` give the test full control
over the virtual clock; the loop is driven exactly N ticks by configuring
the fake sleep to call :meth:`BillingTimer.cancel` after the required
number of iterations.

Validates: Requirements 6.3, 6.5, 6.6, 9.2, 9.3, 9.6.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, Callable, List, Optional

import pytest

from server.app.services.billing_engine import (
    BillingTimer,
    DB_FAILURE_PAUSE_THRESHOLD,
    LOG_ACTION_DB_PAUSE,
    LOG_ACTION_PRICE_MISSING,
    LOW_TIME_REPEAT_SECONDS,
    OUT_OF_BALANCE_REASON,
    PLAYTIME_UPDATE_TICK_INTERVAL,
)


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class FakeKhachhangRepo:
    """Records ``deduct_balance`` / ``get`` calls and replays scripted results."""

    def __init__(
        self,
        *,
        balance: Decimal,
        deduct_results: Optional[List[Any]] = None,
        get_results: Optional[List[Any]] = None,
    ) -> None:
        self._balance = balance
        # ``deduct_results`` is a queue of ints (rows affected) or
        # exception instances.  When exhausted, defaults to 1 (success).
        self._deduct_results = list(deduct_results or [])
        self._get_results = list(get_results or [])
        self.deduct_calls: List[tuple[int, Decimal, Decimal]] = []
        self.get_calls: List[int] = []

    async def deduct_balance(
        self, makhachhang: int, previous: Decimal, delta: Decimal
    ) -> int:
        self.deduct_calls.append((makhachhang, previous, delta))
        if self._deduct_results:
            value = self._deduct_results.pop(0)
            if isinstance(value, BaseException):
                raise value
            if value == 1:
                self._balance = previous - delta
            return int(value)
        # Default: succeed.
        self._balance = previous - delta
        return 1

    async def get(self, makhachhang: int) -> Any:
        self.get_calls.append(makhachhang)
        if self._get_results:
            value = self._get_results.pop(0)
            if isinstance(value, BaseException):
                raise value
            return value
        return SimpleNamespace(sodu=self._balance)


class FakeBanggiaRepo:
    """Returns scripted price-book rows or a fixed sentinel."""

    def __init__(self, *, results: Optional[List[Any]] = None) -> None:
        # When ``results`` is exhausted the next lookup defaults to a
        # truthy sentinel so the loop treats the price book as present.
        self._results = list(results or [])
        self.calls: List[tuple[str, str, Any]] = []

    async def find_applicable(self, loaimay: str, loaingay: str, at: Any) -> Any:
        self.calls.append((loaimay, loaingay, at))
        if self._results:
            value = self._results.pop(0)
            if isinstance(value, BaseException):
                raise value
            return value
        return SimpleNamespace(dongiagio=Decimal("6000"))


class FakeRealtimeServer:
    """Captures every emit call without performing any I/O."""

    def __init__(self) -> None:
        self.machine_emits: List[tuple[int, str, dict]] = []
        self.operator_emits: List[tuple[str, dict]] = []

    async def emit_to_machine(self, mamay: int, event: str, data: dict) -> None:
        self.machine_emits.append((int(mamay), event, dict(data)))

    async def emit_to_operators(self, event: str, data: dict) -> None:
        self.operator_emits.append((event, dict(data)))


class FakeLogService:
    """Captures every ``append`` call so tests can assert on log rows."""

    def __init__(self) -> None:
        self.entries: List[dict] = []

    async def append(
        self,
        *,
        action: str,
        target_type: Any,
        target_id: Any,
        actor: dict,
        details: Optional[dict] = None,
    ) -> int:
        self.entries.append(
            {
                "action": action,
                "target_type": target_type,
                "target_id": target_id,
                "actor": dict(actor),
                "details": dict(details) if details is not None else {},
            }
        )
        return len(self.entries)


class FakeSessionManager:
    """Records ``end`` invocations triggered by the run loop."""

    def __init__(self) -> None:
        self.end_calls: List[tuple[int, str]] = []

    async def end(self, maphien: int, reason: str) -> None:
        self.end_calls.append((int(maphien), str(reason)))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _make_clock(start: datetime) -> Callable[[], datetime]:
    """Return a clock that advances by 1 second each call."""
    state = {"now": start}

    def _now() -> datetime:
        current = state["now"]
        state["now"] = current + timedelta(seconds=1)
        return current

    return _now


def _scripted_sleep(timer: BillingTimer, ticks: int) -> Callable[[float], Any]:
    """Cancel the timer once ``ticks`` body iterations have completed.

    ``run`` checks ``_cancelled`` *after* awaiting the sleep, so cancelling
    on call ``ticks + 1`` lets exactly ``ticks`` full iterations execute
    before the loop exits.
    """
    state = {"count": 0}

    async def _sleep(seconds: float) -> None:
        state["count"] += 1
        if state["count"] > ticks:
            timer.cancel()

    return _sleep


def _build(
    *,
    repos: Any,
    realtime: FakeRealtimeServer,
    log: FakeLogService,
    sm: FakeSessionManager,
    banggia: FakeBanggiaRepo,
    dongiagio: Decimal,
    balance: Decimal,
    clock_start: Optional[datetime] = None,
) -> BillingTimer:
    return BillingTimer(
        maphien=42,
        makhachhang=7,
        mamay=3,
        dongiagio=dongiagio,
        balance_initial=balance,
        repos=repos,
        realtime_server=realtime,
        log_service=log,
        session_manager_ref=sm,
        banggia_repo=banggia,
        time_func=_make_clock(
            clock_start or datetime(2025, 1, 6, 12, 0, 0, tzinfo=timezone.utc)
        ),
        # ``sleep_func`` is replaced per-test before ``run`` starts.
        sleep_func=lambda _s: asyncio.sleep(0),
    )


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Construction guards
# ---------------------------------------------------------------------------
class TestConstruction:
    def test_rejects_non_decimal_dongiagio(self) -> None:
        with pytest.raises(TypeError):
            BillingTimer(
                maphien=1,
                makhachhang=1,
                mamay=1,
                dongiagio=10000,  # type: ignore[arg-type]
                balance_initial=Decimal("100"),
                repos=SimpleNamespace(),
                realtime_server=FakeRealtimeServer(),
                log_service=FakeLogService(),
                session_manager_ref=FakeSessionManager(),
                banggia_repo=FakeBanggiaRepo(),
            )

    def test_rejects_non_positive_dongiagio(self) -> None:
        with pytest.raises(ValueError):
            BillingTimer(
                maphien=1,
                makhachhang=1,
                mamay=1,
                dongiagio=Decimal("0"),
                balance_initial=Decimal("100"),
                repos=SimpleNamespace(),
                realtime_server=FakeRealtimeServer(),
                log_service=FakeLogService(),
                session_manager_ref=FakeSessionManager(),
                banggia_repo=FakeBanggiaRepo(),
            )

    def test_cancel_is_idempotent(self) -> None:
        timer = _build(
            repos=SimpleNamespace(khachhang=FakeKhachhangRepo(balance=Decimal("100"))),
            realtime=FakeRealtimeServer(),
            log=FakeLogService(),
            sm=FakeSessionManager(),
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=Decimal("100"),
        )
        timer.cancel()
        timer.cancel()
        assert timer.cancelled is True


# ---------------------------------------------------------------------------
# playtime_update cadence (Req 6.3)
# ---------------------------------------------------------------------------
class TestPlaytimeUpdateCadence:
    def test_emits_every_five_ticks(self) -> None:
        khachhang = FakeKhachhangRepo(balance=Decimal("100000"))
        realtime = FakeRealtimeServer()
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=realtime,
            log=FakeLogService(),
            sm=FakeSessionManager(),
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=Decimal("100000"),
        )
        timer._sleep_func = _scripted_sleep(timer, ticks=15)
        _run(timer.run())

        playtime_emits = [e for e in realtime.machine_emits if e[1] == "playtime_update"]
        assert len(playtime_emits) == 3  # ticks 5, 10, 15

        # The protocol schema requires these exact keys; the loop must
        # respect them so ``codec.decode`` accepts the message.
        for mamay, _event, payload in playtime_emits:
            assert mamay == 3
            assert set(payload.keys()) == {"maphien", "elapsed_minutes", "remaining_balance"}
            assert payload["maphien"] == 42

    def test_does_not_emit_before_first_five_ticks(self) -> None:
        khachhang = FakeKhachhangRepo(balance=Decimal("100000"))
        realtime = FakeRealtimeServer()
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=realtime,
            log=FakeLogService(),
            sm=FakeSessionManager(),
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=Decimal("100000"),
        )
        timer._sleep_func = _scripted_sleep(timer, ticks=4)
        _run(timer.run())

        assert [e for e in realtime.machine_emits if e[1] == "playtime_update"] == []

    def test_each_tick_runs_one_compare_and_swap(self) -> None:
        khachhang = FakeKhachhangRepo(balance=Decimal("100000"))
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=FakeRealtimeServer(),
            log=FakeLogService(),
            sm=FakeSessionManager(),
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=Decimal("100000"),
        )
        timer._sleep_func = _scripted_sleep(timer, ticks=10)
        _run(timer.run())
        assert len(khachhang.deduct_calls) == 10
        # Each call uses the prior balance as the CAS check value (Req 9.3).
        rate = BillingTimer.per_second_rate(Decimal("6000"))
        for i, (cust, prev, delta) in enumerate(khachhang.deduct_calls):
            assert cust == 7
            assert delta == rate
            assert prev == Decimal("100000") - rate * i


# ---------------------------------------------------------------------------
# low_time_warning emission (Req 6.5)
# ---------------------------------------------------------------------------
class TestLowTimeWarning:
    def test_emits_on_transition_into_window(self) -> None:
        # Pick a balance that yields exactly 5 minutes of remaining play
        # time at 6000 VND / hour: 6000 * (5/60) = 500.
        khachhang = FakeKhachhangRepo(balance=Decimal("500"))
        realtime = FakeRealtimeServer()
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=realtime,
            log=FakeLogService(),
            sm=FakeSessionManager(),
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=Decimal("500"),
        )
        timer._sleep_func = _scripted_sleep(timer, ticks=2)
        _run(timer.run())

        low_emits = [e for e in realtime.machine_emits if e[1] == "low_time_warning"]
        # Exactly one warning on transition; the second tick is still
        # within the 60 s repeat window so no further emission happens.
        assert len(low_emits) == 1
        _mamay, _event, payload = low_emits[0]
        assert set(payload.keys()) == {"remaining_minutes", "remaining_balance"}
        # The deduction runs before the predicate is evaluated, so the
        # reported value reflects the post-tick balance and is guaranteed
        # to fall inside the (0, 5] window.
        assert 0 < payload["remaining_minutes"] <= 5

    def test_re_emits_after_sixty_seconds(self) -> None:
        # Hold the balance steady so the window stays open.  The repeat
        # path is gated by the injected clock, not by the tick counter.
        khachhang = FakeKhachhangRepo(balance=Decimal("500"))
        realtime = FakeRealtimeServer()
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=realtime,
            log=FakeLogService(),
            sm=FakeSessionManager(),
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=Decimal("500"),
        )
        timer._sleep_func = _scripted_sleep(timer, ticks=LOW_TIME_REPEAT_SECONDS + 2)
        _run(timer.run())

        low_emits = [e for e in realtime.machine_emits if e[1] == "low_time_warning"]
        # First emit on transition, second when 60 s have elapsed.
        assert len(low_emits) >= 2

    def test_no_emit_when_not_in_window(self) -> None:
        # 50 000 VND at 6000 VND/h => 500 minutes remaining (>> 5).
        khachhang = FakeKhachhangRepo(balance=Decimal("50000"))
        realtime = FakeRealtimeServer()
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=realtime,
            log=FakeLogService(),
            sm=FakeSessionManager(),
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=Decimal("50000"),
        )
        timer._sleep_func = _scripted_sleep(timer, ticks=10)
        _run(timer.run())

        assert [e for e in realtime.machine_emits if e[1] == "low_time_warning"] == []


# ---------------------------------------------------------------------------
# DB pause branch (3 consecutive failures)
# ---------------------------------------------------------------------------
class TestDbPause:
    def test_pauses_after_three_consecutive_failures(self) -> None:
        khachhang = FakeKhachhangRepo(
            balance=Decimal("10000"),
            deduct_results=[RuntimeError("db down"), RuntimeError("db down"), RuntimeError("db down")],
        )
        log = FakeLogService()
        realtime = FakeRealtimeServer()
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=realtime,
            log=log,
            sm=FakeSessionManager(),
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=Decimal("10000"),
        )
        timer._sleep_func = _scripted_sleep(timer, ticks=5)
        _run(timer.run())

        # Three failed deduct attempts, then the timer pauses and stops
        # calling ``deduct_balance`` even though the loop continues to tick.
        assert len(khachhang.deduct_calls) == DB_FAILURE_PAUSE_THRESHOLD

        pause_logs = [e for e in log.entries if e["action"] == LOG_ACTION_DB_PAUSE]
        assert len(pause_logs) == 1
        assert pause_logs[0]["target_type"] == "PHIENCHOI"
        assert pause_logs[0]["target_id"] == 42
        assert pause_logs[0]["actor"]["type"] == "SYSTEM"

    def test_consecutive_counter_resets_on_success(self) -> None:
        khachhang = FakeKhachhangRepo(
            balance=Decimal("10000"),
            deduct_results=[RuntimeError("db down"), RuntimeError("db down"), 1, RuntimeError("db down"), 1],
        )
        log = FakeLogService()
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=FakeRealtimeServer(),
            log=log,
            sm=FakeSessionManager(),
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=Decimal("10000"),
        )
        timer._sleep_func = _scripted_sleep(timer, ticks=5)
        _run(timer.run())

        # Failures are interleaved with successes; the threshold is never
        # reached and no pause log is written.
        assert [e for e in log.entries if e["action"] == LOG_ACTION_DB_PAUSE] == []


# ---------------------------------------------------------------------------
# Missing BANGGIA branch (Req 9.6)
# ---------------------------------------------------------------------------
class TestMissingPrice:
    def test_pauses_deduction_and_logs_once(self) -> None:
        khachhang = FakeKhachhangRepo(balance=Decimal("10000"))
        # Every lookup returns ``None`` (missing row).
        banggia = FakeBanggiaRepo(results=[None, None, None, None])
        log = FakeLogService()
        realtime = FakeRealtimeServer()
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=realtime,
            log=log,
            sm=FakeSessionManager(),
            banggia=banggia,
            dongiagio=Decimal("6000"),
            balance=Decimal("10000"),
        )
        timer._sleep_func = _scripted_sleep(timer, ticks=4)
        _run(timer.run())

        # No deduction must occur once the price-missing pause is set.
        assert khachhang.deduct_calls == []

        price_logs = [
            e for e in log.entries if e["action"] == LOG_ACTION_PRICE_MISSING
        ]
        assert len(price_logs) == 1  # exactly one log row even across many ticks
        assert price_logs[0]["target_id"] == 42

        # Operator namespace receives a notification.
        assert any(
            event == "notification" for event, _data in realtime.operator_emits
        )


# ---------------------------------------------------------------------------
# Out-of-balance termination (Req 6.6)
# ---------------------------------------------------------------------------
class TestOutOfBalance:
    def test_calls_session_manager_end_when_balance_hits_zero(self) -> None:
        # Balance equals the per-second rate, so exactly one tick depletes
        # the balance and the next iteration must terminate the session.
        rate = BillingTimer.per_second_rate(Decimal("6000"))
        khachhang = FakeKhachhangRepo(balance=rate)
        sm = FakeSessionManager()
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=FakeRealtimeServer(),
            log=FakeLogService(),
            sm=sm,
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=rate,
        )
        # Allow up to 5 ticks; the loop will exit early on out-of-balance.
        timer._sleep_func = _scripted_sleep(timer, ticks=5)
        _run(timer.run())

        assert sm.end_calls == [(42, OUT_OF_BALANCE_REASON)]
        assert timer.cancelled is True

    def test_does_not_end_before_balance_reaches_zero(self) -> None:
        khachhang = FakeKhachhangRepo(balance=Decimal("100000"))
        sm = FakeSessionManager()
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=FakeRealtimeServer(),
            log=FakeLogService(),
            sm=sm,
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=Decimal("100000"),
        )
        timer._sleep_func = _scripted_sleep(timer, ticks=10)
        _run(timer.run())

        assert sm.end_calls == []


# ---------------------------------------------------------------------------
# CAS miss handling (Req 9.2 / 9.3)
# ---------------------------------------------------------------------------
class TestCompareAndSwapMiss:
    def test_cas_miss_refreshes_balance_and_continues(self) -> None:
        # First deduct returns 0 (CAS miss) — caller refreshed via ``get``.
        # Second deduct succeeds with the refreshed balance.
        khachhang = FakeKhachhangRepo(
            balance=Decimal("10000"),
            deduct_results=[0, 1],
            get_results=[SimpleNamespace(sodu=Decimal("9999"))],
        )
        timer = _build(
            repos=SimpleNamespace(khachhang=khachhang),
            realtime=FakeRealtimeServer(),
            log=FakeLogService(),
            sm=FakeSessionManager(),
            banggia=FakeBanggiaRepo(),
            dongiagio=Decimal("6000"),
            balance=Decimal("10000"),
        )
        timer._sleep_func = _scripted_sleep(timer, ticks=2)
        _run(timer.run())

        assert khachhang.get_calls == [7]
        # Second deduct call uses the refreshed previous balance.
        assert len(khachhang.deduct_calls) == 2
        assert khachhang.deduct_calls[1][1] == Decimal("9999")
