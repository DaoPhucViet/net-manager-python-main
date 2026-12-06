"""Unit tests for ``server.app.services.machine_registry.MachineRegistry``.

Task 5.2: confirm_pending, update_ip and list. Exercised against the same
``FakeMaytramRepo`` used by the VPNDetector tests.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import List, Optional

import pytest

from server.app.repositories.maytram_repo import Maytram
from server.app.services.machine_registry import MachineRegistry
from server.app.services.vpn_detector import VPNDetector

from .test_vpn_detector import FakeMaytramRepo, FakeRealtimeServer


def _run(coro):
    return asyncio.run(coro)


def _machine(
    mamay: int,
    tenmay: str = "PC",
    ipmay: Optional[str] = None,
    trangthai: str = "BẢO TRÌ",
) -> Maytram:
    return Maytram(
        mamay=mamay,
        tenmay=tenmay,
        loaimay="THƯỜNG",
        trangthai=trangthai,
        vitri=None,
        ghichu=None,
        ipmay=ipmay,
        ngaytao=datetime.utcnow(),
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def initial_rows() -> List[Maytram]:
    return [
        _machine(1, "MAY-01", ipmay="26.1.1.1", trangthai="TRỐNG"),
        _machine(2, "PENDING-A", ipmay="26.2.2.2", trangthai="BẢO TRÌ"),
        _machine(3, "MAY-03", ipmay=None, trangthai="TRỐNG"),
    ]


@pytest.fixture
def repo(initial_rows: List[Maytram]) -> FakeMaytramRepo:
    return FakeMaytramRepo(rows=initial_rows)


@pytest.fixture
def registry(repo: FakeMaytramRepo) -> MachineRegistry:
    return MachineRegistry(repo)


# ---------------------------------------------------------------------------
# confirm_pending
# ---------------------------------------------------------------------------
class TestConfirmPending:
    def test_flips_pending_row_to_active(
        self, registry: MachineRegistry, repo: FakeMaytramRepo
    ) -> None:
        rowcount = _run(registry.confirm_pending(2, "26.2.2.2", "MAY-02"))
        assert rowcount == 1
        assert len(repo.confirm_calls) == 1
        call = repo.confirm_calls[0]
        assert call == {
            "mamay": 2,
            "tenmay": "MAY-02",
            "ipmay": "26.2.2.2",
            "trangthai": "TRỐNG",
        }
        # Verify state actually changed in the fake repo.
        rows = _run(repo.list())
        confirmed = next(r for r in rows if r.mamay == 2)
        assert confirmed.tenmay == "MAY-02"
        assert confirmed.trangthai == "TRỐNG"

    def test_clears_vpn_pending_flag_when_attached(
        self, repo: FakeMaytramRepo
    ) -> None:
        rt = FakeRealtimeServer()
        detector = VPNDetector(repo, rt)
        # Simulate the prior pending_registration event so the IP is in
        # the suppression set.
        _run(detector.upsert_pending("26.9.9.9", "PC-X"))
        assert "26.9.9.9" in detector.pending_ips

        registry = MachineRegistry(repo, vpn_detector=detector)
        # The pending row that VPNDetector inserted will have a fresh id.
        rows = _run(repo.list())
        new_row = next(r for r in rows if r.ipmay == "26.9.9.9")

        _run(registry.confirm_pending(new_row.mamay, "26.9.9.9", "MAY-NEW"))
        assert "26.9.9.9" not in detector.pending_ips

    def test_rejects_missing_arguments(
        self, registry: MachineRegistry
    ) -> None:
        with pytest.raises(ValueError):
            _run(registry.confirm_pending(None, "26.2.2.2", "MAY-02"))  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            _run(registry.confirm_pending(2, "", "MAY-02"))
        with pytest.raises(ValueError):
            _run(registry.confirm_pending(2, "26.2.2.2", ""))


# ---------------------------------------------------------------------------
# update_ip
# ---------------------------------------------------------------------------
class TestUpdateIp:
    def test_delegates_to_repo(
        self, registry: MachineRegistry, repo: FakeMaytramRepo
    ) -> None:
        rowcount = _run(registry.update_ip(3, "26.3.3.3"))
        assert rowcount == 1
        assert repo.update_ip_calls == [{"mamay": 3, "ipmay": "26.3.3.3"}]

    def test_returns_zero_when_machine_missing(
        self, registry: MachineRegistry
    ) -> None:
        rowcount = _run(registry.update_ip(999, "26.0.0.0"))
        assert rowcount == 0

    def test_rejects_invalid_input(self, registry: MachineRegistry) -> None:
        with pytest.raises(ValueError):
            _run(registry.update_ip(None, "26.0.0.0"))  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            _run(registry.update_ip(1, ""))


# ---------------------------------------------------------------------------
# list
# ---------------------------------------------------------------------------
class TestList:
    def test_returns_all_rows_sorted_by_mamay(
        self, registry: MachineRegistry, initial_rows: List[Maytram]
    ) -> None:
        rows = _run(registry.list())
        assert [r.mamay for r in rows] == sorted(r.mamay for r in initial_rows)

    def test_empty_repo_returns_empty_list(self) -> None:
        registry = MachineRegistry(FakeMaytramRepo(rows=[]))
        assert _run(registry.list()) == []
