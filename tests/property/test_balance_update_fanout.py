"""Property test for the balance update fan-out (task 8.6).

**Property 9: Balance update fan-out**

For any sequence of balance changes (deposits, deductions, refunds) for
customer ``c``, exactly one ``balance_update`` message is emitted per
change, and the message is delivered to every ``Client_App`` where ``c``
is currently logged in and to none where ``c`` is not.

The test exercises :class:`NotificationService.push_balance_update`
against an in-memory :class:`FakeRealtimeServer` that mirrors the
production Socket.IO room semantics: every connected client may join one
or more ``customer:<makhachhang>`` rooms, and ``emit_to_customer``
delivers the event to the members of that room (and only that room).

Hypothesis generates:

* a roster of clients with their ``customer:<makhachhang>`` room
  memberships (including overlap, exclusion and "not logged in"
  customers), and
* a sequence of ``push_balance_update`` invocations referencing both
  in-roster and out-of-roster customers.

The test then asserts the four invariants of Property 9 listed in the
docstring of :func:`test_balance_update_fanout`.

**Validates: Requirements 6.4**
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from decimal import Decimal
from typing import Any, Dict, List, Set, Tuple

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.notification_service import NotificationService


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Test double — minimal Socket.IO room simulator
# ---------------------------------------------------------------------------
class FakeRealtimeServer:
    """In-memory stand-in for :class:`RealtimeServer` used by the property test.

    Models the two pieces of behaviour Property 9 depends on:

    * **Customer rooms** — each connected ``sid`` may join one or more
      ``customer:<makhachhang>`` rooms via :meth:`bind_customer`. This
      mirrors the production wiring where ``RealtimeServer.bind_customer``
      enters the same room on every login.
    * **Targeted emit** — :meth:`emit_to_customer` delivers exactly one
      event to every ``sid`` that is a member of the target customer room
      and to none outside it.

    The fake also records every invocation so tests can audit "exactly
    one emit per call" without having to inspect the per-sid delivery log.
    """

    def __init__(self) -> None:
        # sid -> set of makhachhang rooms it has joined.
        self._customer_rooms: Dict[str, Set[int]] = defaultdict(set)
        # makhachhang -> ordered list of (event, data) deliveries for every
        # sid in that customer's room (one entry per recipient per emit).
        self.deliveries: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        # Append-only list of every emit_to_customer invocation (one per
        # push_balance_update call). The other emit_to_* surfaces are also
        # captured so the test can assert nothing else fires.
        self.customer_emits: List[Dict[str, Any]] = []
        self.machine_emits: List[Dict[str, Any]] = []
        self.operator_emits: List[Dict[str, Any]] = []

    # ----- Membership ---------------------------------------------------
    def bind_customer(self, sid: str, makhachhang: int) -> None:
        """Subscribe ``sid`` to the ``customer:<makhachhang>`` room."""
        self._customer_rooms[sid].add(int(makhachhang))

    def unbind_customer(self, sid: str, makhachhang: int) -> None:
        self._customer_rooms[sid].discard(int(makhachhang))

    def members_of(self, makhachhang: int) -> Set[str]:
        target = int(makhachhang)
        return {
            sid
            for sid, rooms in self._customer_rooms.items()
            if target in rooms
        }

    # ----- Presence (only required by ``push``; balance update never
    # consults it but the protocol requires the method to exist). ---------
    def is_online(self, mamay: int) -> bool:  # pragma: no cover - unused
        return False

    # ----- Emits --------------------------------------------------------
    async def emit_to_machine(  # pragma: no cover - not exercised here
        self, mamay: int, event: str, data: dict
    ) -> None:
        self.machine_emits.append(
            {"mamay": int(mamay), "event": event, "data": dict(data)}
        )

    async def emit_to_customer(
        self, makhachhang: int, event: str, data: dict
    ) -> None:
        target = int(makhachhang)
        # Record the high-level call (one per push_balance_update).
        self.customer_emits.append(
            {"makhachhang": target, "event": event, "data": dict(data)}
        )
        # Fan out to every sid currently in the customer room. A customer
        # with no logged-in client receives no delivery; this mirrors
        # Socket.IO's "emit to empty room is a no-op" semantics.
        for sid in self.members_of(target):
            self.deliveries[target].append(
                {"sid": sid, "event": event, "data": dict(data)}
            )

    async def emit_to_operators(  # pragma: no cover - not exercised here
        self, event: str, data: dict
    ) -> None:
        self.operator_emits.append({"event": event, "data": dict(data)})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _run(coro):
    """Drive an async coroutine on a fresh event loop per Hypothesis example."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------
# A small, finite universe keeps the search space tractable while still
# allowing Hypothesis to explore overlap, exclusion and "no-membership"
# cases meaningfully.
_CUSTOMER_POOL: List[int] = list(range(1, 8))   # makhachhang 1..7
_SID_POOL: List[str] = [f"sid-{i}" for i in range(1, 7)]  # 6 client conns


@st.composite
def _client_roster(draw: st.DrawFn) -> Dict[str, Set[int]]:
    """Generate a roster mapping each sid to the customers it is logged in for.

    A sid may be logged in for zero, one or many customers; this lets the
    property test cover the "shared device", "single login" and "no login"
    cases that Property 9 must hold across.
    """
    roster: Dict[str, Set[int]] = {}
    for sid in _SID_POOL:
        members = draw(
            st.sets(
                st.sampled_from(_CUSTOMER_POOL),
                min_size=0,
                max_size=3,
            )
        )
        if members:
            roster[sid] = members
    return roster


