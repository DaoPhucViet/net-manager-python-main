"""Property test for ``SessionManager.end`` finalising billing.

Covers task 7.8 of the game-cafe-system-revamp spec.

**Property 15: Logout finalises billing**

For any active session and any ``reason`` in
``{'logout_request', 'out_of_balance', 'operator_force_logout'}``,
:meth:`SessionManager.end` finalises billing:

* ``PHIENCHOI`` receives ``TONGTHOIGIANPHUT`` / ``DONGIAGIO`` /
  ``THANHTIEN`` (``DONGIAGIO`` was frozen at start, ``TONGTHOIGIANPHUT``
  and ``THANHTIEN`` are written by the finalise step);
* a matching ``HOADON`` row is inserted with ``TONGTHANHTOAN ==
  THANHTIEN``;
* ``MAYTRAM.TRANGTHAI`` is flipped back to ``'TRỐNG'``;
* a ``SESSION_END`` row is appended to ``NHATKYHETHONG`` carrying the
  caller-supplied ``reason``;
* the return value of :meth:`SessionManager.end` equals ``THANHTIEN``
  (used by the protocol layer as ``final_cost``).

Hypothesis explores the input space spanned by the frozen rate, the
initial customer balance and the elapsed wall-clock seconds, plus the
three legal reasons.  The test reuses the ``Fake*Repo`` /
``FakeRealtimeServer`` / ``FakeLogService`` / ``FakeBillingTimer``
collaborators from ``tests/unit/test_session_manager.py`` so it runs
deterministically without ``pyodbc`` or Socket.IO.

**Validates: Requirements 7.8, 9.5**
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.session_manager import (
    LOG_ACTION_SESSION_END,
    MAYTRAM_STATUS_IDLE,
    MAYTRAM_STATUS_IN_USE,
    PHIENCHOI_STATUS_ENDED,
    SessionManager,
)

from tests.unit.test_session_manager import (
    FakeBanggiaRepo,
    FakeChitiethoadonRepo,
    FakeHoadonRepo,
    FakeKhachhangRepo,
    FakeLogService,
    FakeMaytramRepo,
    FakePhienchoiRepo,
    FakeRealtimeServer,
    _make_banggia,
    _make_customer,
    _make_factory,
    _make_machine,
)


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
_CURRENCY_QUANTUM = Decimal("1")

# The three reasons enumerated by Property 15.  ``logout_request`` comes
# from the customer-initiated logout path (Req 7.8); ``out_of_balance``
# is emitted by ``BillingTimer`` when ``SODU <= 0``; ``operator_force_logout``
# is emitted by ``LockController.force_logout``.
_LEGAL_REASONS = (
    "logout_request",
    "out_of_balance",
    "operator_force_logout",
)


def _run(coro: Any) -> Any:
    """Run ``coro`` on a fresh loop so each Hypothesis example is isolated."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _build_with_clock(
    *,
    dongiagio: Decimal,
    sodu_initial: Decimal,
    elapsed_seconds: int,
):
    """Build a :class:`SessionManager` whose synthetic clock advances by
    ``elapsed_seconds`` between the ``start`` call and the ``end`` call.

    Returns ``(sm, fakes, started_at, ended_at)``.
    """
    khachhang = FakeKhachhangRepo({7: _make_customer(sodu=sodu_initial)})
    maytram = FakeMaytramRepo({3: _make_machine()})
    banggia = FakeBanggiaRepo(result=_make_banggia(dongiagio))
    phienchoi = FakePhienchoiRepo(next_id=1000)
    hoadon = FakeHoadonRepo(next_id=5000)
    chitiet = FakeChitiethoadonRepo()
    log = FakeLogService()
    realtime = FakeRealtimeServer()
    factory, instances = _make_factory()

    base = datetime(2025, 1, 6, 12, 0, 0, tzinfo=timezone.utc)
    ended = base + timedelta(seconds=int(elapsed_seconds))
    state = {"calls": 0}

    def time_func() -> datetime:
        idx = state["calls"]
        state["calls"] += 1
        return base if idx == 0 else ended

    sm = SessionManager(
        khachhang_repo=khachhang,
        maytram_repo=maytram,
        banggia_repo=banggia,
        phienchoi_repo=phienchoi,
        hoadon_repo=hoadon,
        chitiethoadon_repo=chitiet,
        log_service=log,
        realtime_server=realtime,
        billing_timer_factory=factory,
        time_func=time_func,
        loaingay_func=lambda _at: "NGÀY THƯỜNG",
    )
    fakes: Dict[str, Any] = {
        "khachhang": khachhang,
        "maytram": maytram,
        "banggia": banggia,
        "phienchoi": phienchoi,
        "hoadon": hoadon,
        "chitiet": chitiet,
        "log": log,
        "realtime": realtime,
        "timers": instances,
    }
    return sm, fakes, base, ended


