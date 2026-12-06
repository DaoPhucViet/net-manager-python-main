"""Session manager for the game-cafe revamp (task 7.5).

This service is the authoritative entry point for the lifecycle of a
play session: starting one when a customer logs in, ending one when the
customer logs out / the operator forces logout / the balance hits zero.

The 6-step ``start`` transaction is documented in ``design.md`` and the
``end`` symmetric finalisation is documented next to it. This module
translates those steps into a small async API that takes plain
repositories, the realtime server, the activity-log service and a
``BillingTimer`` factory function as collaborators so it can be unit
tested without touching the database, Socket.IO or asyncio internals.

Public surface
--------------
* :meth:`SessionManager.start(makhachhang, mamay)` -> :class:`SessionStartResult`
  Performs:

    1. Re-read ``KHACHHANG.SODU`` (raise :class:`DepositRequiredError` if
       ``<= 0``).
    2. Look up the active ``BANGGIA`` row for the machine type / day
       type / time-of-day (raise :class:`PriceMissingError` if absent).
    3. Insert ``PHIENCHOI`` with the frozen ``DONGIAGIO`` (Req 9.4).
    4. Update ``MAYTRAM.TRANGTHAI = 'ĐANG SỬ DỤNG'``.
    5. Spawn a :class:`BillingTimer` coroutine via the injected factory
       and track it in :attr:`SessionManager._timers`.
    6. Append ``SESSION_START`` to ``NHATKYHETHONG``.

* :meth:`SessionManager.end(maphien, reason)` -> ``Decimal`` (final cost)
  Performs the symmetric finalisation: cancel the timer, compute
  ``TONGTHOIGIANPHUT`` and ``THANHTIEN``, finalize ``PHIENCHOI``, insert
  ``HOADON`` and ``CHITIETHOADON``, flip ``MAYTRAM.TRANGTHAI = 'TRỐNG'``,
  emit a ``logout_response`` notification on the operator namespace and
  append ``SESSION_END``.

* :meth:`SessionManager.force_end_for_machine(mamay, reason)` looks up
  the active session for ``mamay`` and ends it; returns ``None`` when no
  session is active. Used by :class:`LockController.force_logout` to
  finalise billing before the realtime ``force_logout`` is sent
  (Req 5.4, 5.5, 6.6).

* :meth:`SessionManager.active_session_for_machine(mamay)` returns the
  :class:`ActiveSession` currently bound to a machine, or ``None``.

Requirements
------------
* 7.3 - on successful login with ``SODU > 0`` create a ``PHIENCHOI`` and
  set ``MAYTRAM.TRANGTHAI = 'ĐANG SỬ DỤNG'``.
* 7.4 - if ``SODU <= 0`` no session is created (the controller turns
  this into a ``deposit_required`` reply).
* 7.8 - on logout finalize billing and return the final cost.
* 9.4 - the rate captured at session start is frozen for the lifetime of
  the session even if ``BANGGIA`` is later updated.
* 9.5 - on session end write the final ``TONGTHOIGIANPHUT``,
  ``DONGIAGIO`` and ``THANHTIEN`` to ``PHIENCHOI`` and create a matching
  ``HOADON`` row.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, time as _time, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import (
    Any,
    Awaitable,
    Callable,
    Dict,
    Mapping,
    Optional,
)


# Quantum used for currency rounding when finalising ``THANHTIEN``.
# The cafe charges in whole VND, so rounding to ``1`` matches the
# convention used by ``HOADON.TONGTIEN`` and avoids fractional drift.
_CURRENCY_QUANTUM = Decimal("1")

# Status values written to the ``MAYTRAM`` and ``PHIENCHOI`` tables.
# Centralised here to avoid stringly-typed drift across services.
MAYTRAM_STATUS_IN_USE = "ĐANG SỬ DỤNG"
MAYTRAM_STATUS_IDLE = "TRỐNG"
PHIENCHOI_STATUS_ACTIVE = "ĐANG CHƠI"
PHIENCHOI_STATUS_ENDED = "ĐÃ KẾT THÚC"

# Activity log action names. Mirrors the constants used by
# :class:`server.app.services.billing_engine.BillingTimer` so the
# ``HANHDONG`` column stays consistent.
LOG_ACTION_SESSION_START = "SESSION_START"
LOG_ACTION_SESSION_END = "SESSION_END"

# Default invoice classification fields. ``HOADON`` requires non-null
# values for these columns; the cafe's default flow is a session-only
# invoice paid in cash at the counter when the customer logs out.
HOADON_LOAIHOADON_SESSION = "PHIÊN CHƠI"
HOADON_PAYMENT_METHOD_BALANCE = "TRỪ SỐ DƯ"
HOADON_STATUS_PAID = "ĐÃ THANH TOÁN"

# ``CHITIETHOADON.LOAIMUC`` value for the play-time line item. Service
# orders use a different value handled by :class:`OrderService`.
CHITIETHOADON_LOAIMUC_SESSION = "PHIÊN CHƠI"


# ---------------------------------------------------------------------------
# Result / error types
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SessionStartResult:
    """Returned by :meth:`SessionManager.start` on success.

    Mirrors the ``SessionStart`` dataclass in ``design.md`` (Section
    "Domain dataclasses (server-side)") with ``balance`` renamed to
    ``sodu`` to match the SQL column name. ``server_time`` is included
    so callers can echo it on the ``login_response`` payload (Req 7.3).
    """

    maphien: int
    dongiagio: Decimal
    sodu: Decimal
    server_time: datetime


@dataclass(frozen=True)
class ActiveSession:
    """In-memory snapshot of a running session.

    Held in :attr:`SessionManager._active` keyed by ``mamay`` so the
    accessor ``active_session_for_machine`` is O(1). The matching
    :class:`BillingTimer` lives in :attr:`SessionManager._timers` keyed
    by the same ``mamay``.
    """

    maphien: int
    makhachhang: int
    mamay: int
    loaimay: str
    started_at: datetime
    dongiagio: Decimal


class SessionManagerError(Exception):
    """Base class for :class:`SessionManager` failures.

    Distinguishes domain failures (deposit required, machine busy,
    price missing, session not found) from generic ``Exception``s so the
    realtime dispatcher can map each one to a structured reply payload.
    """


class DepositRequiredError(SessionManagerError):
    """Raised by :meth:`SessionManager.start` when ``SODU <= 0`` (Req 7.4)."""

    def __init__(self, makhachhang: int, sodu: Decimal) -> None:
        super().__init__(
            f"Customer {makhachhang} has insufficient balance: {sodu}"
        )
        self.makhachhang = int(makhachhang)
        self.sodu = sodu


class MachineBusyError(SessionManagerError):
    """Raised by :meth:`SessionManager.start` when ``mamay`` already has a session."""

    def __init__(self, mamay: int) -> None:
        super().__init__(f"Machine {mamay} already has an active session")
        self.mamay = int(mamay)


class PriceMissingError(SessionManagerError):
    """Raised by :meth:`SessionManager.start` when ``BANGGIA`` lookup returns nothing."""

    def __init__(self, mamay: int, loaimay: str) -> None:
        super().__init__(
            f"No applicable BANGGIA row for mamay={mamay} loaimay={loaimay!r}"
        )
        self.mamay = int(mamay)
        self.loaimay = str(loaimay)


class CustomerNotFoundError(SessionManagerError):
    """Raised when ``KHACHHANG`` lookup fails on session start."""

    def __init__(self, makhachhang: int) -> None:
        super().__init__(f"Customer {makhachhang} does not exist")
        self.makhachhang = int(makhachhang)


class MachineNotFoundError(SessionManagerError):
    """Raised when ``MAYTRAM`` lookup fails on session start."""

    def __init__(self, mamay: int) -> None:
        super().__init__(f"Machine {mamay} does not exist")
        self.mamay = int(mamay)


class SessionNotFoundError(SessionManagerError):
    """Raised by :meth:`SessionManager.end` when ``maphien`` is unknown."""

    def __init__(self, maphien: int) -> None:
        super().__init__(f"Session {maphien} is not active")
        self.maphien = int(maphien)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _default_loaingay(at: datetime) -> str:
    """Return the day-type label used for ``BANGGIA`` lookups."""
    return "CUỐI TUẦN" if at.weekday() >= 5 else "NGÀY THƯỜNG"


def _default_time() -> datetime:
    """Return ``datetime.now(UTC)``; injected for testability."""
    return datetime.now(timezone.utc)


def _to_decimal(value: Any) -> Decimal:
    """Coerce an arbitrary numeric value to :class:`Decimal` safely."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        # Avoid binary float surprises by passing through ``str`` first.
        return Decimal(str(value))
    return Decimal(str(value))


