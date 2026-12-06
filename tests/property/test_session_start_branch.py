"""Property test for the session start branch (task 7.6).

**Property 11: Session start branch**

For any ``(makhachhang, mamay)`` pair with arbitrary ``SODU`` and an
arbitrary ``BANGGIA`` presence flag, :meth:`SessionManager.start` MUST
satisfy exactly one of the following branches:

1. ``SODU > 0`` *and* a matching ``BANGGIA`` row exists:
   ``start`` returns a :class:`SessionStartResult`, exactly one
   ``PHIENCHOI`` row is inserted with the frozen ``DONGIAGIO``, and
   ``MAYTRAM.TRANGTHAI`` is updated to ``'ĐANG SỬ DỤNG'``.

2. ``SODU <= 0``:
   ``start`` raises :class:`DepositRequiredError` and performs no
   ``PHIENCHOI`` insert and no ``MAYTRAM`` mutation.

3. ``SODU > 0`` but no matching ``BANGGIA`` row:
   ``start`` raises :class:`PriceMissingError` and performs no
   ``PHIENCHOI`` insert and no ``MAYTRAM`` mutation.

The test reuses the synthetic ``Fake*Repo`` / ``FakeRealtimeServer`` /
``FakeLogService`` / ``FakeBillingTimer`` doubles defined in
``tests/unit/test_session_manager.py`` so the property exercises the
exact same wiring as the unit suite without touching ``pyodbc`` or the
real Socket.IO stack.

**Validates: Requirements 7.3, 7.4**
"""
from __future__ import annotations

import asyncio
from decimal import Decimal
from typing import Tuple

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.session_manager import (
    DepositRequiredError,
    MAYTRAM_STATUS_IN_USE,
    PHIENCHOI_STATUS_ACTIVE,
    PriceMissingError,
    SessionStartResult,
)

from tests.unit.test_session_manager import (
    _build,
    _make_banggia,
    _make_customer,
    _make_machine,
)


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run(coro):
    """Run ``coro`` on a fresh loop so each Hypothesis example is isolated."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------


# ``MAKHACHHANG`` and ``MAMAY`` are SQL Server ``INT IDENTITY`` columns.
# Constrain the universe to keep the search space useful while still
# exploring multiple combinations.
_makhachhang_strategy = st.integers(min_value=1, max_value=64)
_mamay_strategy = st.integers(min_value=1, max_value=64)

# ``SODU`` is stored as ``DECIMAL(18,2)``. Cover both branches:
# - a non-positive zone that triggers ``DepositRequiredError``;
# - a positive zone that allows the success branch.
_sodu_strategy = st.decimals(
    min_value=Decimal("-1000"),
    max_value=Decimal("100000000"),
    allow_nan=False,
    allow_infinity=False,
    places=2,
)

# ``DONGIAGIO`` is stored as ``DECIMAL(10,2)`` and is always positive in
# the cafe's price book; ``SessionManager.start`` rejects ``<= 0`` rates
# as a misconfigured price book (raising ``PriceMissingError``), which
# is covered by the "missing price" branch — so the success branch only
# uses strictly positive rates.
_dongiagio_strategy = st.decimals(
    min_value=Decimal("100"),
    max_value=Decimal("100000"),
    allow_nan=False,
    allow_infinity=False,
    places=2,
)


@st.composite
def _scenarios(draw: st.DrawFn) -> Tuple[int, int, Decimal, Decimal, bool]:
    """Generate a ``(makhachhang, mamay, sodu, dongiagio, has_banggia)`` tuple."""
    makhachhang = draw(_makhachhang_strategy)
    mamay = draw(_mamay_strategy)
    sodu = draw(_sodu_strategy)
    dongiagio = draw(_dongiagio_strategy)
    has_banggia = draw(st.booleans())
    return makhachhang, mamay, sodu, dongiagio, has_banggia


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------


@settings(
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(scenario=_scenarios())
def test_session_start_branch(
    scenario: Tuple[int, int, Decimal, Decimal, bool],
) -> None:
    """Property 11: session start dispatches to exactly one of three branches.

    Validates: Requirements 7.3, 7.4.
    """
    makhachhang, mamay, sodu, dongiagio, has_banggia = scenario

    sm, fakes = _build(
        customers={makhachhang: _make_customer(makhachhang=makhachhang, sodu=sodu)},
        machines={mamay: _make_machine(mamay=mamay)},
        banggia_result=_make_banggia(dongiagio) if has_banggia else None,
    )

    phienchoi = fakes["phienchoi"]
    maytram = fakes["maytram"]

    # ---- Branch dispatch ------------------------------------------------
    if sodu <= 0:
        # Branch 2: insufficient balance -> DepositRequiredError, no
        # PHIENCHOI insert, no MAYTRAM mutation.
        with pytest.raises(DepositRequiredError) as exc_info:
            _run(sm.start(makhachhang, mamay))
        assert exc_info.value.makhachhang == makhachhang
        assert exc_info.value.sodu == sodu
        assert phienchoi.inserts == [], (
            "DepositRequiredError must not leave a PHIENCHOI row behind"
        )
        assert maytram.update_status_calls == [], (
            "DepositRequiredError must not flip MAYTRAM.TRANGTHAI"
        )
        # No active session is tracked in memory.
        assert sm.active_session_for_machine(mamay) is None
        return

    if not has_banggia:
        # Branch 3: missing price book -> PriceMissingError, no inserts.
        with pytest.raises(PriceMissingError) as exc_info:
            _run(sm.start(makhachhang, mamay))
        assert exc_info.value.mamay == mamay
        assert phienchoi.inserts == [], (
            "PriceMissingError must not leave a PHIENCHOI row behind"
        )
        assert maytram.update_status_calls == [], (
            "PriceMissingError must not flip MAYTRAM.TRANGTHAI"
        )
        assert sm.active_session_for_machine(mamay) is None
        return

    # Branch 1: success. SODU > 0 and BANGGIA available.
    result = _run(sm.start(makhachhang, mamay))

    assert isinstance(result, SessionStartResult)
    assert result.dongiagio == dongiagio, (
        "Returned rate must equal the BANGGIA row's DONGIAGIO (frozen)"
    )
    assert result.sodu == sodu

    # Exactly one PHIENCHOI row inserted with the frozen rate.
    assert len(phienchoi.inserts) == 1
    row = phienchoi.inserts[0]
    assert row["makhachhang"] == makhachhang
    assert row["mamay"] == mamay
    assert row["dongiagio"] == dongiagio
    assert row["trangthai"] == PHIENCHOI_STATUS_ACTIVE
    assert row["maphien"] == result.maphien

    # MAYTRAM was flipped to 'ĐANG SỬ DỤNG' exactly once.
    assert maytram.update_status_calls == [(mamay, MAYTRAM_STATUS_IN_USE)]

    # The in-memory active session is bound to the machine.
    active = sm.active_session_for_machine(mamay)
    assert active is not None
    assert active.maphien == result.maphien
    assert active.makhachhang == makhachhang
    assert active.mamay == mamay
    assert active.dongiagio == dongiagio
