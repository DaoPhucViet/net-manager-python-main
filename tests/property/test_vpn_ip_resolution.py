"""Property-based test for VPN IP resolution.

Implements **Property 16: VPN IP resolution** from the
``game-cafe-system-revamp`` design document.

Validates: Requirements 8.1, 8.2

The property states that for any IP, ``VPNDetector.resolve_ip(ip)`` returns
the unique ``MAMAY`` whose ``IPMAY`` equals ``ip``, or ``None`` when no
``MAYTRAM`` row matches.

The tests reuse :class:`FakeMaytramRepo` and :class:`FakeRealtimeServer` from
``tests/unit/test_vpn_detector.py`` so the property exercises the real
:class:`VPNDetector` without touching a live database or Socket.IO server.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import pytest
from hypothesis import HealthCheck, assume, given, settings, strategies as st

from server.app.repositories.maytram_repo import Maytram
from server.app.services.vpn_detector import VPNDetector
from tests.unit.test_vpn_detector import FakeMaytramRepo, FakeRealtimeServer


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run(coro):
    """Synchronously drive an async coroutine inside a Hypothesis example."""
    return asyncio.run(coro)


def _make_machine(mamay: int, ipmay: Optional[str]) -> Maytram:
    """Build a minimal ``Maytram`` row for an IP-set under test."""
    return Maytram(
        mamay=mamay,
        tenmay=f"MAY-{mamay}",
        loaimay="THƯỜNG",
        trangthai="TRỐNG",
        vitri=None,
        ghichu=None,
        ipmay=ipmay,
        ngaytao=datetime(2024, 1, 1),
    )


def _build_detector(
    mappings: Dict[str, int],
) -> Tuple[VPNDetector, FakeMaytramRepo]:
    """Construct a detector pre-populated with ``ip -> mamay`` rows.

    A ``FakeRealtimeServer`` is provided because the constructor requires it,
    but ``resolve_ip`` never emits or binds, so it stays untouched.
    """
    rows = [_make_machine(mamay, ip) for ip, mamay in mappings.items()]
    repo = FakeMaytramRepo(rows=rows)
    rt = FakeRealtimeServer()
    return VPNDetector(repo, rt), repo


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Radmin VPN-style IPv4 strings. We constrain the address space deliberately
# so the generator produces realistic-looking IPs while still covering enough
# breadth to hit collisions when sampled together.
_ip = st.builds(
    lambda a, b, c, d: f"{a}.{b}.{c}.{d}",
    st.integers(min_value=1, max_value=255),
    st.integers(min_value=0, max_value=255),
    st.integers(min_value=0, max_value=255),
    st.integers(min_value=1, max_value=254),
)

# Distinct machine identifiers that fit comfortably into ``MAYTRAM.MAMAY``.
_mamay = st.integers(min_value=1, max_value=10_000)


# A registry: a set of unique (ip, mamay) pairs. Both axes are unique because
# the database enforces that an IP belongs to at most one machine, and our
# fake repo's ``find_by_ip`` returns the first match (so duplicates would
# break the uniqueness contract Property 16 asserts).
@st.composite
def _ip_mamay_mappings(draw) -> Dict[str, int]:
    size = draw(st.integers(min_value=0, max_value=8))
    ips = draw(
        st.lists(_ip, min_size=size, max_size=size, unique=True)
    )
    mamays = draw(
        st.lists(_mamay, min_size=size, max_size=size, unique=True)
    )
    return dict(zip(ips, mamays))


# ---------------------------------------------------------------------------
# Property 16 — known IPs resolve to their owning MAMAY; everything else is None
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(mappings=_ip_mamay_mappings(), query_ip=_ip)
@settings(
    max_examples=80,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_resolve_ip_returns_unique_mamay_or_none(
    mappings: Dict[str, int], query_ip: str
) -> None:
    """Validates: Requirements 8.1, 8.2

    For every (ip-set, query-ip) combination, ``resolve_ip`` returns:

    * the unique ``MAMAY`` registered for ``query_ip`` when one exists, or
    * ``None`` when no row matches.
    """
    detector, _repo = _build_detector(mappings)

    expected = mappings.get(query_ip)
    actual = _run(detector.resolve_ip(query_ip))

    assert actual == expected


# ---------------------------------------------------------------------------
# Property 16 — every registered IP resolves to its own MAMAY
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(mappings=_ip_mamay_mappings())
@settings(
    max_examples=60,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_every_registered_ip_resolves_to_its_owner(
    mappings: Dict[str, int],
) -> None:
    """Validates: Requirements 8.1, 8.2

    Looking up each IP in the registry returns the exact ``MAMAY`` it was
    inserted with. No registered IP is silently dropped or mis-mapped to a
    foreign machine.
    """
    detector, _repo = _build_detector(mappings)

    for ip, mamay in mappings.items():
        assert _run(detector.resolve_ip(ip)) == mamay


# ---------------------------------------------------------------------------
# Property 16 — unknown IPs always resolve to None
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(mappings=_ip_mamay_mappings(), unknown_ip=_ip)
@settings(
    max_examples=60,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_unknown_ips_resolve_to_none(
    mappings: Dict[str, int], unknown_ip: str
) -> None:
    """Validates: Requirements 8.1, 8.2

    An IP that is not present in the registry resolves to ``None`` even
    when the registry is densely populated.
    """
    assume(unknown_ip not in mappings)

    detector, _repo = _build_detector(mappings)
    assert _run(detector.resolve_ip(unknown_ip)) is None


# ---------------------------------------------------------------------------
# Property 16 — empty / None inputs short-circuit to None
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(mappings=_ip_mamay_mappings(), blank=st.sampled_from(["", None]))
@settings(max_examples=20, deadline=None)
def test_empty_or_none_ip_resolves_to_none(
    mappings: Dict[str, int], blank
) -> None:  # type: ignore[no-untyped-def]
    """Validates: Requirements 8.1, 8.2

    The detector treats empty strings and ``None`` as "no IP supplied" and
    returns ``None`` regardless of the registry contents.
    """
    detector, _repo = _build_detector(mappings)
    assert _run(detector.resolve_ip(blank)) is None