# ---------------------------------------------------------------------------
# SessionManager
# ---------------------------------------------------------------------------
BillingTimerFactory = Callable[..., Any]
"""Type alias for a factory that builds a :class:`BillingTimer`-shaped object.

The factory is invoked as::

    factory(
        maphien=int,
        makhachhang=int,
        mamay=int,
        dongiagio=Decimal,
        balance_initial=Decimal,
        session_manager_ref=SessionManager,
        loaimay=str,
    )

and must return an object exposing ``run()`` (awaitable) and ``cancel()``.
This shape matches :class:`server.app.services.billing_engine.BillingTimer`.
"""


class SessionManager:
    """Authoritative server-side play-session lifecycle manager.

    Parameters
    ----------
    khachhang_repo:
        Customer repository exposing ``get(makhachhang)``.
    maytram_repo:
        Machine repository exposing ``get(mamay)`` and
        ``update_status(mamay, trangthai)``.
    banggia_repo:
        Price-book repository exposing ``find_applicable(loaimay,
        loaingay, at)``.
    phienchoi_repo:
        Session repository exposing ``insert(...)`` and
        ``finalize(...)``.
    hoadon_repo:
        Invoice repository exposing ``insert(...)``.
    chitiethoadon_repo:
        Invoice line-item repository exposing ``insert(...)``.
    log_service:
        Activity-log service used for ``SESSION_START`` /
        ``SESSION_END`` rows.
    realtime_server:
        Realtime server for emit fan-out (currently used for the
        operator-side ``session_started`` / ``session_ended``
        notifications). Optional in unit tests where emits are not
        asserted.
    billing_timer_factory:
        Callable that returns a :class:`BillingTimer`-shaped object.
        Defaults to importing the real
        :class:`~server.app.services.billing_engine.BillingTimer`
        lazily so this module remains importable without the timer.
    notification_service:
        Optional. When provided, ``end`` calls
        :meth:`NotificationService.push_balance_update` so logged-in
        clients see the post-deduction balance immediately. Tests may
        skip this dependency.
    loaingay_func:
        Day-type resolver injected for testability.
    time_func:
        Clock resolver injected for testability.
    """

    def __init__(
        self,
        khachhang_repo: Any,
        maytram_repo: Any,
        banggia_repo: Any,
        phienchoi_repo: Any,
        hoadon_repo: Any,
        chitiethoadon_repo: Any,
        log_service: Any,
        realtime_server: Optional[Any] = None,
        *,
        billing_timer_factory: Optional[BillingTimerFactory] = None,
        notification_service: Optional[Any] = None,
        loaingay_func: Optional[Callable[[datetime], str]] = None,
        time_func: Optional[Callable[[], datetime]] = None,
    ) -> None:
        self._khachhang = khachhang_repo
        self._maytram = maytram_repo
        self._banggia = banggia_repo
        self._phienchoi = phienchoi_repo
        self._hoadon = hoadon_repo
        self._chitiethoadon = chitiethoadon_repo
        self._log = log_service
        self._realtime = realtime_server
        self._notifications = notification_service

        self._loaingay = loaingay_func or _default_loaingay
        self._time = time_func or _default_time

        # Lazy default: import the real ``BillingTimer`` only when the
        # caller did not supply a factory. This keeps tests free of an
        # import-time dependency on asyncio internals.
        if billing_timer_factory is None:
            self._timer_factory = self._default_timer_factory
        else:
            self._timer_factory = billing_timer_factory

        # In-memory bookkeeping. Keyed by ``mamay`` so
        # ``active_session_for_machine`` and ``force_end_for_machine``
        # are O(1). ``_by_maphien`` is a parallel index used by
        # :meth:`end` so ``logout_request`` (which only carries the
        # session id) can find the timer to cancel.
        self._active: Dict[int, ActiveSession] = {}
        self._timers: Dict[int, Any] = {}
        self._by_maphien: Dict[int, int] = {}
        # Most recent ``HOADON`` row inserted by :meth:`end`, keyed by
        # ``maphien``. Used by :class:`ClientNamespace` to populate the
        # ``mahoadon`` field on ``logout_response`` (task 9.1, Req 7.8).
        self._last_invoice: Dict[int, int] = {}

    # ------------------------------------------------------------------
    # Default timer factory
    # ------------------------------------------------------------------
    def _default_timer_factory(self, **kwargs: Any) -> Any:
        """Construct a real :class:`BillingTimer` lazily.

        Imported inline to avoid a circular import at module load time:
        ``BillingTimer`` does not import ``SessionManager`` directly, but
        downstream wiring code that imports both modules can.
        """
        from server.app.services.billing_engine import BillingTimer

        # Build a small ``repos`` namespace satisfying the contract
        # documented on ``BillingTimer.__init__``.
        from types import SimpleNamespace

        repos = SimpleNamespace(khachhang=self._khachhang)
        return BillingTimer(
            maphien=kwargs["maphien"],
            makhachhang=kwargs["makhachhang"],
            mamay=kwargs["mamay"],
            dongiagio=kwargs["dongiagio"],
            balance_initial=kwargs["balance_initial"],
            repos=repos,
            realtime_server=self._realtime,
            log_service=self._log,
            session_manager_ref=self,
            banggia_repo=self._banggia,
            loaimay=kwargs.get("loaimay", "THƯỜNG"),
        )

    # ------------------------------------------------------------------
    # Accessors (Req 7.5 helpers)
    # ------------------------------------------------------------------
    def active_session_for_machine(self, mamay: int) -> Optional[ActiveSession]:
        """Return the :class:`ActiveSession` bound to ``mamay`` or ``None``."""
        if mamay is None:
            return None
        return self._active.get(int(mamay))

    def active_sessions(self) -> list[ActiveSession]:
        """Return a snapshot list of every running session."""
        return list(self._active.values())

    def last_invoice_for_session(self, maphien: int) -> Optional[int]:
        """Return the ``MAHOADON`` written by the most recent :meth:`end`.

        Used by :class:`ClientNamespace` to populate ``logout_response``
        without re-reading ``HOADON``. Returns ``None`` when ``end`` has
        not been called for ``maphien``.
        """
        if maphien is None:
            return None
        return self._last_invoice.get(int(maphien))

    # ------------------------------------------------------------------
    # start (Req 7.3, 7.4, 9.4)
    # ------------------------------------------------------------------
    async def start(
        self, makhachhang: int, mamay: int
    ) -> SessionStartResult:
        """Run the 6-step session-start transaction.

        Raises
        ------
        DepositRequiredError
            ``SODU <= 0`` (Req 7.4 — the controller maps this to a
            ``deposit_required`` reply).
        MachineBusyError
            ``mamay`` already has an active session in memory.
        PriceMissingError
            No applicable ``BANGGIA`` row for the machine + day type.
        CustomerNotFoundError / MachineNotFoundError
            Identifier resolution fails before the transaction proper.
        """
        makhachhang_id = int(makhachhang)
        mamay_id = int(mamay)
        now = self._time()

        if mamay_id in self._active:
            raise MachineBusyError(mamay_id)

        # ---- Step 1: re-read SODU ------------------------------------
        customer = await self._khachhang.get(makhachhang_id)
        if customer is None:
            raise CustomerNotFoundError(makhachhang_id)
        sodu = _to_decimal(customer.sodu)
        if sodu <= 0:
            raise DepositRequiredError(makhachhang_id, sodu)

        machine = await self._maytram.get(mamay_id)
        if machine is None:
            raise MachineNotFoundError(mamay_id)
        loaimay = str(machine.loaimay)

        # ---- Step 2: look up pricing ----------------------------------
        loaingay = self._loaingay(now)
        price_row = await self._banggia.find_applicable(loaimay, loaingay, now.time())
        if price_row is None:
            raise PriceMissingError(mamay_id, loaimay)
        dongiagio = _to_decimal(price_row.dongiagio)

        # ---- Step 3: insert PHIENCHOI with frozen DONGIAGIO ----------
        maphien = await self._phienchoi.insert(
            makhachhang=makhachhang_id,
            mamay=mamay_id,
            thoigianbatdau=now,
            dongiagio=dongiagio,
            trangthai=PHIENCHOI_STATUS_ACTIVE,
        )
        if maphien is None:
            # The driver did not return an inserted id - we cannot
            # proceed safely because the timer would have nothing to
            # reference and the operator would have a dangling row.
            raise SessionManagerError(
                f"PHIENCHOI insert returned no MAPHIEN for "
                f"makhachhang={makhachhang_id} mamay={mamay_id}"
            )
        maphien_id = int(maphien)

        # ---- Step 4: flip MAYTRAM.TRANGTHAI --------------------------
        await self._maytram.update_status(mamay_id, MAYTRAM_STATUS_IN_USE)

        # ---- Step 5: spawn BillingTimer ------------------------------
        timer = self._timer_factory(
            maphien=maphien_id,
            makhachhang=makhachhang_id,
            mamay=mamay_id,
            dongiagio=dongiagio,
            balance_initial=sodu,
            loaimay=loaimay,
        )

        active = ActiveSession(
            maphien=maphien_id,
            makhachhang=makhachhang_id,
            mamay=mamay_id,
            loaimay=loaimay,
            started_at=now,
            dongiagio=dongiagio,
        )
        self._active[mamay_id] = active
        self._timers[mamay_id] = timer
        self._by_maphien[maphien_id] = mamay_id

        # Schedule the run loop on the current event loop. ``run`` is a
        # coroutine that returns when ``cancel`` is called or the
        # balance hits zero, so we fire-and-forget here.
        run_method = getattr(timer, "run", None)
        if callable(run_method):
            try:
                loop = asyncio.get_running_loop()
                task = loop.create_task(self._guarded_run(timer))
                # Stash the task on the timer for tests / shutdown.
                setattr(timer, "_session_manager_task", task)
            except RuntimeError:
                # No running loop (e.g. in unit tests using a synthetic
                # factory). The factory is responsible for arranging its
                # own scheduling in that case.
                pass

        # ---- Step 6: append SESSION_START log ------------------------
        await self._log.append(
            action=LOG_ACTION_SESSION_START,
            target_type="PHIENCHOI",
            target_id=maphien_id,
            actor={
                "type": "CUSTOMER",
                "id": makhachhang_id,
                "name": str(getattr(customer, "hoten", "") or "Customer"),
            },
            details={
                "mamay": mamay_id,
                "loaimay": loaimay,
                "dongiagio": str(dongiagio),
                "sodu": str(sodu),
            },
        )

        return SessionStartResult(
            maphien=maphien_id,
            dongiagio=dongiagio,
            sodu=sodu,
            server_time=now,
        )

    # ------------------------------------------------------------------
    # end (Req 7.8, 9.5)
    # ------------------------------------------------------------------
    async def end(self, maphien: int, reason: str) -> Decimal:
        """Finalise an active session and return ``THANHTIEN``.

        Steps:
        1. Look up the in-memory session by ``maphien``.
        2. Cancel the running :class:`BillingTimer`.
        3. Re-read the persisted ``PHIENCHOI`` row to get the latest
           ``THOIGIANBATDAU`` (which may have been clamped by the DB
           driver).
        4. Compute ``elapsed`` and ``THANHTIEN`` from the session's
           frozen ``DONGIAGIO`` (Req 9.4).
        5. Finalize ``PHIENCHOI`` (``TONGTHOIGIANPHUT``, ``THANHTIEN``,
           ``TRANGTHAI = 'ĐÃ KẾT THÚC'``).
        6. Insert ``HOADON`` and a single ``CHITIETHOADON`` line for the
           play-time component.
        7. Flip ``MAYTRAM.TRANGTHAI = 'TRỐNG'``.
        8. Append the ``SESSION_END`` log entry.
        9. Drop the in-memory references.

        Raises
        ------
        SessionNotFoundError
            ``maphien`` is not currently active.
        """
        maphien_id = int(maphien)
        mamay_id = self._by_maphien.get(maphien_id)
        if mamay_id is None:
            raise SessionNotFoundError(maphien_id)
        active = self._active.get(mamay_id)
        if active is None:
            # Defensive: indices out of sync.
            raise SessionNotFoundError(maphien_id)

        timer = self._timers.get(mamay_id)
        if timer is not None:
            cancel = getattr(timer, "cancel", None)
            if callable(cancel):
                try:
                    cancel()
                except Exception:
                    # Cancellation must never block finalisation.
                    pass

        ended_at = self._time()
        # Refresh PHIENCHOI so we have authoritative start time.
        try:
            persisted = await self._phienchoi.get(maphien_id)
        except Exception:
            persisted = None
        started_at = (
            persisted.thoigianbatdau if persisted is not None else active.started_at
        )

        elapsed_seconds = max(0, int((ended_at - started_at).total_seconds()))
        # ``TONGTHOIGIANPHUT`` is stored as integer minutes - round up so
        # the cafe never undercharges for partial minutes that the
        # billing tick already deducted.
        tongthoigianphut = (elapsed_seconds + 59) // 60

        # ``THANHTIEN`` = elapsed_seconds * (DONGIAGIO / 3600), quantised
        # to whole VND. We always recompute from the frozen rate rather
        # than trusting the in-memory ``balance`` of the timer, so the
        # result lines up with the property-test contract that the rate
        # is frozen for the lifetime of the session (Req 9.4).
        thanhtien = (
            active.dongiagio * Decimal(elapsed_seconds) / Decimal(3600)
        ).quantize(_CURRENCY_QUANTUM, rounding=ROUND_HALF_UP)

        # ---- Step 5: finalize PHIENCHOI ------------------------------
        await self._phienchoi.finalize(
            maphien=maphien_id,
            thoigianketthuc=ended_at,
            tongthoigianphut=int(tongthoigianphut),
            thanhtien=thanhtien,
            trangthai=PHIENCHOI_STATUS_ENDED,
        )

        # ---- Step 6: insert HOADON + CHITIETHOADON -------------------
        zero = Decimal("0")
        mahoadon = await self._hoadon.insert(
            makhachhang=active.makhachhang,
            maphien=maphien_id,
            ngaylap=ended_at,
            tongtiengio=thanhtien,
            tongtiendichvu=zero,
            giamgia=zero,
            tongthanhtoan=thanhtien,
            phuongthucthanhtoan=HOADON_PAYMENT_METHOD_BALANCE,
            loaihoadon=HOADON_LOAIHOADON_SESSION,
            trangthai=HOADON_STATUS_PAID,
        )
        if mahoadon is not None:
            await self._chitiethoadon.insert(
                mahoadon=int(mahoadon),
                loaimuc=CHITIETHOADON_LOAIMUC_SESSION,
                soluong=int(tongthoigianphut),
                dongia=active.dongiagio,
                thanhtien=thanhtien,
                mota=(
                    f"Session {maphien_id} on machine {active.mamay} "
                    f"({elapsed_seconds}s)"
                ),
            )
            # Remember the invoice id so the client namespace can echo it
            # on ``logout_response`` (Req 7.8).
            self._last_invoice[maphien_id] = int(mahoadon)

        # ---- Step 7: flip MAYTRAM.TRANGTHAI --------------------------
        await self._maytram.update_status(active.mamay, MAYTRAM_STATUS_IDLE)

        add_playtime = getattr(self._khachhang, "add_playtime", None)
        if callable(add_playtime):
            try:
                result = add_playtime(active.makhachhang, int(tongthoigianphut))
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                pass

        # ---- Step 8: append SESSION_END log --------------------------
        await self._log.append(
            action=LOG_ACTION_SESSION_END,
            target_type="PHIENCHOI",
            target_id=maphien_id,
            actor={
                "type": "SYSTEM" if reason != "logout_request" else "CUSTOMER",
                "id": active.makhachhang if reason == "logout_request" else None,
                "name": "SessionManager",
            },
            details={
                "mamay": active.mamay,
                "reason": str(reason),
                "elapsed_seconds": int(elapsed_seconds),
                "tongthoigianphut": int(tongthoigianphut),
                "thanhtien": str(thanhtien),
                "mahoadon": int(mahoadon) if mahoadon is not None else None,
            },
        )

        # ---- Drop in-memory references -------------------------------
        self._active.pop(active.mamay, None)
        self._timers.pop(active.mamay, None)
        self._by_maphien.pop(maphien_id, None)

        return thanhtien

    # ------------------------------------------------------------------
    # force_end_for_machine
    # ------------------------------------------------------------------
    async def force_end_for_machine(
        self, mamay: int, reason: str
    ) -> Optional[Decimal]:
        """End the session bound to ``mamay`` (if any) and return its cost.

        Returns ``None`` when no session is active for the machine. Used
        by :meth:`LockController.force_logout` so billing is finalised
        before the lock-screen command is delivered (Req 5.4, 5.5, 6.6).
        """
        if mamay is None:
            return None
        mamay_id = int(mamay)
        active = self._active.get(mamay_id)
        if active is None:
            return None
        return await self.end(active.maphien, reason)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    async def _guarded_run(self, timer: Any) -> None:
        """Run ``timer.run`` swallowing exceptions to avoid task warnings."""
        try:
            result = timer.run()
            if asyncio.iscoroutine(result):
                await result
        except asyncio.CancelledError:
            return
        except Exception:
            # Billing engine handles its own logging; we never want a
            # stray timer crash to take down the dispatcher loop.
            return


__all__ = [
    "ActiveSession",
    "BillingTimerFactory",
    "CustomerNotFoundError",
    "DepositRequiredError",
    "MachineBusyError",
    "MachineNotFoundError",
    "PriceMissingError",
    "SessionManager",
    "SessionManagerError",
    "SessionNotFoundError",
    "SessionStartResult",
    "LOG_ACTION_SESSION_START",
    "LOG_ACTION_SESSION_END",
    "MAYTRAM_STATUS_IN_USE",
    "MAYTRAM_STATUS_IDLE",
    "PHIENCHOI_STATUS_ACTIVE",
    "PHIENCHOI_STATUS_ENDED",
]
