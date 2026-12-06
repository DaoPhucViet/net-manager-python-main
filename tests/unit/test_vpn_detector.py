"""Unit tests for ``server.app.services.vpn_detector.VPNDetector`` (task 5.2).

The detector is exercised against a fake :class:`MaytramRepo` and a fake
:class:`RealtimeServer` so the tests stay free of network and database I/O.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional

import pytest

from server.app.repositories.maytram_repo import Maytram
from server.app.services.vpn_detector import (
    PENDING_LOAIMAY,
    PENDING_TRANGTHAI,
    VPNDetector,
)


# ---------------------------------------------------------------------------
# Test doubles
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
    """Captures bind / emit calls without doing any networking."""

    def __init__(self, emit_should_fail: bool = False) -> None:
        self.bound: List[Dict[str, Any]] = []
        self.operator_emits: List[Dict[str, Any]] = []
        self._emit_fail = emit_should_fail

    async def bind_machine(self, mamay: int, sid: str) -> None:
        self.bound.append({"mamay": int(mamay), "sid": sid})

    async def emit_to_operators(self, event: str, data: dict) -> None:
        if self._emit_fail:
            raise RuntimeError("operator namespace offline")
        self.operator_emits.append({"event": event, "data": data})


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def known_machine() -> Maytram:
    return Maytram(
        mamay=42,
        tenmay="MAY-42",
        loaimay="THƯỜNG",
        trangthai="TRỐNG",
        vitri=None,
        ghichu=None,
        ipmay="26.1.2.3",
        ngaytao=None,
    )


@pytest.fixture
def repo(known_machine: Maytram) -> FakeMaytramRepo:
    return FakeMaytramRepo(rows=[known_machine])


@pytest.fixture
def rt() -> FakeRealtimeServer:
    return FakeRealtimeServer()


@pytest.fixture
def detector(repo: FakeMaytramRepo, rt: FakeRealtimeServer) -> VPNDetector:
    return VPNDetector(repo, rt)


# ---------------------------------------------------------------------------
# bind
# ---------------------------------------------------------------------------
class TestBind:
    def test_bind_joins_machine_room(
        self, detector: VPNDetector, rt: FakeRealtimeServer
    ) -> None:
        _run(detector.bind("sid-1", "26.1.2.3", 42))
        assert rt.bound == [{"mamay": 42, "sid": "sid-1"}]

    def test_bind_with_none_sid_is_noop(
        self, detector: VPNDetector, rt: FakeRealtimeServer
    ) -> None:
        _run(detector.bind(None, "26.1.2.3", 42))
        assert rt.bound == []

    def test_bind_normalises_str_mamay(
        self, detector: VPNDetector, rt: FakeRealtimeServer
    ) -> None:
        _run(detector.bind("sid-2", "26.1.2.3", "42"))
        assert rt.bound == [{"mamay": 42, "sid": "sid-2"}]


# ---------------------------------------------------------------------------
# resolve_ip
# ---------------------------------------------------------------------------
class TestResolveIp:
    def test_returns_mamay_for_known_ip(self, detector: VPNDetector) -> None:
        assert _run(detector.resolve_ip("26.1.2.3")) == 42

    def test_returns_none_for_unknown_ip(self, detector: VPNDetector) -> None:
        assert _run(detector.resolve_ip("26.99.99.99")) is None

    def test_returns_none_for_empty_ip(self, detector: VPNDetector) -> None:
        assert _run(detector.resolve_ip("")) is None
        assert _run(detector.resolve_ip(None)) is None  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# upsert_pending
# ---------------------------------------------------------------------------
class TestUpsertPending:
    def test_creates_pending_row_and_emits_once(
        self,
        detector: VPNDetector,
        repo: FakeMaytramRepo,
        rt: FakeRealtimeServer,
    ) -> None:
        new_id = _run(detector.upsert_pending("26.5.5.5", "PC-PENDING"))
        assert new_id is not None
        # Repo received exactly one insert with the documented sentinel
        # status / loaimay values.
        assert len(repo.insert_calls) == 1
        call = repo.insert_calls[0]
        assert call["ipmay"] == "26.5.5.5"
        assert call["tenmay"] == "PC-PENDING"
        assert call["trangthai"] == PENDING_TRANGTHAI
        assert call["loaimay"] == PENDING_LOAIMAY
        # Operator namespace was notified exactly once.
        assert len(rt.operator_emits) == 1
        emit = rt.operator_emits[0]
        assert emit["event"] == "pending_registration"
        assert emit["data"]["ip"] == "26.5.5.5"
        assert emit["data"]["default_name"] == "PC-PENDING"
        assert emit["data"]["mamay"] == new_id

    def test_emits_only_once_per_unknown_ip(
        self,
        detector: VPNDetector,
        repo: FakeMaytramRepo,
        rt: FakeRealtimeServer,
    ) -> None:
        _run(detector.upsert_pending("26.5.5.5", "PC-PENDING"))
        _run(detector.upsert_pending("26.5.5.5", "PC-PENDING"))
        _run(detector.upsert_pending("26.5.5.5", "OTHER"))
        # Three calls with the same IP - the first creates the row + emits,
        # the second / third short-circuit on the existing row and the
        # already-emitted suppression set.
        assert len(rt.operator_emits) == 1
        # Repo only inserted once because subsequent calls saw the row.
        assert len(repo.insert_calls) == 1

    def test_distinct_ips_each_get_their_own_event(
        self,
        detector: VPNDetector,
        rt: FakeRealtimeServer,
    ) -> None:
        _run(detector.upsert_pending("26.5.5.5", "A"))
        _run(detector.upsert_pending("26.6.6.6", "B"))
        assert [e["data"]["ip"] for e in rt.operator_emits] == [
            "26.5.5.5",
            "26.6.6.6",
        ]

    def test_existing_ip_with_row_does_not_insert_again(
        self,
        detector: VPNDetector,
        repo: FakeMaytramRepo,
        known_machine: Maytram,
    ) -> None:
        # Calling upsert_pending for an IP that already has a row should
        # reuse the existing MAMAY rather than create a duplicate.
        result = _run(detector.upsert_pending(known_machine.ipmay, "should-not-use"))
        assert result == known_machine.mamay
        assert repo.insert_calls == []

    def test_empty_ip_is_noop(
        self, detector: VPNDetector, repo: FakeMaytramRepo, rt: FakeRealtimeServer
    ) -> None:
        assert _run(detector.upsert_pending("", "X")) is None
        assert repo.insert_calls == []
        assert rt.operator_emits == []

    def test_emit_failure_does_not_lock_out_retry(
        self, repo: FakeMaytramRepo
    ) -> None:
        # Operator namespace offline -> emit raises. The detector must not
        # poison its suppression set, so a retry can succeed once the
        # operator process comes back online.
        rt = FakeRealtimeServer(emit_should_fail=True)
        det = VPNDetector(repo, rt)
        _run(det.upsert_pending("26.7.7.7", "PC-X"))
        assert det.pending_ips == frozenset()  # suppression cleared on failure

    def test_forget_pending_allows_resend(
        self,
        detector: VPNDetector,
        rt: FakeRealtimeServer,
    ) -> None:
        _run(detector.upsert_pending("26.5.5.5", "PC-PENDING"))
        detector.forget_pending("26.5.5.5")
        _run(detector.upsert_pending("26.5.5.5", "PC-PENDING"))
        assert len(rt.operator_emits) == 2


# ---------------------------------------------------------------------------
# pending_ips snapshot
# ---------------------------------------------------------------------------
class TestPendingIpsSnapshot:
    def test_returns_emitted_set(
        self, detector: VPNDetector
    ) -> None:
        _run(detector.upsert_pending("26.5.5.5", "A"))
        _run(detector.upsert_pending("26.6.6.6", "B"))
        assert detector.pending_ips == frozenset({"26.5.5.5", "26.6.6.6"})

    def test_snapshot_is_frozen(self, detector: VPNDetector) -> None:
        snap = detector.pending_ips
        with pytest.raises(AttributeError):
            snap.add("x")  # type: ignore[attr-defined]
