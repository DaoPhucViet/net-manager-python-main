"""Property-based tests for targeted notification delivery.

Implements **Property 8: Targeted notification delivery** from the
``game-cafe-system-revamp`` design document.

Validates: Requirements 6.1, 5.6

The property states that for any pair of sets ``(online_set, target_set)``,
:meth:`NotificationService.push(targets, ...)` emits **exactly one**
``notification`` per machine in ``target_set ∩ online_set`` and to
**none** outside it.

Hypothesis generates the universe of machine ids, an arbitrary online
subset, and an arbitrary operator-supplied target list (which may include
duplicates, ids that are offline, or ids that are not in the online
universe at all). The property is verified via a :class:`FakeRealtimeServer`
that captures every ``emit_to_machine`` call.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, Iterable, List, Set

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.notification_service import NotificationService


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Test double — mirrors tests/unit/test_notification_service.FakeRealtimeServer
# but kept inline so the property module is self-contained.
# ---------------------------------------------------------------------------


class FakeRealtimeServer:
    """Captures notification emits and tracks per-machine online state."""

    def __init__(self, online: Iterable[int] = ()) -> None:
        self._online: Set[int] = {int(m) for m in online}
        self.machine_emits: List[Dict[str, Any]] = []
        self.customer_emits: List[Dict[str, Any]] = []

    # --- Presence -----------------------------------------------------
    def set_online(self, mamay: int) -> None:
        self._online.add(int(mamay))

    def set_offline(self, mamay: int) -> None:
        self._online.discard(int(mamay))

    def is_online(self, mamay: int) -> bool:
        try:
            return int(mamay) in self._online
        except (TypeError, ValueError):
            return False

    # --- Emits --------------------------------------------------------
    async def emit_to_machine(self, mamay: int, event: str, data: dict) -> None:
        self.machine_emits.append(
            {"mamay": int(mamay), "event": event, "data": dict(data)}
        )

    async def emit_to_customer(
        self, makhachhang: int, event: str, data: dict
    ) -> None:  # pragma: no cover - unused in this property
        self.customer_emits.append(
            {"makhachhang": int(makhachhang), "event": event, "data": dict(data)}
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run(coro):
    """Drive an async coroutine on a fresh event loop per Hypothesis example."""
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# A small bounded universe keeps the search space tight while still allowing
# every interesting overlap pattern between ``online_set`` and ``target_set``.
_UNIVERSE: tuple[int, ...] = tuple(range(1, 11))

_machine_id = st.sampled_from(_UNIVERSE)
_online_set = st.sets(_machine_id, max_size=len(_UNIVERSE))

# ``targets`` is a *list* (operator input may carry duplicates) drawn from
# the same universe so it can fully overlap, partially overlap, or be
# entirely disjoint from the online set.
_targets = st.lists(_machine_id, min_size=0, max_size=20)

_severity = st.sampled_from(("info", "warning", "error"))
_text = st.text(min_size=0, max_size=32)


# ---------------------------------------------------------------------------
# Property 8 — exactly one emit per machine in (target_set ∩ online_set),
# none elsewhere.
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(
    online=_online_set,
    targets=_targets,
    title=_text,
    body=_text,
    severity=_severity,
)
@settings(
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_push_emits_once_per_target_intersect_online(
    online: Set[int],
    targets: List[int],
    title: str,
    body: str,
    severity: str,
) -> None:
    """Validates: Requirements 6.1, 5.6

    For every ``(online_set, target_set)`` pair, ``push`` must:

    * emit exactly one ``notification`` per machine in
      ``target_set ∩ online_set`` (each into its ``machine:<mamay>`` room),
    * never emit to a machine outside that intersection — including
      online-but-untargeted machines and offline-but-targeted machines.
    """
    realtime = FakeRealtimeServer(online=online)
    service = NotificationService(realtime)

    _run(service.push(targets, title, body, severity=severity))

    target_set: Set[int] = {int(t) for t in targets}
    expected: Set[int] = target_set & set(online)

    actual_targets: List[int] = [e["mamay"] for e in realtime.machine_emits]

    # Exactly one emit per machine in the intersection — no duplicates even
    # when the operator passes the same id repeatedly.
    assert len(actual_targets) == len(expected), (
        f"expected {len(expected)} emits for intersection {sorted(expected)}, "
        f"got {len(actual_targets)} for targets={targets!r} online={sorted(online)!r}"
    )
    assert set(actual_targets) == expected
    assert len(set(actual_targets)) == len(actual_targets), (
        f"duplicate emits detected: {actual_targets!r}"
    )

    # Every emit is a ``notification`` carrying the operator-supplied payload.
    for emit in realtime.machine_emits:
        assert emit["event"] == NotificationService.NOTIFICATION_EVENT
        data = emit["data"]
        assert data["title"] == str(title)
        assert data["body"] == str(body)
        assert data["severity"] == severity
        assert "ts" in data and isinstance(data["ts"], str)

    # Online-but-untargeted machines must never receive an emit.
    untargeted_online = set(online) - target_set
    assert untargeted_online.isdisjoint(actual_targets), (
        f"online-but-untargeted machines received an emit: "
        f"{sorted(untargeted_online & set(actual_targets))!r}"
    )

    # Offline-but-targeted machines must never receive an emit.
    offline_targets = target_set - set(online)
    assert offline_targets.isdisjoint(actual_targets), (
        f"offline-but-targeted machines received an emit: "
        f"{sorted(offline_targets & set(actual_targets))!r}"
    )

    # The customer fan-out path is unrelated and must remain untouched.
    assert realtime.customer_emits == []


# ---------------------------------------------------------------------------
# Property 8 (corollary) — repeated ids in ``targets`` collapse to one emit
# per online machine. This exercises the de-duplication contract called out
# in :class:`NotificationService.push`.
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(
    online=_online_set,
    base_targets=st.lists(_machine_id, min_size=1, max_size=8),
    repeats=st.integers(min_value=1, max_value=5),
)
@settings(
    max_examples=80,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_push_deduplicates_repeated_targets(
    online: Set[int],
    base_targets: List[int],
    repeats: int,
) -> None:
    """Validates: Requirements 6.1

    Replicating the same target list ``repeats`` times within a single
    ``push`` call must still produce at most one emit per machine in
    ``base_targets ∩ online_set``.
    """
    realtime = FakeRealtimeServer(online=online)
    service = NotificationService(realtime)

    duplicated_targets: List[int] = list(base_targets) * repeats
    _run(service.push(duplicated_targets, "T", "B"))

    expected: Set[int] = set(base_targets) & set(online)
    actual_targets: List[int] = [e["mamay"] for e in realtime.machine_emits]

    assert set(actual_targets) == expected
    assert len(actual_targets) == len(expected), (
        f"de-duplication failed: emits={actual_targets!r} "
        f"targets={duplicated_targets!r} online={sorted(online)!r}"
    )
