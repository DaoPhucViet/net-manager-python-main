"""Property test for order persistence round-trip.

Covers task 8.8 of the game-cafe-system-revamp spec.

**Property 14: Order persistence round-trip**

For any non-empty list of ``(MADICHVU, SOLUONG)`` tuples submitted as an
``order_request`` payload, calling :meth:`OrderService.create` persists:

* exactly one ``DONDICHVU`` header row, and
* exactly one ``CHITIETDONDICHVU`` line row per input tuple, whose
  ``(MADICHVU, SOLUONG)`` sequence equals the input sequence.

The test reuses the in-memory fakes defined in
``tests/unit/test_order_service.py`` (``FakeDondichvuRepo``,
``FakeChitietdondichvuRepo``, ``FakeDichvuRepo``, ``FakePhienchoiRepo``,
``FakeLogService``) so the property exercises the real
:class:`OrderService` against a deterministic stand-in for the database.

**Validates: Requirements 7.6**
"""
from __future__ import annotations

import asyncio
from collections import Counter
from decimal import Decimal
from typing import List, Tuple

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.order_service import (
    OrderCreateResult,
    OrderItem,
    OrderService,
)
from tests.unit.test_order_service import (
    FakeChitietdondichvuRepo,
    FakeDichvuRepo,
    FakeDondichvuRepo,
    FakeLogService,
    FakePhienchoiRepo,
    _dichvu,
    _phienchoi,
)


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------
# We restrict identifiers and quantities to small positive integers so the
# test stays fast while still exploring repeats and varying tuple shapes.
_madichvu_strategy = st.integers(min_value=1, max_value=20)
_soluong_strategy = st.integers(min_value=1, max_value=50)
_makhachhang_strategy = st.integers(min_value=1, max_value=10_000)


_tuple_strategy = st.tuples(_madichvu_strategy, _soluong_strategy)


@st.composite
def _items_strategy(draw) -> List[Tuple[int, int]]:
    """Generate a non-empty list of ``(madichvu, soluong)`` tuples.

    Lists may contain repeated ``madichvu`` entries (the order service
    contract is "one detail row per input tuple", not "per distinct
    service id").
    """
    return draw(st.lists(_tuple_strategy, min_size=1, max_size=15))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _run(coro):
    """Run a coroutine on a fresh event loop so each Hypothesis example is
    isolated from the others."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _build_service(unique_ids: set[int]):
    """Build an :class:`OrderService` wired to in-memory fakes.

    Every ``MADICHVU`` referenced by the generated input is registered in
    the catalogue with a deterministic price (``1000 * madichvu``) so the
    property does not depend on price arithmetic.
    """
    dichvu_rows = [
        _dichvu(madichvu=mid, dongia=Decimal(1000 * mid)) for mid in sorted(unique_ids)
    ]
    dond = FakeDondichvuRepo()
    ctd = FakeChitietdondichvuRepo()
    dichvu = FakeDichvuRepo(dichvu_rows)
    phienchoi = FakePhienchoiRepo([_phienchoi(maphien=10, mamay=5)])
    logsvc = FakeLogService()
    service = OrderService(
        dondichvu_repo=dond,
        chitietdondichvu_repo=ctd,
        dichvu_repo=dichvu,
        phienchoi_repo=phienchoi,
        log_service=logsvc,
    )
    return service, dond, ctd, logsvc


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------
@pytest.mark.property
@settings(
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(items=_items_strategy(), makhachhang=_makhachhang_strategy)
def test_order_persistence_round_trip(
    items: List[Tuple[int, int]], makhachhang: int
) -> None:
    """Property 14: one DONDICHVU header + one CHITIETDONDICHVU per tuple.

    Validates: Requirements 7.6.
    """
    unique_ids = {madichvu for madichvu, _ in items}
    service, dond, ctd, _logsvc = _build_service(unique_ids)

    result = _run(
        service.create(
            makhachhang=makhachhang,
            maphien=10,
            items=[
                OrderItem(madichvu=madichvu, soluong=soluong)
                for madichvu, soluong in items
            ],
        )
    )

    # The result reports a successful order with the persisted MADONDICHVU.
    assert isinstance(result, OrderCreateResult)
    assert result.status == "ĐÃ GỌI"

    # Exactly one DONDICHVU header is persisted (Property 14, first clause).
    assert len(dond.insert_calls) == 1
    header = dond.insert_calls[0]
    assert header["makhachhang"] == makhachhang
    assert header["maphien"] == 10
    assert header["mamay"] == 5  # resolved from the active session fake.
    assert header["trangthai"] == "ĐÃ GỌI"
    assert result.madondichvu == header["madondichvu"]

    # Exactly one CHITIETDONDICHVU line is persisted per input tuple, in
    # the same order, with matching (MADICHVU, SOLUONG) values.
    assert len(ctd.insert_calls) == len(items)
    persisted_tuples = [
        (call["madichvu"], call["soluong"]) for call in ctd.insert_calls
    ]
    assert persisted_tuples == items

    # And the multiset of persisted (MADICHVU, SOLUONG) tuples equals the
    # multiset of input tuples — the ordering check above is stronger but
    # we keep this explicit as the property is stated in terms of a
    # multiset.
    assert Counter(persisted_tuples) == Counter(items)

    # Every persisted line points at the freshly inserted header row.
    for call in ctd.insert_calls:
        assert call["madondichvu"] == header["madondichvu"]
