"""Property test for the pending registration round-trip.

Covers task 5.4 of the game-cafe-system-revamp spec.

**Property 17: Pending registration round-trip**

For any sequence of unknown-IP connections,
:meth:`VPNDetector.upsert_pending(ip, default_name)` emits exactly one
``pending_registration`` event per unique IP.  After
:meth:`MachineRegistry.confirm_pending(mamay, ip, tenmay)` for that IP:

* :meth:`VPNDetector.resolve_ip(ip)` returns ``mamay``;
* a subsequent ``upsert_pending(ip, ...)`` does **not** emit a new
  ``pending_registration`` event.

Hypothesis generates a sequence of (possibly repeated) IPs and a parallel
boolean mask deciding which unique IPs the operator confirms after the
initial fan-out.  The test then drives a fresh ``VPNDetector`` /
``MachineRegistry`` pair backed by an in-memory ``FakeMaytramRepo`` and
``FakeRealtimeServer`` and asserts the documented invariants.

**Validates: Requirements 8.3, 8.4**
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.repositories.maytram_repo import Maytram
from server.app.services.machine_registry import MachineRegistry
from server.app.services.vpn_detector import (
    PENDING_LOAIMAY,
    PENDING_TRANGTHAI,
    VPNDetector,
)


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Test doubles (mirrors of the fakes used in tests/unit/test_vpn_detector.py
# kept inline so the property module is self-contained)
# ---------------------------------------------------------------------------


class FakeMaytramRepo:
    """In-memory stand-in for :class:`MaytramRepo`."""

    def __init__(self, rows: Optional[List[Maytram]] = None) -> None:
        self._rows: List[Maytram] = list(rows or [])
        self._next_id = max((r.mamay for r in self._rows), default=0) + 1
        self.insert_calls: List[Dict[str, Any]] = []
        self.update_ip_calls: List[Dict[str, Any]] = []
        self.confirm_calls: List[Dict[str, Any]] = []

    async def find_by_ip(self, ipmay: str) -> Optional[Maytram]:
        for row in self._rows:
            if row.ipmay == ipmay:
                return row
        return None

    async def find_by_name(self, tenmay: str) -> Optional[Maytram]:
        for row in self._rows:
            if row.tenmay == tenmay:
                return row
        return None

    async def list(self) -> List[Maytram]:
        return sorted(self._rows, key=lambda r: r.mamay)

    async def insert(
        self,
        tenmay: str,
        loaimay: str,
        trangthai: str = "TRỐNG",
        ipmay: Optional[str] = None,
        vitri: Optional[str] = None,
        ghichu: Optional[str] = None,
    ) -> int:
        new_id = self._next_id
        self._next_id += 1
        row = Maytram(
            mamay=new_id,
            tenmay=tenmay,
            loaimay=loaimay,
            trangthai=trangthai,
            vitri=vitri,
            ghichu=ghichu,
            ipmay=ipmay,
            ngaytao=datetime.utcnow(),
        )
        self._rows.append(row)
        self.insert_calls.append(
            {
                "mamay": new_id,
                "tenmay": tenmay,
                "loaimay": loaimay,
                "trangthai": trangthai,
                "ipmay": ipmay,
            }
        )
        return new_id

    async def update_ip(self, mamay: int, ipmay: str) -> int:
        for idx, row in enumerate(self._rows):
            if row.mamay == mamay:
                self._rows[idx] = Maytram(**{**row.__dict__, "ipmay": ipmay})
                self.update_ip_calls.append({"mamay": mamay, "ipmay": ipmay})
                return 1
        return 0

    async def confirm_pending(
        self, mamay: int, tenmay: str, ipmay: str, trangthai: str = "TRỐNG"
    ) -> int:
        for idx, row in enumerate(self._rows):
            if row.mamay == mamay:
                self._rows[idx] = Maytram(
                    **{
                        **row.__dict__,
                        "tenmay": tenmay,
                        "ipmay": ipmay,
                        "trangthai": trangthai,
                    }
                )
                self.confirm_calls.append(
                    {
                        "mamay": mamay,
                        "tenmay": tenmay,
                        "ipmay": ipmay,
                        "trangthai": trangthai,
                    }
                )
                return 1
        return 0


class FakeRealtimeServer:
    """Captures ``bind_machine`` and ``emit_to_operators`` invocations."""

    def __init__(self) -> None:
        self.bound: List[Dict[str, Any]] = []
        self.operator_emits: List[Dict[str, Any]] = []

    async def bind_machine(self, mamay: int, sid: str) -> None:
        self.bound.append({"mamay": int(mamay), "sid": sid})

    async def emit_to_operators(self, event: str, data: dict) -> None:
        self.operator_emits.append({"event": event, "data": data})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run(coro):
    """Run ``coro`` on a fresh event loop so each Hypothesis example is
    isolated."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _pending_emits(rt: FakeRealtimeServer) -> List[str]:
    """Return the IP carried by every captured ``pending_registration``
    event, in the order they were emitted."""
    return [
        e["data"]["ip"]
        for e in rt.operator_emits
        if e["event"] == "pending_registration"
    ]


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------


# Constrain the IP universe so collisions are meaningful and the search
# space stays tractable for Hypothesis to shrink.
_IP_POOL = [f"26.1.1.{i}" for i in range(1, 9)]