def _expected_thanhtien(dongiagio: Decimal, elapsed_seconds: int) -> Decimal:
    """Mirror the formula used by ``SessionManager.end`` (Req 9.5)."""
    return (
        dongiagio * Decimal(int(elapsed_seconds)) / Decimal(3600)
    ).quantize(_CURRENCY_QUANTUM, rounding=ROUND_HALF_UP)


def _expected_tongthoigianphut(elapsed_seconds: int) -> int:
    # ``end`` rounds partial minutes up so the cafe never undercharges.
    return (int(elapsed_seconds) + 59) // 60


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------
# ``DONGIAGIO`` is a positive ``MONEY`` value in the seed data.  Bound it
# to a realistic range (1_000–50_000 VND/h) so the search space is
# meaningful without producing astronomical THANHTIEN figures.
_dongiagio_strategy = st.integers(min_value=1_000, max_value=50_000).map(
    lambda v: Decimal(v)
)

# ``SODU`` only needs to be ``> 0`` for ``start`` to succeed; the
# in-memory engine never drains it during this test because we use a
# :class:`FakeBillingTimer` that simply records calls.
_sodu_strategy = st.integers(min_value=1, max_value=10_000_000).map(
    lambda v: Decimal(v)
)

# Elapsed wall-clock seconds covers sub-minute, single-minute and
# multi-hour sessions to exercise the rounding boundary in
# ``TONGTHOIGIANPHUT`` and ``THANHTIEN``.
_elapsed_strategy = st.integers(min_value=0, max_value=24 * 3600)

