"""Unit tests for :class:`server.app.services.session_manager.SessionManager`.

The session manager is exercised end-to-end against fully synthetic
collaborators (``Fake*Repo`` / ``FakeRealtimeServer`` / ``FakeLogService`` /
``FakeBillingTimer``) so each test runs deterministically without
hitting ``pyodbc`` or the real Socket.IO stack.

Validates: Requirements 7.3, 7.4, 7.8, 9.4, 9.5.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, time as _time, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

import pytest

from server.app.services.session_manager import (
    ActiveSession,
    CustomerNotFoundError,
    DepositRequiredError,
    LOG_ACTION_SESSION_END,
    LOG_ACTION_SESSION_START,
    MAYTRAM_STATUS_IDLE,
    MAYTRAM_STATUS_IN_USE,
    MachineBusyError,
    MachineNotFoundError,
    PHIENCHOI_STATUS_ACTIVE,
    PHIENCHOI_STATUS_ENDED,
    PriceMissingError,
    SessionManager,
    SessionManagerError,
    SessionNotFoundError,
    SessionStartResult,
)


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class FakeKhachhangRepo:
    """Returns scripted ``Khachhang`` rows."""

    def __init__(self, rows: Optional[Dict[int, Any]] = None) -> None:
        self._rows = dict(rows or {})
        self.get_calls: List[int] = []

    async def get(self, makhachhang: int) -> Any:
        self.get_calls.append(int(makhachhang))
        return self._rows.get(int(makhachhang))


class FakeMaytramRepo:
    def __init__(self, rows: Optional[Dict[int, Any]] = None) -> None:
        self._rows = dict(rows or {})
        self.update_status_calls: List[Tuple[int, str]] = []

    async def get(self, mamay: int) -> Any:
        return self._rows.get(int(mamay))

    async def update_status(self, mamay: int, trangthai: str) -> int:
        self.update_status_calls.append((int(mamay), str(trangthai)))
        # Mutate the in-memory row so subsequent reads see the new state.
        existing = self._rows.get(int(mamay))
        if existing is not None:
            self._rows[int(mamay)] = SimpleNamespace(
                **{**existing.__dict__, "trangthai": trangthai}
            )
        return 1


class FakeBanggiaRepo:
    def __init__(
        self,
        *,
        result: Any = None,
        results: Optional[List[Any]] = None,
    ) -> None:
        if results is not None:
            self._queue: List[Any] = list(results)
            self._default = None
        else:
            self._queue = []
            self._default = result
        self.calls: List[Tuple[str, str, Any]] = []

    async def find_applicable(self, loaimay: str, loaingay: str, at: Any) -> Any:
        self.calls.append((loaimay, loaingay, at))
        if self._queue:
            return self._queue.pop(0)
        return self._default


class FakePhienchoiRepo:
    def __init__(
        self,
        *,
        next_id: int = 1000,
        get_rows: Optional[Dict[int, Any]] = None,
    ) -> None:
        self._next_id = next_id
        self._get_rows = dict(get_rows or {})
        self.inserts: List[Dict[str, Any]] = []
        self.finalises: List[Dict[str, Any]] = []

    async def insert(
        self,
        makhachhang: Optional[int],
        mamay: int,
        thoigianbatdau: datetime,
        dongiagio: Decimal,
        trangthai: str = PHIENCHOI_STATUS_ACTIVE,
    ) -> int:
        new_id = self._next_id
        self._next_id += 1
        self.inserts.append(
            {
                "maphien": new_id,
                "makhachhang": makhachhang,
                "mamay": mamay,
                "thoigianbatdau": thoigianbatdau,
                "dongiagio": dongiagio,
                "trangthai": trangthai,
            }
        )
        # Auto-register a row for ``get`` so ``end`` finds it.
        self._get_rows[new_id] = SimpleNamespace(
            maphien=new_id,
            makhachhang=makhachhang,
            mamay=mamay,
            thoigianbatdau=thoigianbatdau,
            thoigianketthuc=None,
            tongthoigianphut=0,
            dongiagio=dongiagio,
            thanhtien=Decimal("0"),
            trangthai=trangthai,
        )
        return new_id

    async def get(self, maphien: int) -> Any:
        return self._get_rows.get(int(maphien))

    async def finalize(
        self,
        maphien: int,
        thoigianketthuc: datetime,
        tongthoigianphut: int,
        thanhtien: Decimal,
        trangthai: str = PHIENCHOI_STATUS_ENDED,
    ) -> int:
        self.finalises.append(
            {
                "maphien": maphien,
                "thoigianketthuc": thoigianketthuc,
                "tongthoigianphut": tongthoigianphut,
                "thanhtien": thanhtien,
                "trangthai": trangthai,
            }
        )
        return 1


class FakeHoadonRepo:
    def __init__(self, *, next_id: int = 5000) -> None:
        self._next_id = next_id
        self.inserts: List[Dict[str, Any]] = []

    async def insert(self, **kwargs: Any) -> int:
        new_id = self._next_id
        self._next_id += 1
        self.inserts.append({"mahoadon": new_id, **kwargs})
        return new_id


class FakeChitiethoadonRepo:
    def __init__(self) -> None:
        self.inserts: List[Dict[str, Any]] = []

    async def insert(self, **kwargs: Any) -> int:
        self.inserts.append(kwargs)
        return len(self.inserts)


class FakeLogService:
    def __init__(self) -> None:
        self.entries: List[Dict[str, Any]] = []

    async def append(
        self,
        action: str,
        target_type: Optional[str],
        target_id: Optional[int],
        actor: Dict[str, Any],
        details: Optional[Dict[str, Any]] = None,
    ) -> int:
        self.entries.append(
            {
                "action": action,
                "target_type": target_type,
                "target_id": target_id,
                "actor": dict(actor),
                "details": dict(details or {}),
            }
        )
        return len(self.entries)


class FakeRealtimeServer:
    def __init__(self) -> None:
        self.machine_emits: List[Tuple[int, str, dict]] = []
        self.operator_emits: List[Tuple[str, dict]] = []

    async def emit_to_machine(self, mamay: int, event: str, data: dict) -> None:
        self.machine_emits.append((int(mamay), event, dict(data)))

    async def emit_to_operators(self, event: str, data: dict) -> None:
        self.operator_emits.append((event, dict(data)))


class FakeBillingTimer:
    """Records the constructor call and ``cancel`` invocations."""

    instances: List["FakeBillingTimer"] = []

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = dict(kwargs)
        self.cancelled = False
        self.run_called = False
        FakeBillingTimer.instances.append(self)

    def cancel(self) -> None:
        self.cancelled = True

    async def run(self) -> None:
        self.run_called = True
        # Sleep for a long time so the task stays alive until cancelled.
        try:
            await asyncio.sleep(3600)
        except asyncio.CancelledError:
            return


def _make_factory() -> Tuple[Any, List[FakeBillingTimer]]:
    """Return a factory that builds :class:`FakeBillingTimer` and tracks them."""
    instances: List[FakeBillingTimer] = []

    def factory(**kwargs: Any) -> FakeBillingTimer:
        timer = FakeBillingTimer(**kwargs)
        instances.append(timer)
        return timer

    return factory, instances


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _build(
    *,
    customers: Optional[Dict[int, Any]] = None,
    machines: Optional[Dict[int, Any]] = None,
    banggia_result: Any = None,
    phienchoi_next_id: int = 1000,
    hoadon_next_id: int = 5000,
    clock: Optional[datetime] = None,
    timer_factory: Optional[Any] = None,
) -> Tuple[
    SessionManager,
    Dict[str, Any],
]:
    khachhang = FakeKhachhangRepo(customers)
    maytram = FakeMaytramRepo(machines)
    banggia = FakeBanggiaRepo(result=banggia_result)
    phienchoi = FakePhienchoiRepo(next_id=phienchoi_next_id)
    hoadon = FakeHoadonRepo(next_id=hoadon_next_id)
    chitiet = FakeChitiethoadonRepo()
    log = FakeLogService()
    realtime = FakeRealtimeServer()

    if timer_factory is None:
        timer_factory, _ = _make_factory()

    # Synthetic clock that returns a fixed start time on the first call
    # and advances by exactly 1 hour on the second call (used by the
    # ``end`` flow). Tests that need a different elapsed window inject
    # their own ``time_func``.
    state = {"calls": 0}
    base = clock or datetime(2025, 1, 6, 12, 0, 0, tzinfo=timezone.utc)

    def time_func() -> datetime:
        idx = state["calls"]
        state["calls"] += 1
        if idx == 0:
            return base
        return base + timedelta(hours=1)

    sm = SessionManager(
        khachhang_repo=khachhang,
        maytram_repo=maytram,
        banggia_repo=banggia,
        phienchoi_repo=phienchoi,
        hoadon_repo=hoadon,
        chitiethoadon_repo=chitiet,
        log_service=log,
        realtime_server=realtime,
        billing_timer_factory=timer_factory,
        time_func=time_func,
        loaingay_func=lambda _at: "NGÀY THƯỜNG",
    )

    return sm, {
        "khachhang": khachhang,
        "maytram": maytram,
        "banggia": banggia,
        "phienchoi": phienchoi,
        "hoadon": hoadon,
        "chitiet": chitiet,
        "log": log,
        "realtime": realtime,
    }


def _make_customer(
    makhachhang: int = 7, sodu: Decimal = Decimal("100000"), hoten: str = "Nguyen Van A"
) -> SimpleNamespace:
    return SimpleNamespace(
        makhachhang=makhachhang, hoten=hoten, sodu=sodu, tendangnhap="user"
    )


def _make_machine(
    mamay: int = 3, loaimay: str = "THƯỜNG", trangthai: str = "TRỐNG"
) -> SimpleNamespace:
    return SimpleNamespace(
        mamay=mamay,
        tenmay=f"MAY-{mamay:02d}",
        loaimay=loaimay,
        trangthai=trangthai,
    )


def _make_banggia(dongiagio: Decimal = Decimal("6000")) -> SimpleNamespace:
    return SimpleNamespace(
        mabanggia=1,
        loaimay="THƯỜNG",
        loaingay="NGÀY THƯỜNG",
        giobatdau=_time(0, 0),
        gioketthuc=_time(23, 59),
        dongiagio=dongiagio,
        trangthai="ÁP DỤNG",
    )


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# start: 6-step transaction (Req 7.3, 9.4)
# ---------------------------------------------------------------------------
class TestStartHappyPath:
    def test_returns_session_start_result_with_frozen_rate_and_balance(self) -> None:
        sm, fakes = _build(
            customers={7: _make_customer(sodu=Decimal("50000"))},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(Decimal("6000")),
        )

        result = _run(sm.start(makhachhang=7, mamay=3))

        assert isinstance(result, SessionStartResult)
        assert result.dongiagio == Decimal("6000")
        assert result.sodu == Decimal("50000")
        assert result.maphien == 1000
        assert isinstance(result.server_time, datetime)

    def test_executes_six_steps_in_order(self) -> None:
        """Property: the six steps run in the documented sequence.

        We check the relative ordering via the side-effect timestamps
        captured by each fake (insert-vs-update vs log append).
        """
        sm, fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )

        timeline: List[str] = []

        # Wrap each fake method to record the call order.
        original_get = fakes["khachhang"].get

        async def tracked_get(makhachhang: int) -> Any:
            timeline.append("read_sodu")
            return await original_get(makhachhang)

        fakes["khachhang"].get = tracked_get  # type: ignore[assignment]

        original_find = fakes["banggia"].find_applicable

        async def tracked_find(loaimay: str, loaingay: str, at: Any) -> Any:
            timeline.append("lookup_banggia")
            return await original_find(loaimay, loaingay, at)

        fakes["banggia"].find_applicable = tracked_find  # type: ignore[assignment]

        original_insert = fakes["phienchoi"].insert

        async def tracked_insert(**kwargs: Any) -> int:
            timeline.append("insert_phienchoi")
            return await original_insert(**kwargs)

        fakes["phienchoi"].insert = tracked_insert  # type: ignore[assignment]

        original_update = fakes["maytram"].update_status

        async def tracked_update(mamay: int, trangthai: str) -> int:
            timeline.append("update_maytram")
            return await original_update(mamay, trangthai)

        fakes["maytram"].update_status = tracked_update  # type: ignore[assignment]

        original_append = fakes["log"].append

        async def tracked_append(**kwargs: Any) -> int:
            timeline.append(f"log:{kwargs['action']}")
            return await original_append(**kwargs)

        fakes["log"].append = tracked_append  # type: ignore[assignment]

        async def run_and_capture() -> None:
            # Replace the timer factory in-place via a tiny wrapper that
            # also records the spawn step.
            original_factory = sm._timer_factory  # type: ignore[attr-defined]

            def wrapper(**kwargs: Any) -> Any:
                timeline.append("spawn_billing_timer")
                return original_factory(**kwargs)

            sm._timer_factory = wrapper  # type: ignore[attr-defined]
            await sm.start(makhachhang=7, mamay=3)

        _run(run_and_capture())

        # Drop ``read_sodu`` (machine.get is a sub-step of step 1) and
        # assert the documented ordering of the visible side-effects.
        assert timeline == [
            "read_sodu",
            "lookup_banggia",
            "insert_phienchoi",
            "update_maytram",
            "spawn_billing_timer",
            "log:SESSION_START",
        ]

    def test_inserts_phienchoi_with_frozen_dongiagio(self) -> None:
        sm, fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(Decimal("8000")),
        )

        _run(sm.start(7, 3))

        inserts = fakes["phienchoi"].inserts
        assert len(inserts) == 1
        row = inserts[0]
        assert row["dongiagio"] == Decimal("8000")
        assert row["trangthai"] == PHIENCHOI_STATUS_ACTIVE
        assert row["mamay"] == 3
        assert row["makhachhang"] == 7

    def test_updates_maytram_to_in_use(self) -> None:
        sm, fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )

        _run(sm.start(7, 3))

        assert fakes["maytram"].update_status_calls == [(3, MAYTRAM_STATUS_IN_USE)]

    def test_spawns_billing_timer_with_frozen_rate_and_balance(self) -> None:
        factory, instances = _make_factory()
        sm, fakes = _build(
            customers={7: _make_customer(sodu=Decimal("75000"))},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(Decimal("6000")),
            timer_factory=factory,
        )

        _run(sm.start(7, 3))

        assert len(instances) == 1
        timer = instances[0]
        assert timer.kwargs["maphien"] == 1000
        assert timer.kwargs["mamay"] == 3
        assert timer.kwargs["makhachhang"] == 7
        assert timer.kwargs["dongiagio"] == Decimal("6000")
        assert timer.kwargs["balance_initial"] == Decimal("75000")
        assert timer.kwargs["loaimay"] == "THƯỜNG"

    def test_appends_session_start_log_with_actor_and_details(self) -> None:
        sm, fakes = _build(
            customers={
                7: _make_customer(sodu=Decimal("50000"), hoten="Nguyen Van A")
            },
            machines={3: _make_machine()},
            banggia_result=_make_banggia(Decimal("6000")),
        )

        _run(sm.start(7, 3))

        entries = [e for e in fakes["log"].entries if e["action"] == LOG_ACTION_SESSION_START]
        assert len(entries) == 1
        entry = entries[0]
        assert entry["target_type"] == "PHIENCHOI"
        assert entry["target_id"] == 1000
        assert entry["actor"] == {"type": "CUSTOMER", "id": 7, "name": "Nguyen Van A"}
        assert entry["details"]["mamay"] == 3
        assert entry["details"]["loaimay"] == "THƯỜNG"
        assert entry["details"]["dongiagio"] == "6000"
        assert entry["details"]["sodu"] == "50000"

    def test_tracks_active_session_in_memory(self) -> None:
        sm, _fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )

        _run(sm.start(7, 3))

        active = sm.active_session_for_machine(3)
        assert isinstance(active, ActiveSession)
        assert active.maphien == 1000
        assert active.makhachhang == 7
        assert active.mamay == 3
        assert active.dongiagio == Decimal("6000")
        assert sm.active_sessions() == [active]


# ---------------------------------------------------------------------------
# start: failure branches (Req 7.4, 9.6)
# ---------------------------------------------------------------------------
class TestStartFailures:
    def test_raises_deposit_required_when_sodu_zero(self) -> None:
        sm, fakes = _build(
            customers={7: _make_customer(sodu=Decimal("0"))},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )

        with pytest.raises(DepositRequiredError) as exc_info:
            _run(sm.start(7, 3))

        assert exc_info.value.makhachhang == 7
        assert exc_info.value.sodu == Decimal("0")
        # No PHIENCHOI inserted, no MAYTRAM mutation, no log entry.
        assert fakes["phienchoi"].inserts == []
        assert fakes["maytram"].update_status_calls == []
        assert fakes["log"].entries == []

    def test_raises_deposit_required_when_sodu_negative(self) -> None:
        sm, _fakes = _build(
            customers={7: _make_customer(sodu=Decimal("-1"))},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )

        with pytest.raises(DepositRequiredError):
            _run(sm.start(7, 3))

    def test_raises_machine_busy_when_session_already_active(self) -> None:
        sm, _fakes = _build(
            customers={7: _make_customer(), 8: _make_customer(makhachhang=8)},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )
        _run(sm.start(7, 3))

        with pytest.raises(MachineBusyError):
            _run(sm.start(8, 3))

    def test_raises_price_missing_when_banggia_lookup_returns_none(self) -> None:
        sm, fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=None,
        )

        with pytest.raises(PriceMissingError):
            _run(sm.start(7, 3))

        # Step 3+ must not run when the price book is missing.
        assert fakes["phienchoi"].inserts == []
        assert fakes["maytram"].update_status_calls == []

    def test_raises_customer_not_found(self) -> None:
        sm, _fakes = _build(
            customers={},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )

        with pytest.raises(CustomerNotFoundError):
            _run(sm.start(7, 3))

    def test_raises_machine_not_found(self) -> None:
        sm, _fakes = _build(
            customers={7: _make_customer()},
            machines={},
            banggia_result=_make_banggia(),
        )

        with pytest.raises(MachineNotFoundError):
            _run(sm.start(7, 3))


# ---------------------------------------------------------------------------
# end (Req 7.8, 9.5)
# ---------------------------------------------------------------------------
class TestEnd:
    def test_returns_final_cost_computed_from_frozen_rate(self) -> None:
        # 1 hour of play at 6000 VND/h = 6000 VND exactly.
        sm, fakes = _build(
            customers={7: _make_customer(sodu=Decimal("100000"))},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(Decimal("6000")),
        )

        result = _run(sm.start(7, 3))
        final_cost = _run(sm.end(result.maphien, reason="logout_request"))

        assert final_cost == Decimal("6000")

    def test_writes_tongthoigianphut_dongiagio_thanhtien_to_phienchoi(self) -> None:
        sm, fakes = _build(
            customers={7: _make_customer(sodu=Decimal("100000"))},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(Decimal("6000")),
        )

        result = _run(sm.start(7, 3))
        _run(sm.end(result.maphien, reason="logout_request"))

        finalises = fakes["phienchoi"].finalises
        assert len(finalises) == 1
        row = finalises[0]
        assert row["maphien"] == result.maphien
        assert row["tongthoigianphut"] == 60  # 1 hour
        assert row["thanhtien"] == Decimal("6000")
        assert row["trangthai"] == PHIENCHOI_STATUS_ENDED
        assert isinstance(row["thoigianketthuc"], datetime)

    def test_inserts_hoadon_and_chitiethoadon_rows(self) -> None:
        sm, fakes = _build(
            customers={7: _make_customer(sodu=Decimal("100000"))},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(Decimal("6000")),
        )

        result = _run(sm.start(7, 3))
        _run(sm.end(result.maphien, reason="logout_request"))

        # HOADON
        assert len(fakes["hoadon"].inserts) == 1
        invoice = fakes["hoadon"].inserts[0]
        assert invoice["makhachhang"] == 7
        assert invoice["maphien"] == result.maphien
        assert invoice["tongtiengio"] == Decimal("6000")
        assert invoice["tongtiendichvu"] == Decimal("0")
        assert invoice["tongthanhtoan"] == Decimal("6000")

        # CHITIETHOADON
        assert len(fakes["chitiet"].inserts) == 1
        line = fakes["chitiet"].inserts[0]
        assert line["mahoadon"] == invoice["mahoadon"]
        assert line["soluong"] == 60
        assert line["dongia"] == Decimal("6000")
        assert line["thanhtien"] == Decimal("6000")

    def test_flips_maytram_back_to_idle(self) -> None:
        sm, fakes = _build(
            customers={7: _make_customer(sodu=Decimal("100000"))},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )

        result = _run(sm.start(7, 3))
        _run(sm.end(result.maphien, reason="logout_request"))

        # Two updates: in-use on start, idle on end.
        assert fakes["maytram"].update_status_calls == [
            (3, MAYTRAM_STATUS_IN_USE),
            (3, MAYTRAM_STATUS_IDLE),
        ]

    def test_appends_session_end_log_with_reason_and_cost(self) -> None:
        sm, fakes = _build(
            customers={7: _make_customer(sodu=Decimal("100000"))},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(Decimal("6000")),
        )

        result = _run(sm.start(7, 3))
        _run(sm.end(result.maphien, reason="out_of_balance"))

        end_entries = [e for e in fakes["log"].entries if e["action"] == LOG_ACTION_SESSION_END]
        assert len(end_entries) == 1
        entry = end_entries[0]
        assert entry["target_type"] == "PHIENCHOI"
        assert entry["target_id"] == result.maphien
        assert entry["details"]["reason"] == "out_of_balance"
        assert entry["details"]["thanhtien"] == "6000"
        assert entry["details"]["mamay"] == 3

    def test_cancels_billing_timer(self) -> None:
        factory, instances = _make_factory()
        sm, _fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
            timer_factory=factory,
        )

        result = _run(sm.start(7, 3))
        assert instances[0].cancelled is False
        _run(sm.end(result.maphien, reason="logout_request"))
        assert instances[0].cancelled is True

    def test_drops_active_session_after_end(self) -> None:
        sm, _fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )

        result = _run(sm.start(7, 3))
        assert sm.active_session_for_machine(3) is not None
        _run(sm.end(result.maphien, reason="logout_request"))
        assert sm.active_session_for_machine(3) is None
        assert sm.active_sessions() == []

    def test_raises_session_not_found_for_unknown_maphien(self) -> None:
        sm, _fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )

        with pytest.raises(SessionNotFoundError):
            _run(sm.end(999999, reason="logout_request"))


# ---------------------------------------------------------------------------
# force_end_for_machine
# ---------------------------------------------------------------------------
class TestForceEndForMachine:
    def test_ends_active_session_and_returns_final_cost(self) -> None:
        sm, _fakes = _build(
            customers={7: _make_customer(sodu=Decimal("100000"))},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(Decimal("6000")),
        )

        _run(sm.start(7, 3))
        cost = _run(sm.force_end_for_machine(3, reason="operator_force_logout"))

        assert cost == Decimal("6000")
        assert sm.active_session_for_machine(3) is None

    def test_cancels_timer(self) -> None:
        factory, instances = _make_factory()
        sm, _fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
            timer_factory=factory,
        )

        _run(sm.start(7, 3))
        assert instances[0].cancelled is False
        _run(sm.force_end_for_machine(3, reason="operator_force_logout"))
        assert instances[0].cancelled is True

    def test_returns_none_when_no_active_session(self) -> None:
        sm, fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )

        result = _run(sm.force_end_for_machine(3, reason="operator_force_logout"))
        assert result is None
        # No DB writes happened.
        assert fakes["phienchoi"].finalises == []
        assert fakes["hoadon"].inserts == []
        assert fakes["maytram"].update_status_calls == []


# ---------------------------------------------------------------------------
# active_session_for_machine
# ---------------------------------------------------------------------------
class TestActiveSessionForMachine:
    def test_returns_none_when_no_session(self) -> None:
        sm, _fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(),
        )
        assert sm.active_session_for_machine(3) is None
        assert sm.active_session_for_machine(999) is None
        assert sm.active_session_for_machine(None) is None  # type: ignore[arg-type]

    def test_returns_active_session_after_start(self) -> None:
        sm, _fakes = _build(
            customers={7: _make_customer()},
            machines={3: _make_machine()},
            banggia_result=_make_banggia(Decimal("9000")),
        )
        result = _run(sm.start(7, 3))

        active = sm.active_session_for_machine(3)
        assert active is not None
        assert active.maphien == result.maphien
        assert active.dongiagio == Decimal("9000")
