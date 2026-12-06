"""Realtime server-side billing engine.

This module hosts :class:`BillingTimer`, the per-session coroutine that owns
authoritative billing for an :class:`ActiveSession`.

Task 7.1 ships the three pure helpers used both by the run loop and by the
dashboard:

* :py:meth:`BillingTimer.per_second_rate`
* :py:meth:`BillingTimer.remaining_minutes`
* :py:meth:`BillingTimer.is_low_time`

Task 7.3 ships the instance-bound :py:meth:`BillingTimer.run` coroutine
together with :py:meth:`BillingTimer.cancel` and the constructor that wires
the dependencies (repositories, realtime server, log service, session
manager) the loop needs to do its work.

Requirements
------------
* 6.3 - emit ``playtime_update`` at most once every 5 seconds.
* 6.5 - emit ``low_time_warning`` on transition into the
  ``0 < remaining_minutes <= 5`` window and re-emit every 60 seconds.
* 6.6 - trigger a forced session end within 2 seconds of ``SODU <= 0``.
* 9.1 - per-second rate is ``DONGIAGIO / 3600`` from ``BANGGIA``.
* 9.2 - deduct from ``KHACHHANG.SODU`` server-side at most every 5 seconds.
* 9.3 - never use client-reported values to decide deductions.
* 9.6 - on a missing ``BANGGIA`` row, pause deduction, log
  ``BILLING_PRICE_MISSING`` once and notify the operator namespace.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, time as _time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Awaitable, Callable, Optional


# Quantum used to round the per-second rate to four decimal places.
# ``DONGIAGIO`` is stored as VND in ``BANGGIA`` so four decimals is enough
# precision for a one-second tick without losing a fraction of a dong over
# a 24-hour session.
_PER_SECOND_QUANTUM = Decimal("0.0001")

# Threshold (in minutes) below which the engine emits ``low_time_warning``.
LOW_TIME_THRESHOLD_MINUTES = 5

# Cadence parameters used by ``BillingTimer.run``.
PLAYTIME_UPDATE_TICK_INTERVAL = 5
LOW_TIME_REPEAT_SECONDS = 60
DB_FAILURE_PAUSE_THRESHOLD = 3

# Reason string passed to ``SessionManager.end`` when the session terminates
# because the customer's balance dropped to zero or below.
OUT_OF_BALANCE_REASON = "out_of_balance"

# Activity-log action names used by the run loop.  Centralised here so that
# tests and downstream services can refer to the same constants.
LOG_ACTION_DB_PAUSE = "BILLING_DB_PAUSE"
LOG_ACTION_PRICE_MISSING = "BILLING_PRICE_MISSING"


def _default_loaingay(at: datetime) -> str:
    """Default day-type resolver used when the caller does not inject one.

    Returns ``"CUỐI TUẦN"`` for Saturday/Sunday and ``"NGÀY THƯỜNG"`` for
    every other weekday.  Public holidays are not modelled here; an operator
    deployment that needs holiday rates is expected to inject a custom
    ``loaingay_func`` that consults the cafe calendar.
    """
    return "CUỐI TUẦN" if at.weekday() >= 5 else "NGÀY THƯỜNG"


async def _default_sleep(seconds: float) -> None:
    """Default sleep used by the run loop when no override is injected."""
    await asyncio.sleep(seconds)


def _default_time() -> datetime:
    """Default clock used by the run loop when no override is injected."""
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class _PlaytimePayload:
    """Frozen payload helper - documents the shape of ``playtime_update``."""

    maphien: int
    elapsed_minutes: int
    remaining_balance: float

    def to_dict(self) -> dict:
        return {
            "maphien": int(self.maphien),
            "elapsed_minutes": int(self.elapsed_minutes),
            "remaining_balance": float(self.remaining_balance),
        }


class BillingTimer:
    """One coroutine per :class:`ActiveSession`.

    ``BillingTimer.run`` is the canonical owner of the per-second tick loop
    described in the design's billing-engine section.  Dependencies are
    injected to keep the loop fully testable without spinning up the
    realtime server, the database or a real :class:`SessionManager`.

    Parameters
    ----------
    maphien:
        ``PHIENCHOI.MAPHIEN`` of the active session this timer drives.
    makhachhang:
        ``KHACHHANG.MAKHACHHANG`` of the customer being billed.
    mamay:
        ``MAYTRAM.MAMAY`` of the machine hosting the session - used as the
        Socket.IO room for ``playtime_update`` / ``low_time_warning`` emits.
    dongiagio:
        Frozen ``PHIENCHOI.DONGIAGIO`` (VND/hour).  Captured at session
        start by :class:`SessionManager`; never re-read mid-session even if
        ``BANGGIA`` is updated (Req 9.4).
    balance_initial:
        Customer balance at the moment the session started.  Kept in sync
        with the database via the compare-and-swap deduction so that the
        loop never needs to round-trip a full ``SELECT`` per tick.
    repos:
        Object exposing ``repos.khachhang`` with the ``deduct_balance`` and
        ``get`` methods of :class:`KhachhangRepo`.  In production callers
        pass a small bundle dataclass; tests pass a ``SimpleNamespace``.
    realtime_server:
        Object exposing ``emit_to_machine(mamay, event, data)`` and
        ``emit_to_operators(event, data)``.  In production this is the
        :class:`RealtimeServer` from :mod:`server.app.socket.server`.
    log_service:
        :class:`server.app.services.log_service.LogService` instance used
        to write ``BILLING_DB_PAUSE`` and ``BILLING_PRICE_MISSING`` rows.
    session_manager_ref:
        Object exposing ``end(maphien, reason)``.  The reference is
        injected (rather than imported directly) to break the circular
        ``SessionManager``-to-``BillingTimer`` dependency.
    banggia_repo:
        Object exposing ``find_applicable(loaimay, loaingay, at)`` used to
        verify mid-session that the price book still has a row for this
        machine type, day type and time-of-day.  Returning ``None`` causes
        the loop to pause deduction per Req 9.6.
    loaimay:
        Machine type used when looking up the live ``BANGGIA`` row.
        Defaults to ``"THƯỜNG"`` to match the existing schema.
    loaingay_func:
        Optional callable mapping a :class:`datetime` to a day-type label.
        Defaults to :func:`_default_loaingay` (weekday vs weekend).
    time_func:
        Clock injected for testability.  Defaults to a UTC ``now``.
    sleep_func:
        Async sleep injected for testability.  Defaults to
        :func:`asyncio.sleep`.
    """

    # ------------------------------------------------------------------
    # Pure helpers - no I/O, deterministic, suitable for property tests.
    # ------------------------------------------------------------------

    @staticmethod
    def per_second_rate(dongiagio: Decimal) -> Decimal:
        """Return the per-second deduction rate for a given hourly rate.

        The hourly rate ``DONGIAGIO`` (currency per hour) is divided by
        ``3600`` to obtain the currency-per-second amount and quantised to
        four decimal places using :data:`decimal.ROUND_HALF_UP`.

        Args:
            dongiagio: The frozen hourly rate captured at session start
                (``PHIENCHOI.DONGIAGIO``) or the live ``BANGGIA`` row.
                Must be a :class:`~decimal.Decimal` for currency safety.

        Returns:
            The per-second rate quantised to four decimal places.

        Raises:
            TypeError: ``dongiagio`` is not a :class:`Decimal`.
        """
        if not isinstance(dongiagio, Decimal):
            raise TypeError(
                "dongiagio must be a Decimal; got "
                f"{type(dongiagio).__name__}"
            )
        return (dongiagio / Decimal(3600)).quantize(
            _PER_SECOND_QUANTUM, rounding=ROUND_HALF_UP
        )

    @staticmethod
    def remaining_minutes(balance: Decimal, dongiagio: Decimal) -> int:
        """Return the integer minutes of play time the customer can afford.

        Computes ``floor(balance / (dongiagio / 60))`` using exact
        :class:`~decimal.Decimal` arithmetic.  The result is clamped to a
        non-negative integer because a negative balance only ever means
        "out of money", not "negative time".
        """
        if not isinstance(balance, Decimal):
            raise TypeError(
                "balance must be a Decimal; got "
                f"{type(balance).__name__}"
            )
        if not isinstance(dongiagio, Decimal):
            raise TypeError(
                "dongiagio must be a Decimal; got "
                f"{type(dongiagio).__name__}"
            )
        if dongiagio <= 0:
            raise ValueError("dongiagio must be strictly positive")
        if balance <= 0:
            return 0
        per_minute = dongiagio / Decimal(60)
        return int(balance // per_minute)

    @staticmethod
    def is_low_time(remaining_minutes: int) -> bool:
        """Predicate: should ``low_time_warning`` be emitted?

        Returns ``True`` iff the remaining playable minutes are within the
        ``(0, 5]`` interval defined by Requirement 6.5.
        """
        return 0 < remaining_minutes <= LOW_TIME_THRESHOLD_MINUTES

    # ------------------------------------------------------------------
    # Constructor
    # ------------------------------------------------------------------

    def __init__(
        self,
        maphien: int,
        makhachhang: int,
        mamay: int,
        dongiagio: Decimal,
        balance_initial: Decimal,
        *,
        repos: Any,
        realtime_server: Any,
        log_service: Any,
        session_manager_ref: Any,
        banggia_repo: Any,
        loaimay: str = "THƯỜNG",
        loaingay_func: Optional[Callable[[datetime], str]] = None,
        time_func: Optional[Callable[[], datetime]] = None,
        sleep_func: Optional[Callable[[float], Awaitable[None]]] = None,
    ) -> None:
        if not isinstance(dongiagio, Decimal):
            raise TypeError("dongiagio must be a Decimal")
        if not isinstance(balance_initial, Decimal):
            raise TypeError("balance_initial must be a Decimal")
        if dongiagio <= 0:
            raise ValueError("dongiagio must be strictly positive")

        self.maphien = int(maphien)
        self.makhachhang = int(makhachhang)
        self.mamay = int(mamay)
        self.dongiagio = dongiagio
        self.balance = balance_initial
        self.loaimay = str(loaimay)

        self._repos = repos
        self._realtime = realtime_server
        self._log = log_service
        self._session_manager = session_manager_ref
        self._banggia_repo = banggia_repo

        self._loaingay_func = loaingay_func or _default_loaingay
        self._time_func = time_func or _default_time
        self._sleep_func = sleep_func or _default_sleep

        # Pre-compute the per-second rate once: ``dongiagio`` is frozen for
        # the lifetime of the session (Req 9.4).
        self._rate_per_second: Decimal = self.per_second_rate(dongiagio)

        # Run-state flags.  Mutated only inside ``run`` and ``cancel``.
        self._cancelled: bool = False
        self._db_paused: bool = False
        self._db_pause_logged: bool = False
        self._consecutive_db_failures: int = 0
        self._price_paused: bool = False
        self._price_pause_logged: bool = False
        self._in_low_time: bool = False
        self._last_low_warn_at: Optional[datetime] = None
        self._elapsed_seconds: int = 0
        self._stopped_reason: Optional[str] = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def cancel(self) -> None:
        """Request the run loop to exit on the next iteration boundary.

        Idempotent: calling :meth:`cancel` more than once is a no-op.  The
        loop checks ``_cancelled`` at the top of every iteration so the
        actual exit happens at most one tick after this call.
        """
        self._cancelled = True

    @property
    def cancelled(self) -> bool:
        """Whether :meth:`cancel` has been called."""
        return self._cancelled

    @property
    def elapsed_seconds(self) -> int:
        """Number of completed ticks observed so far."""
        return self._elapsed_seconds

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------

    async def run(self) -> None:
        """Drive the per-second billing tick loop until cancelled.

        Each iteration:
        1. Sleeps for one second via the injected ``sleep_func``.
        2. Increments ``elapsed_seconds``.
        3. Verifies the live ``BANGGIA`` row still exists.  If missing,
           pauses deduction, logs ``BILLING_PRICE_MISSING`` exactly once and
           notifies the operator namespace (Req 9.6).
        4. If neither pause flag is set, attempts the compare-and-swap
           deduction against ``KHACHHANG.SODU``.  Three consecutive
           database failures pause the timer and log ``BILLING_DB_PAUSE``
           exactly once.
        5. Detects out-of-balance and ends the session with reason
           ``out_of_balance`` (Req 6.6).
        6. Emits ``low_time_warning`` on transition into the low-time
           window and re-emits every 60 seconds while the window holds
           (Req 6.5).
        7. Emits ``playtime_update`` every 5 ticks (Req 6.3).
        """
        try:
            while not self._cancelled:
                try:
                    await self._sleep_func(1)
                except asyncio.CancelledError:
                    # Graceful shutdown: a caller cancelled the underlying
                    # task, surface as a regular exit so finally blocks run.
                    return

                if self._cancelled:
                    return

                self._elapsed_seconds += 1
                now: datetime = self._time_func()

                # 1) Verify ``BANGGIA`` still has an applicable row.
                if not self._price_paused:
                    price_missing = await self._is_price_missing(now)
                    if price_missing:
                        await self._handle_price_missing()
                        # Even with deduction paused, fall through so the
                        # client still receives ``playtime_update`` with the
                        # frozen balance — the panel must keep displaying
                        # the customer's data while operators investigate.

                # 2) Deduct (when neither pause is in effect).
                if not self._price_paused and not self._db_paused:
                    await self._tick_deduct()

                # 3) Out-of-balance termination.
                if self.balance <= 0 and self._stopped_reason is None:
                    await self._end_session_out_of_balance()
                    return

                # 4) Low-time emission (transition + 60 s repeat).
                await self._maybe_emit_low_time(now)

                # 5) Periodic ``playtime_update``.
                if self._elapsed_seconds % PLAYTIME_UPDATE_TICK_INTERVAL == 0:
                    await self._emit_playtime_update()
        except asyncio.CancelledError:
            return

    # ------------------------------------------------------------------
    # Branch helpers
    # ------------------------------------------------------------------

    async def _tick_deduct(self) -> None:
        """Run a single compare-and-swap deduction against ``KHACHHANG``.

        - Success (1 row affected): decrement local ``balance`` mirror and
          reset the consecutive-failure counter.
        - CAS miss (0 rows): refresh ``balance`` from the database so the
          next tick uses the current value.  A miss is a benign race (e.g.
          a deposit landed between ticks); it does not count towards the
          three-strike DB-failure rule.
        - Exception: increment the failure counter.  Three consecutive
          failures pause the timer and log ``BILLING_DB_PAUSE`` once.
        """
        prev_balance = self.balance
        try:
            rows = await self._repos.khachhang.deduct_balance(
                self.makhachhang, prev_balance, self._rate_per_second
            )
        except Exception:
            self._consecutive_db_failures += 1
            if self._consecutive_db_failures >= DB_FAILURE_PAUSE_THRESHOLD:
                await self._handle_db_pause()
            return

        if rows == 1:
            self.balance = prev_balance - self._rate_per_second
            self._consecutive_db_failures = 0
            return

        # CAS miss: re-read so the next CAS uses the live value. A read
        # failure is treated identically to a deduct failure.
        try:
            refreshed = await self._repos.khachhang.get(self.makhachhang)
        except Exception:
            self._consecutive_db_failures += 1
            if self._consecutive_db_failures >= DB_FAILURE_PAUSE_THRESHOLD:
                await self._handle_db_pause()
            return

        if refreshed is not None and isinstance(refreshed.sodu, Decimal):
            self.balance = refreshed.sodu
        # Reset counter: a successful read means the database is reachable.
        self._consecutive_db_failures = 0

    async def _is_price_missing(self, now: Any) -> bool:
        """Return ``True`` if no applicable ``BANGGIA`` row exists right now."""
        try:
            loaingay = self._loaingay_func(now)
            price_row = await self._banggia_repo.find_applicable(
                self.loaimay, loaingay, now.time()
            )
            return price_row is None
        except Exception:
            return False

    async def _handle_price_missing(self) -> None:
        """Pause deduction and emit / log the price-missing branch (once)."""
        self._price_paused = True
        if self._price_pause_logged:
            return
        self._price_pause_logged = True
        await self._safe_log(
            action=LOG_ACTION_PRICE_MISSING,
            details={
                "maphien": self.maphien,
                "mamay": self.mamay,
                "loaimay": self.loaimay,
                "reason": "no_applicable_banggia_row",
            },
        )
        await self._safe_emit_to_operators(
            "notification",
            {
                "title": "Billing paused",
                "body": (
                    f"No active BANGGIA row for machine {self.mamay} "
                    f"(LOAIMAY={self.loaimay}); deduction paused."
                ),
                "severity": "warning",
                "mamay": self.mamay,
                "maphien": self.maphien,
            },
        )

    async def _handle_db_pause(self) -> None:
        """Pause deduction and emit / log the DB-failure branch (once)."""
        self._db_paused = True
        if self._db_pause_logged:
            return
        self._db_pause_logged = True
        await self._safe_log(
            action=LOG_ACTION_DB_PAUSE,
            details={
                "maphien": self.maphien,
                "makhachhang": self.makhachhang,
                "consecutive_failures": self._consecutive_db_failures,
                "reason": "database_unavailable",
            },
        )
        await self._safe_emit_to_operators(
            "notification",
            {
                "title": "Billing paused",
                "body": (
                    f"Database deduction failed {DB_FAILURE_PAUSE_THRESHOLD} "
                    f"times for session {self.maphien}; deduction paused."
                ),
                "severity": "error",
                "maphien": self.maphien,
            },
        )

    async def _end_session_out_of_balance(self) -> None:
        """Terminate the session via the injected ``SessionManager`` ref."""
        self._stopped_reason = OUT_OF_BALANCE_REASON
        self._cancelled = True
        try:
            result = self._session_manager.end(
                self.maphien, reason=OUT_OF_BALANCE_REASON
            )
            if asyncio.iscoroutine(result):
                await result
        except Exception:
            # The run loop's job is to ensure ``end`` is *called*; surfacing
            # the exception here would mask the out-of-balance event from
            # operators monitoring the log.  Swallow and continue exit.
            pass

    async def _maybe_emit_low_time(self, now: datetime) -> None:
        """Emit / re-emit ``low_time_warning`` per the 60 s schedule."""
        remaining = self.remaining_minutes(self.balance, self.dongiagio)
        is_low = self.is_low_time(remaining)

        if not is_low:
            self._in_low_time = False
            self._last_low_warn_at = None
            return

        should_emit = False
        if not self._in_low_time:
            # First tick inside the window — fire immediately on transition.
            self._in_low_time = True
            should_emit = True
        elif self._last_low_warn_at is None:
            should_emit = True
        else:
            delta = now - self._last_low_warn_at
            if delta.total_seconds() >= LOW_TIME_REPEAT_SECONDS:
                should_emit = True

        if not should_emit:
            return

        self._last_low_warn_at = now
        await self._safe_emit_to_machine(
            "low_time_warning",
            {
                "remaining_minutes": int(remaining),
                "remaining_balance": float(self.balance),
            },
        )

    async def _emit_playtime_update(self) -> None:
        """Emit a ``playtime_update`` to the machine's room."""
        payload = _PlaytimePayload(
            maphien=self.maphien,
            elapsed_minutes=self._elapsed_seconds // 60,
            remaining_balance=float(self.balance),
        )
        await self._safe_emit_to_machine("playtime_update", payload.to_dict())

    # ------------------------------------------------------------------
    # I/O wrappers - swallow non-fatal errors so one bad emit / log does
    # not abort the entire billing loop.
    # ------------------------------------------------------------------

    async def _safe_emit_to_machine(self, event: str, data: dict) -> None:
        try:
            await self._realtime.emit_to_machine(self.mamay, event, data)
        except Exception:
            return

    async def _safe_emit_to_operators(self, event: str, data: dict) -> None:
        try:
            await self._realtime.emit_to_operators(event, data)
        except Exception:
            return

    async def _safe_log(self, *, action: str, details: dict) -> None:
        actor = {"type": "SYSTEM", "id": None, "name": "BillingTimer"}
        try:
            await self._log.append(
                action=action,
                target_type="PHIENCHOI",
                target_id=self.maphien,
                actor=actor,
                details=details,
            )
        except Exception:
            return


__all__ = [
    "BillingTimer",
    "DB_FAILURE_PAUSE_THRESHOLD",
    "LOG_ACTION_DB_PAUSE",
    "LOG_ACTION_PRICE_MISSING",
    "LOW_TIME_REPEAT_SECONDS",
    "LOW_TIME_THRESHOLD_MINUTES",
    "OUT_OF_BALANCE_REASON",
    "PLAYTIME_UPDATE_TICK_INTERVAL",
]