@st.composite
def _balance_change_sequence(
    draw: st.DrawFn,
) -> List[Tuple[int, Decimal, str]]:
    """Generate a sequence of ``(makhachhang, new_sodu, cause)`` updates."""
    size = draw(st.integers(min_value=1, max_value=12))
    causes = ["deposit", "deduction", "refund", "manual"]
    seq: List[Tuple[int, Decimal, str]] = []
    for _ in range(size):
        c = draw(st.sampled_from(_CUSTOMER_POOL))
        # Use whole-number balances so the test stays focused on fan-out
        # behaviour rather than serialisation; ``push_balance_update``
        # already has dedicated unit tests for Decimal/int/float coercion.
        amount = draw(st.integers(min_value=0, max_value=10_000_000))
        cause = draw(st.sampled_from(causes))
        seq.append((c, Decimal(amount), cause))
    return seq


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------
@settings(
    max_examples=150,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(roster=_client_roster(), changes=_balance_change_sequence())
def test_balance_update_fanout(
    roster: Dict[str, Set[int]],
    changes: List[Tuple[int, Decimal, str]],
) -> None:
    """Property 9: balance update fan-out.

    Invariants asserted for every Hypothesis example:

    1. **One emit per change** — ``len(customer_emits)`` equals the number
       of ``push_balance_update`` invocations.
    2. **Correct routing** — the i-th emit targets the customer passed to
       the i-th call and uses the canonical ``balance_update`` event name.
    3. **Inclusion** — every sid logged in for customer ``c`` receives
       exactly one delivery per change for ``c`` (and the payload carries
       the matching ``makhachhang`` field).
    4. **Exclusion** — no sid that is *not* logged in for customer ``c``
       receives a delivery, and no other emit channel (machine / operator)
       fires.

    Validates: Requirements 6.4.
    """
    rt = FakeRealtimeServer()
    for sid, customers in roster.items():
        for c in customers:
            rt.bind_customer(sid, c)

    service = NotificationService(rt)

    async def _drive() -> None:
        for makhachhang, new_sodu, cause in changes:
            await service.push_balance_update(
                makhachhang, new_sodu, cause=cause
            )

    _run(_drive())

    # Invariant 1 — exactly one emit_to_customer per push_balance_update.
    assert len(rt.customer_emits) == len(changes), (
        "push_balance_update must produce exactly one balance_update emit "
        "per call"
    )

    # Invariant 2 — each emit targets the customer passed to the matching
    # call and uses the documented event name + payload shape.
    for emit, (makhachhang, _new_sodu, cause) in zip(
        rt.customer_emits, changes
    ):
        assert emit["event"] == NotificationService.BALANCE_UPDATE_EVENT
        assert emit["makhachhang"] == makhachhang
        # The payload echoes the customer id and carries the cause we
        # supplied; serialised value details are covered by the unit tests.
        assert emit["data"]["makhachhang"] == makhachhang
        assert emit["data"]["cause"] == cause
        assert "new_sodu" in emit["data"]

    # Invariant 3 — inclusion. Every sid logged in for customer c receives
    # one delivery per change for c.
    expected_per_customer: Dict[int, int] = defaultdict(int)
    for makhachhang, _new_sodu, _cause in changes:
        expected_per_customer[makhachhang] += 1

    for makhachhang, expected_count in expected_per_customer.items():
        members = rt.members_of(makhachhang)
        # Group deliveries by sid for this customer.
        deliveries_by_sid: Dict[str, int] = defaultdict(int)
        for delivery in rt.deliveries.get(makhachhang, []):
            deliveries_by_sid[delivery["sid"]] += 1

        for sid in members:
            assert deliveries_by_sid[sid] == expected_count, (
                f"sid={sid!r} logged in for customer {makhachhang} must "
                f"receive exactly {expected_count} balance_update events, "
                f"got {deliveries_by_sid[sid]}"
            )
            assert sid in deliveries_by_sid

        # Invariant 4 — exclusion. No sid outside the customer room
        # received a delivery for that customer.
        outsiders = set(deliveries_by_sid) - members
        assert not outsiders, (
            f"sids {outsiders!r} are not logged in for customer "
            f"{makhachhang} but received balance_update deliveries"
        )

        # Every recipient delivery carries the right event + makhachhang.
        for delivery in rt.deliveries.get(makhachhang, []):
            assert delivery["event"] == NotificationService.BALANCE_UPDATE_EVENT
            assert delivery["data"]["makhachhang"] == makhachhang

    # Customers that received no push_balance_update must have no
    # deliveries at all, even if there are sids logged in for them.
    untouched = set(_CUSTOMER_POOL) - set(expected_per_customer)
    for c in untouched:
        assert not rt.deliveries.get(c), (
            f"customer {c} received no push_balance_update calls but the "
            f"fake recorded deliveries for it"
        )

    # No collateral fan-out: balance_update must not leak onto the
    # machine or operator channels.
    assert rt.machine_emits == []
    assert rt.operator_emits == []
