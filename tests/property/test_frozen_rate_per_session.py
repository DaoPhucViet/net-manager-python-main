"""Property-based tests for the per-session frozen ``DONGIAGIO`` contract.

Implements **Property 20: Frozen rate per session** from the
``game-cafe-system-revamp`` design document.

Validates: Requirements 9.1, 9.4

The property: for any sequence of mid-session ``BANGGIA`` updates after
:meth:`SessionManager.start`, the per-session ``DONGIAGIO`` captured at
start does not change. In other words, even if the operator pushes a
new price book row while a session is in progress, that session's
billing rate stays frozen at the value taken from ``BANGGIA`` at the
moment ``start`` ran (Req 9.1, 9.4).

The state machine drives :class:`SessionManager` through arbitrary
interleavings of four rules:

* ``start_session`` - pick a free machine + customer and call
  ``SessionManager.start``; record the frozen rate.
* ``update_banggia`` - mutate the ``BANGGIA`` repository's response so
  that subsequent ``start`` calls would see a different rate. Already
  running sessions must NOT observe the change.
* ``end_session`` - finalise an active session and capture the
  ``THANHTIEN`` returned by :meth:`SessionManager.end`.
* ``verify_frozen`` - explicit checkpoint rule (mirrors the invariant)
  that every active session, every ``PHIENCHOI`` insert and every
  ``CHITIETHOADON`` line still references the rate frozen at start.

The fakes (``FakeKhachhangRepo``, ``FakeMaytramRepo``,
``FakePhienchoiRepo``, ``FakeHoadonRepo``, ``FakeChitiethoadonRepo``,
``FakeLogService``, ``FakeRealtimeServer``, ``FakeBillingTimer``) are
imported from :mod:`tests.unit.test_session_manager` so the property
test runs the same SessionManager surface that the unit tests cover,
just with a state-machine driver instead of scripted scenarios.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Tuple

import pytest
from hypothesis import HealthCheck, settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    rule,
)

from server.app.services.session_manager import SessionManager
from tests.unit.test_session_manager import (
    FakeBanggiaRepo,
    FakeBillingTimer,
    FakeChitiethoadonRepo,
    FakeHoadonRepo,
    FakeKhachhangRepo,
    FakeLogService,
    FakeMaytramRepo,
    FakePhienchoiRepo,
    FakeRealtimeServer,
    _make_banggia,
    _make_customer,
    _make_machine,
)


pytestmark = pytest.mark.property


# A small fixed pool of identifiers keeps the explored state space
# bounded while still allowing interesting interleavings between
# multiple concurrent sessions.
_MACHINE_IDS: Tuple[int, ...] = (1, 2, 3)
_CUSTOMER_IDS: Tuple[int, ...] = (10, 11, 12, 13)


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class _MutableBanggiaRepo(FakeBanggiaRepo):
    """``FakeBanggiaRepo`` whose ``find_applicable`` result is mutable.

    The state machine flips the current rate via :meth:`set_rate` to
    simulate an operator pushing a new ``BANGGIA`` row mid-session. The
    parent ``FakeBanggiaRepo`` returns ``self._default`` whenever the
    queue is empty; we simply rewrite that default on each update so
    every subsequent ``find_applicable`` call sees the new rate.
    """

    def __init__(self, dongiagio: Decimal) -> None:
        super().__init__(result=_make_banggia(dongiagio))

    def set_rate(self, dongiagio: Decimal) -> None:
        # ``FakeBanggiaRepo`` stores the default in ``_default``; we
        # replace it with a fresh row that carries the new rate so the
        # next ``find_applicable`` call returns the updated value.
        self._default = _make_banggia(dongiagio)


class _StepClock:
    """Deterministic clock that advances by 1 second per call.

    A monotonically advancing clock guarantees that every ``start`` and
    ``end`` invocation gets a distinct timestamp, which lets the
    state-machine assertions reason about per-session elapsed time
    without coordinating with real wall-clock time.
    """

    def __init__(self) -> None:
        self._base = datetime(2025, 1, 6, 12, 0, 0, tzinfo=timezone.utc)
        self._tick = 0

    def __call__(self) -> datetime:
        ts = self._base + timedelta(seconds=self._tick)
        self._tick += 1
        return ts


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------
_machines = st.sampled_from(_MACHINE_IDS)
_customers = st.sampled_from(_CUSTOMER_IDS)
# Bound rates to a small but non-trivial range. Integer VND values keep
# the ``DONGIAGIO`` arithmetic exact and easy to reason about.
_rates = st.integers(min_value=1000, max_value=20000).map(Decimal)


# ---------------------------------------------------------------------------
# State machine
# ---------------------------------------------------------------------------
class FrozenRateStateMachine(RuleBasedStateMachine):
    """Drive ``SessionManager`` and assert per-session rates stay frozen."""

    @initialize()
    def setup(self) -> None:
        # Dedicated event loop so async rules share state across calls.
        self._loop = asyncio.new_event_loop()

        self._clock = _StepClock()

        # Customers all start with a very large balance so the
        # ``BillingTimer`` never trips ``DepositRequiredError`` when a
        # rule re-uses an identifier across many sessions.
        self._khachhang = FakeKhachhangRepo(
            {
                cid: _make_customer(
                    makhachhang=cid, sodu=Decimal("100000000")
                )
                for cid in _CUSTOMER_IDS
            }
        )
        self._maytram = FakeMaytramRepo(
            {mid: _make_machine(mamay=mid) for mid in _MACHINE_IDS}
        )
        self._banggia = _MutableBanggiaRepo(Decimal("6000"))
        self._phienchoi = FakePhienchoiRepo(next_id=1000)
        self._hoadon = FakeHoadonRepo(next_id=5000)
        self._chitiet = FakeChitiethoadonRepo()
        self._log = FakeLogService()
        self._realtime = FakeRealtimeServer()

        # Track every billing timer the SessionManager spawns so the
        # invariant can verify the timer was constructed with the
        # frozen rate (Req 9.4).
        self._timers: List[FakeBillingTimer] = []

        def factory(**kwargs: Any) -> FakeBillingTimer:
            timer = FakeBillingTimer(**kwargs)
            self._timers.append(timer)
            return timer

        self.sm = SessionManager(
            khachhang_repo=self._khachhang,
            maytram_repo=self._maytram,
            banggia_repo=self._banggia,
            phienchoi_repo=self._phienchoi,
            hoadon_repo=self._hoadon,
            chitiethoadon_repo=self._chitiet,
            log_service=self._log,
            realtime_server=self._realtime,
            billing_timer_factory=factory,
            time_func=self._clock,
            loaingay_func=lambda _at: "NGÀY THƯỜNG",
        )

        # The current ``BANGGIA`` rate that newly-started sessions will
        # freeze. Mutated by ``update_banggia`` rules.
        self._current_rate: Decimal = Decimal("6000")
        # Per-active-machine bookkeeping:
        #   {mamay: {"maphien", "frozen_rate", "started_at",
        #            "timer_index"}}
        self._active: Dict[int, Dict[str, Any]] = {}
        # Finalised sessions for ex-post invariant checking.
        self._finalised: List[Dict[str, Any]] = []

    def teardown(self) -> None:  # pragma: no cover - exercised by hypothesis
        loop = getattr(self, "_loop", None)
        if loop is None:
            return
        # ``SessionManager.start`` schedules a background task running
        # ``FakeBillingTimer.run`` (which sleeps for 3600s). Cancel any
        # such pending tasks so the loop closes cleanly without warnings.
        try:
            pending = asyncio.all_tasks(loop)
        except RuntimeError:
            pending = set()
        for task in pending:
            task.cancel()
        if pending:
            try:
                loop.run_until_complete(
                    asyncio.gather(*pending, return_exceptions=True)
                )
            except Exception:
                pass
        loop.close()

    # ------------------------------------------------------------------
    # Rules
    # ------------------------------------------------------------------
    @rule(mamay=_machines, makhachhang=_customers)
    def start_session(self, mamay: int, makhachhang: int) -> None:
        if mamay in self._active:
            # Machine is busy; ``SessionManager.start`` would raise
            # ``MachineBusyError``. Skip rather than swallow.
            return
        result = self._loop.run_until_complete(
            self.sm.start(makhachhang, mamay)
        )
        # ``SessionManager.start`` MUST capture the rate that was current
        # at the moment of the call; the property hinges on this initial
        # capture being the value that subsequent ``BANGGIA`` updates
        # cannot disturb.
        assert result.dongiagio == self._current_rate, (
            f"start failed to capture current rate: expected "
            f"{self._current_rate}, got {result.dongiagio}"
        )
        self._active[mamay] = {
            "maphien": result.maphien,
            "frozen_rate": self._current_rate,
            "started_at": result.server_time,
            "timer_index": len(self._timers) - 1,
        }

    @rule(rate=_rates)
    def update_banggia(self, rate: Decimal) -> None:
        # Mutate the BANGGIA backing store. Already-active sessions
        # must NOT see this change; that is exactly what the invariant
        # then verifies.
        self._banggia.set_rate(rate)
        self._current_rate = rate

    @rule(mamay=_machines)
    def end_session(self, mamay: int) -> None:
        if mamay not in self._active:
            return
        info = self._active.pop(mamay)
        cost = self._loop.run_until_complete(
            self.sm.end(info["maphien"], reason="logout_request")
        )
        self._finalised.append(
            {
                "maphien": info["maphien"],
                "frozen_rate": info["frozen_rate"],
                "thanhtien": cost,
                "timer_index": info["timer_index"],
            }
        )

    @rule()
    def verify_frozen(self) -> None:
        """Explicit checkpoint rule mirroring the invariant.

        Kept as a separate rule so the trace produced by Hypothesis when
        a counter-example is found shows verification as a discrete
        step, matching the wording in the design document.
        """
        self._verify()

    # ------------------------------------------------------------------
    # Invariants
    # ------------------------------------------------------------------
    @invariant()
    def frozen_rate_holds(self) -> None:
        # Hypothesis may probe invariants before ``@initialize`` fires;
        # guard so we don't crash with ``AttributeError``.
        if not hasattr(self, "sm"):
            return
        self._verify()

    # ------------------------------------------------------------------
    # Verification
    # ------------------------------------------------------------------
    def _verify(self) -> None:
        # 1. Every active session reports its frozen rate, regardless
        #    of any ``BANGGIA`` updates that happened after the session
        #    started.
        for mamay, info in self._active.items():
            active = self.sm.active_session_for_machine(mamay)
            assert active is not None, (
                f"machine {mamay} should have an active session"
            )
            assert active.dongiagio == info["frozen_rate"], (
                f"active session for mamay={mamay} drifted: "
                f"expected {info['frozen_rate']}, got {active.dongiagio}"
            )

        # 2. The PHIENCHOI insert row for the active session captured
        #    the frozen rate verbatim (Req 9.4).
        inserts_by_maphien = {row["maphien"]: row for row in self._phienchoi.inserts}
        for mamay, info in self._active.items():
            row = inserts_by_maphien.get(info["maphien"])
            assert row is not None, (
                f"PHIENCHOI insert missing for maphien={info['maphien']}"
            )
            assert row["dongiagio"] == info["frozen_rate"], (
                f"PHIENCHOI.DONGIAGIO for maphien={info['maphien']} is "
                f"{row['dongiagio']}, expected frozen rate "
                f"{info['frozen_rate']}"
            )

        # 3. The BillingTimer was constructed with the frozen rate, so
        #    realtime billing ticks deduct at the captured rate
        #    (Req 9.1).
        for info in self._active.values():
            timer = self._timers[info["timer_index"]]
            assert timer.kwargs["dongiagio"] == info["frozen_rate"]
            assert timer.kwargs["maphien"] == info["maphien"]

        # 4. Every finalised session's billing artefacts use the frozen
        #    rate. ``CHITIETHOADON.dongia`` is the per-row witness that
        #    SessionManager.end did not consult the post-update
        #    ``BANGGIA`` value when computing ``THANHTIEN``.
        finalised_by_maphien = {e["maphien"]: e for e in self._finalised}
        for line in self._chitiet.inserts:
            invoice = next(
                (h for h in self._hoadon.inserts if h["mahoadon"] == line["mahoadon"]),
                None,
            )
            assert invoice is not None, (
                f"CHITIETHOADON references unknown HOADON {line['mahoadon']}"
            )
            entry = finalised_by_maphien.get(invoice["maphien"])
            # Only inspect lines belonging to sessions ended via this
            # state machine (defensive: there are no other sources of
            # invoices here, but ``next`` returning ``None`` would still
            # be a real bug).
            assert entry is not None, (
                f"HOADON {invoice['mahoadon']} references unknown "
                f"maphien {invoice['maphien']}"
            )
            assert line["dongia"] == entry["frozen_rate"], (
                f"CHITIETHOADON.dongia for maphien={invoice['maphien']} "
                f"is {line['dongia']}, expected frozen rate "
                f"{entry['frozen_rate']}"
            )

        # 5. The timer that was attached to a finalised session was
        #    cancelled by ``SessionManager.end`` and was created with
        #    the frozen rate.
        for entry in self._finalised:
            timer = self._timers[entry["timer_index"]]
            assert timer.kwargs["dongiagio"] == entry["frozen_rate"]
            assert timer.cancelled is True


# Tune Hypothesis settings to keep runs fast while still exploring
# enough interleavings (multiple machines, multiple BANGGIA mutations
# per case) to expose ordering bugs.
FrozenRateStateMachine.TestCase.settings = settings(
    max_examples=50,
    stateful_step_count=40,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)


TestFrozenRateStateMachine = FrozenRateStateMachine.TestCase