_ip_strategy = st.sampled_from(_IP_POOL)
_default_name_strategy = st.text(min_size=1, max_size=16).filter(
    lambda s: s.strip() != ""
)
_tenmay_strategy = st.text(min_size=1, max_size=16).filter(
    lambda s: s.strip() != ""
)


@st.composite
def _ip_event_sequence(
    draw: st.DrawFn,
) -> List[Dict[str, str]]:
    """Generate a list of ``upsert_pending`` connection events."""
    size = draw(st.integers(min_value=1, max_value=15))
    events: List[Dict[str, str]] = []
    for _ in range(size):
        events.append(
            {
                "ip": draw(_ip_strategy),
                "default_name": draw(_default_name_strategy),
            }
        )
    return events


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------


@pytest.mark.property
@settings(
    max_examples=150,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    events=_ip_event_sequence(),
    confirm_mask=st.lists(st.booleans(), min_size=0, max_size=8),
    final_tenmay=_tenmay_strategy,
)
def test_pending_registration_round_trip(
    events: List[Dict[str, str]],
    confirm_mask: List[bool],
    final_tenmay: str,
) -> None:
    """Property 17: pending registration round-trip.

    Validates: Requirements 8.3, 8.4.
    """
    repo = FakeMaytramRepo()
    rt = FakeRealtimeServer()
    detector = VPNDetector(repo, rt)
    registry = MachineRegistry(repo, vpn_detector=detector)

    # ---- Phase 1: drive every connection event through upsert_pending ----
    mamay_by_ip: Dict[str, int] = {}
    seen_order: List[str] = []
    for event in events:
        ip = event["ip"]
        mamay = _run(detector.upsert_pending(ip, event["default_name"]))
        # upsert_pending must always surface a MAMAY for non-empty IPs.
        assert mamay is not None
        if ip not in mamay_by_ip:
            seen_order.append(ip)
        # The MAMAY assigned to an IP must remain stable across repeats.
        existing = mamay_by_ip.setdefault(ip, mamay)
        assert existing == mamay, (
            "VPNDetector.upsert_pending must reuse the existing MAMAY for "
            "a known IP rather than insert a duplicate row"
        )

    unique_ips = set(mamay_by_ip)

    # Invariant 1 (Req 8.3): exactly one ``pending_registration`` per unique
    # IP is emitted, in first-seen order.
    emitted_ips = _pending_emits(rt)
    assert emitted_ips == seen_order, (
        "Each unique IP must produce exactly one pending_registration "
        "event in first-seen order"
    )
    assert sorted(emitted_ips) == sorted(unique_ips)

    # Every emit carries the ``mamay`` recorded for the IP and the standard
    # event shape mandated by the design.
    for emit in rt.operator_emits:
        assert emit["event"] == "pending_registration"
        data = emit["data"]
        assert set(data.keys()) >= {"ip", "default_name", "mamay"}
        assert data["mamay"] == mamay_by_ip[data["ip"]]

    # ---- Phase 2: operator confirmations + idempotent re-connections ----
    # Pad ``confirm_mask`` so we can iterate over the full unique-IP list.
    sorted_unique = sorted(unique_ips)
    padded_mask = list(confirm_mask) + [False] * max(
        0, len(sorted_unique) - len(confirm_mask)
    )

    emit_count_after_phase1 = len(rt.operator_emits)
    confirmed_ips: set[str] = set()

    for ip, should_confirm in zip(sorted_unique, padded_mask):
        if not should_confirm:
            continue
        mamay = mamay_by_ip[ip]
        rowcount = _run(registry.confirm_pending(mamay, ip, final_tenmay))
        assert rowcount == 1
        confirmed_ips.add(ip)

        # Invariant 2 (Req 8.4): resolve_ip(ip) returns the confirmed mamay.
        resolved = _run(detector.resolve_ip(ip))
        assert resolved == mamay, (
            "After MachineRegistry.confirm_pending the IP must resolve to "
            "the confirmed MAMAY"
        )

        # Invariant 3 (Req 8.3): a subsequent upsert_pending for the same
        # IP must NOT emit a new pending_registration event.
        emit_count_before_reconnect = len(rt.operator_emits)
        replay_mamay = _run(detector.upsert_pending(ip, "RECONNECT"))
        assert replay_mamay == mamay, (
            "Reconnecting on a confirmed IP must surface the existing MAMAY"
        )
        assert len(rt.operator_emits) == emit_count_before_reconnect, (
            "upsert_pending on a confirmed IP must not emit a new "
            "pending_registration event"
        )

    # Phase 2 may only have reduced or kept the emit count. It must never
    # increase the total number of pending_registration events.
    assert len(rt.operator_emits) == emit_count_after_phase1

    # ---- Final sanity checks ----
    # Repository inserts mirror the unique-IP set: one insert per IP.
    inserted_ips = [call["ipmay"] for call in repo.insert_calls]
    assert sorted(inserted_ips) == sorted(unique_ips)
    # Pending-row sentinel values were used for the auto-created rows.
    for call in repo.insert_calls:
        assert call["trangthai"] == PENDING_TRANGTHAI
        assert call["loaimay"] == PENDING_LOAIMAY

    # Confirmed IPs no longer appear in the detector's emitted-suppression
    # set (forget_pending was called by MachineRegistry.confirm_pending).
    for ip in confirmed_ips:
        assert ip not in detector.pending_ips, (
            "MachineRegistry.confirm_pending must clear the suppression "
            "flag for the confirmed IP"
        )