_reason_strategy = st.sampled_from(_LEGAL_REASONS)


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------
@settings(
    max_examples=150,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    dongiagio=_dongiagio_strategy,
    sodu_initial=_sodu_strategy,
    elapsed_seconds=_elapsed_strategy,
    reason=_reason_strategy,
)
def test_end_finalises_billing(
    dongiagio: Decimal,
    sodu_initial: Decimal,
    elapsed_seconds: int,
    reason: str,
) -> None:
    """Property 15: every ``SessionManager.end`` call finalises billing.

    Validates: Requirements 7.8, 9.5.
    """
    sm, fakes, started_at, ended_at = _build_with_clock(
        dongiagio=dongiagio,
        sodu_initial=sodu_initial,
        elapsed_seconds=elapsed_seconds,
    )

    # ---- Drive an active session through start -> end -----------------
    start_result = _run(sm.start(makhachhang=7, mamay=3))
    final_cost = _run(sm.end(start_result.maphien, reason=reason))

    expected_thanhtien = _expected_thanhtien(dongiagio, elapsed_seconds)
    expected_minutes = _expected_tongthoigianphut(elapsed_seconds)

    # ---- 1. final_cost == THANHTIEN -----------------------------------
    assert final_cost == expected_thanhtien, (
        "SessionManager.end must return THANHTIEN as final_cost "
        "(used by the protocol layer for the logout response)"
    )

    # ---- 2. PHIENCHOI insert carries frozen DONGIAGIO -----------------
    inserts = fakes["phienchoi"].inserts
    assert len(inserts) == 1, "exactly one PHIENCHOI row must be inserted"
    inserted = inserts[0]
    assert inserted["dongiagio"] == dongiagio, (
        "PHIENCHOI.DONGIAGIO must be the rate frozen at start (Req 9.4)"
    )
    assert inserted["mamay"] == 3
    assert inserted["makhachhang"] == 7

    # ---- 3. PHIENCHOI finalize writes TONGTHOIGIANPHUT / THANHTIEN ----
    finalises = fakes["phienchoi"].finalises
    assert len(finalises) == 1, "exactly one PHIENCHOI finalise per end()"
    finalised = finalises[0]
    assert finalised["maphien"] == start_result.maphien
    assert finalised["tongthoigianphut"] == expected_minutes, (
        "PHIENCHOI.TONGTHOIGIANPHUT must be elapsed minutes rounded up"
    )
    assert finalised["thanhtien"] == expected_thanhtien, (
        "PHIENCHOI.THANHTIEN must equal DONGIAGIO * elapsed_seconds / 3600"
    )
    assert finalised["trangthai"] == PHIENCHOI_STATUS_ENDED
    assert isinstance(finalised["thoigianketthuc"], datetime)
    assert finalised["thoigianketthuc"] == ended_at

    # ---- 4. HOADON inserted with matching totals ----------------------
    invoices = fakes["hoadon"].inserts
    assert len(invoices) == 1, "exactly one HOADON row must be inserted"
    invoice = invoices[0]
    assert invoice["makhachhang"] == 7
    assert invoice["maphien"] == start_result.maphien
    assert invoice["tongtiengio"] == expected_thanhtien
    assert invoice["tongtiendichvu"] == Decimal("0")
    assert invoice["tongthanhtoan"] == expected_thanhtien, (
        "HOADON.TONGTHANHTOAN must equal PHIENCHOI.THANHTIEN (Req 9.5)"
    )

    # ---- 5. CHITIETHOADON line item mirrors the play-time charge ------
    lines = fakes["chitiet"].inserts
    assert len(lines) == 1, "exactly one CHITIETHOADON row must be inserted"
    line = lines[0]
    assert line["mahoadon"] == invoice["mahoadon"]
    assert line["soluong"] == expected_minutes
    assert line["dongia"] == dongiagio
    assert line["thanhtien"] == expected_thanhtien

    # ---- 6. MAYTRAM flipped back to TRỐNG -----------------------------
    status_calls = fakes["maytram"].update_status_calls
    assert status_calls == [
        (3, MAYTRAM_STATUS_IN_USE),
        (3, MAYTRAM_STATUS_IDLE),
    ], (
        "MAYTRAM.TRANGTHAI must transition ĐANG SỬ DỤNG -> TRỐNG across "
        "the start/end pair"
    )
    assert MAYTRAM_STATUS_IDLE == "TRỐNG"

    # ---- 7. SESSION_END appended to NHATKYHETHONG ---------------------
    end_entries = [
        e for e in fakes["log"].entries if e["action"] == LOG_ACTION_SESSION_END
    ]
    assert len(end_entries) == 1, "exactly one SESSION_END log entry per end()"
    entry = end_entries[0]
    assert entry["target_type"] == "PHIENCHOI"
    assert entry["target_id"] == start_result.maphien
    assert entry["details"]["reason"] == reason, (
        "SESSION_END must record the caller-supplied reason"
    )
    assert entry["details"]["mamay"] == 3
    assert entry["details"]["thanhtien"] == str(expected_thanhtien)
    assert entry["details"]["tongthoigianphut"] == expected_minutes
    assert entry["details"]["mahoadon"] == invoice["mahoadon"]

    # ---- 8. The billing timer was cancelled --------------------------
    timers = fakes["timers"]
    assert len(timers) == 1
    assert timers[0].cancelled is True, (
        "BillingTimer must be cancelled by end() before billing is finalised"
    )

    # ---- 9. The active-session index is empty ------------------------
    assert sm.active_session_for_machine(3) is None
    assert sm.active_sessions() == []
