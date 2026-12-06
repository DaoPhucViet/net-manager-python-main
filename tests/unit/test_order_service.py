"""Unit tests for :class:`server.app.services.order_service.OrderService`.

Validates:

* Empty input is rejected.
* One ``DONDICHVU`` and one ``CHITIETDONDICHVU`` per ``(MADICHVU, SOLUONG)``
  tuple are persisted (Property 14 / Req 7.6).
* ``THANHTIEN`` per line is ``DONGIA * SOLUONG`` and the header total is
  the sum of the lines.
* The header ``MAMAY`` is resolved from the active session when one
  exists.
* ``update_status`` enforces the documented status set.

Requirements: 7.6, 7.7.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

import pytest

from server.app.repositories.chitietdondichvu_repo import Chitietdondichvu
from server.app.repositories.dichvu_repo import Dichvu
from server.app.repositories.dondichvu_repo import Dondichvu
from server.app.repositories.phienchoi_repo import Phienchoi
from server.app.services.order_service import (
    OrderCreateResult,
    OrderItem,
    OrderService,
)


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class FakeDondichvuRepo:
    def __init__(self) -> None:
        self.rows: List[Dondichvu] = []
        self.insert_calls: List[Dict[str, Any]] = []
        self.update_status_calls: List[Dict[str, Any]] = []
        self._next_id = 1
        self.fail_insert: bool = False
        self.return_none_id: bool = False

    async def insert(
        self,
        makhachhang: Optional[int],
        maphien: Optional[int],
        mamay: Optional[int],
        thoigiangoi: datetime,
        tongtien: Decimal,
        trangthai: str = "ĐÃ GỌI",
    ) -> Optional[int]:
        if self.fail_insert:
            raise RuntimeError("boom")
        if self.return_none_id:
            return None
        new_id = self._next_id
        self._next_id += 1
        self.insert_calls.append(
            {
                "madondichvu": new_id,
                "makhachhang": makhachhang,
                "maphien": maphien,
                "mamay": mamay,
                "thoigiangoi": thoigiangoi,
                "tongtien": tongtien,
                "trangthai": trangthai,
            }
        )
        self.rows.append(
            Dondichvu(
                madondichvu=new_id,
                makhachhang=makhachhang,
                maphien=maphien,
                mamay=mamay,
                thoigiangoi=thoigiangoi,
                tongtien=tongtien,
                trangthai=trangthai,
            )
        )
        return new_id

    async def update_status(self, madondichvu: int, trangthai: str) -> int:
        self.update_status_calls.append(
            {"madondichvu": madondichvu, "trangthai": trangthai}
        )
        return 1


class FakeChitietdondichvuRepo:
    def __init__(self) -> None:
        self.rows: List[Chitietdondichvu] = []
        self.insert_calls: List[Dict[str, Any]] = []
        self._next_id = 1

    async def insert(
        self,
        madondichvu: int,
        madichvu: int,
        soluong: int,
        dongia: Decimal,
        thanhtien: Decimal,
    ) -> Optional[int]:
        new_id = self._next_id
        self._next_id += 1
        self.insert_calls.append(
            {
                "machitietdondichvu": new_id,
                "madondichvu": madondichvu,
                "madichvu": madichvu,
                "soluong": soluong,
                "dongia": dongia,
                "thanhtien": thanhtien,
            }
        )
        self.rows.append(
            Chitietdondichvu(
                machitietdondichvu=new_id,
                madondichvu=madondichvu,
                madichvu=madichvu,
                soluong=soluong,
                dongia=dongia,
                thanhtien=thanhtien,
            )
        )
        return new_id


class FakeDichvuRepo:
    def __init__(self, rows: Optional[List[Dichvu]] = None) -> None:
        self._rows = {row.madichvu: row for row in (rows or [])}
        self.get_calls: List[int] = []

    async def get(self, madichvu: int) -> Optional[Dichvu]:
        self.get_calls.append(madichvu)
        return self._rows.get(int(madichvu))


class FakePhienchoiRepo:
    def __init__(self, rows: Optional[List[Phienchoi]] = None) -> None:
        self._rows = {row.maphien: row for row in (rows or [])}

    async def get(self, maphien: int) -> Optional[Phienchoi]:
        return self._rows.get(int(maphien))


class FakeLogService:
    """Records every ``append`` call without enforcing the actor schema."""

    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []
        self._next_id = 100
        self.return_id: Optional[int] = None

    async def append(
        self,
        action: str,
        target_type: Optional[str],
        target_id: Optional[int],
        actor: Dict[str, Any],
        details: Optional[Dict[str, Any]] = None,
    ) -> Optional[int]:
        self.calls.append(
            {
                "action": action,
                "target_type": target_type,
                "target_id": target_id,
                "actor": dict(actor),
                "details": dict(details) if details is not None else None,
            }
        )
        if self.return_id is not None:
            return self.return_id
        new_id = self._next_id
        self._next_id += 1
        return new_id


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _run(coro):
    return asyncio.run(coro)


def _dichvu(
    madichvu: int,
    dongia: Decimal,
    tendichvu: str = "Item",
    loaidichvu: str = "ĐỒ ĂN",
    soluongton: int = 100,
    trangthai: str = "ĐANG BÁN",
) -> Dichvu:
    return Dichvu(
        madichvu=madichvu,
        tendichvu=tendichvu,
        loaidichvu=loaidichvu,
        dongia=dongia,
        soluongton=soluongton,
        trangthai=trangthai,
    )


def _phienchoi(maphien: int, mamay: int, makhachhang: int = 1) -> Phienchoi:
    return Phienchoi(
        maphien=maphien,
        makhachhang=makhachhang,
        mamay=mamay,
        thoigianbatdau=datetime.now(timezone.utc),
        thoigianketthuc=None,
        tongthoigianphut=0,
        dongiagio=Decimal("10000"),
        thanhtien=Decimal("0"),
        trangthai="ĐANG CHƠI",
    )


def _make_service(
    *,
    dichvu_rows: Optional[List[Dichvu]] = None,
    phienchoi_rows: Optional[List[Phienchoi]] = None,
):
    dond = FakeDondichvuRepo()
    ctd = FakeChitietdondichvuRepo()
    dichvu = FakeDichvuRepo(dichvu_rows or [])
    phienchoi = FakePhienchoiRepo(phienchoi_rows or [])
    logsvc = FakeLogService()
    service = OrderService(
        dondichvu_repo=dond,
        chitietdondichvu_repo=ctd,
        dichvu_repo=dichvu,
        phienchoi_repo=phienchoi,
        log_service=logsvc,
    )
    return service, dond, ctd, dichvu, phienchoi, logsvc


# ---------------------------------------------------------------------------
# create() - happy path
# ---------------------------------------------------------------------------
class TestCreateHappyPath:
    def test_persists_one_header_and_one_line_per_item(self) -> None:
        service, dond, ctd, _dvr, _phr, logsvc = _make_service(
            dichvu_rows=[
                _dichvu(1, Decimal("15000")),
                _dichvu(2, Decimal("8000")),
            ],
            phienchoi_rows=[_phienchoi(maphien=10, mamay=5)],
        )

        result = _run(
            service.create(
                makhachhang=42,
                maphien=10,
                items=[
                    OrderItem(madichvu=1, soluong=2),
                    OrderItem(madichvu=2, soluong=3),
                ],
            )
        )

        assert isinstance(result, OrderCreateResult)
        assert result.madondichvu == 1
        assert result.status == "ĐÃ GỌI"
        assert len(dond.insert_calls) == 1
        header = dond.insert_calls[0]
        assert header["makhachhang"] == 42
        assert header["maphien"] == 10
        assert header["mamay"] == 5
        assert header["trangthai"] == "ĐÃ GỌI"
        assert header["tongtien"] == Decimal("54000.00")

        assert len(ctd.insert_calls) == 2
        line1, line2 = ctd.insert_calls
        assert (line1["madichvu"], line1["soluong"]) == (1, 2)
        assert line1["dongia"] == Decimal("15000")
        assert line1["thanhtien"] == Decimal("30000.00")
        assert (line2["madichvu"], line2["soluong"]) == (2, 3)
        assert line2["thanhtien"] == Decimal("24000.00")

        # Audit log row is written for the order create event.
        assert any(call["action"] == "ORDER_CREATE" for call in logsvc.calls)
        log_call = next(c for c in logsvc.calls if c["action"] == "ORDER_CREATE")
        assert log_call["target_type"] == "DONDICHVU"
        assert log_call["target_id"] == 1
        assert log_call["actor"]["type"] == "CUSTOMER"

    def test_accepts_dict_shaped_items(self) -> None:
        service, dond, ctd, *_ = _make_service(
            dichvu_rows=[_dichvu(7, Decimal("5000"))],
        )
        result = _run(
            service.create(
                makhachhang=3,
                maphien=None,
                items=[{"madichvu": 7, "soluong": 4}],
            )
        )
        assert result.total == Decimal("20000.00")
        assert ctd.insert_calls[0]["soluong"] == 4
        # No active session means MAMAY stays NULL on the header.
        assert dond.insert_calls[0]["mamay"] is None
        assert dond.insert_calls[0]["maphien"] is None

    def test_repeated_madichvu_creates_one_line_per_input_tuple(self) -> None:
        # The contract is "one CHITIETDONDICHVU per (MADICHVU, SOLUONG)
        # tuple", not "one per distinct MADICHVU". Repeats must persist.
        service, _dond, ctd, *_ = _make_service(
            dichvu_rows=[_dichvu(1, Decimal("1000"))],
        )
        _run(
            service.create(
                makhachhang=1,
                maphien=None,
                items=[
                    OrderItem(madichvu=1, soluong=2),
                    OrderItem(madichvu=1, soluong=5),
                    OrderItem(madichvu=1, soluong=1),
                ],
            )
        )
        assert len(ctd.insert_calls) == 3
        soluongs = [call["soluong"] for call in ctd.insert_calls]
        assert soluongs == [2, 5, 1]

    def test_inactive_session_leaves_mamay_null(self) -> None:
        service, dond, *_ = _make_service(
            dichvu_rows=[_dichvu(1, Decimal("1000"))],
            phienchoi_rows=[],  # session lookup misses
        )
        _run(
            service.create(
                makhachhang=1,
                maphien=999,
                items=[OrderItem(madichvu=1, soluong=1)],
            )
        )
        assert dond.insert_calls[0]["mamay"] is None
        assert dond.insert_calls[0]["maphien"] == 999


# ---------------------------------------------------------------------------
# create() - validation
# ---------------------------------------------------------------------------
class TestCreateValidation:
    def test_empty_items_rejected(self) -> None:
        service, *_ = _make_service()
        with pytest.raises(ValueError, match="non-empty"):
            _run(service.create(makhachhang=1, maphien=None, items=[]))

    def test_none_items_rejected(self) -> None:
        service, *_ = _make_service()
        with pytest.raises(ValueError, match="non-empty"):
            _run(service.create(makhachhang=1, maphien=None, items=None))  # type: ignore[arg-type]

    def test_string_items_rejected(self) -> None:
        service, *_ = _make_service()
        with pytest.raises(ValueError, match="non-empty"):
            _run(service.create(makhachhang=1, maphien=None, items="abc"))  # type: ignore[arg-type]

    @pytest.mark.parametrize("makhachhang", [0, -1, None])
    def test_invalid_makhachhang_rejected(self, makhachhang) -> None:
        service, *_ = _make_service(dichvu_rows=[_dichvu(1, Decimal("1000"))])
        with pytest.raises(ValueError, match="makhachhang"):
            _run(
                service.create(
                    makhachhang=makhachhang,  # type: ignore[arg-type]
                    maphien=None,
                    items=[OrderItem(madichvu=1, soluong=1)],
                )
            )

    def test_missing_dict_keys_rejected(self) -> None:
        service, *_ = _make_service()
        with pytest.raises(ValueError, match="madichvu"):
            _run(
                service.create(
                    makhachhang=1,
                    maphien=None,
                    items=[{"soluong": 1}],
                )
            )

    def test_non_positive_soluong_rejected(self) -> None:
        service, *_ = _make_service(dichvu_rows=[_dichvu(1, Decimal("1000"))])
        with pytest.raises(ValueError, match="soluong"):
            _run(
                service.create(
                    makhachhang=1,
                    maphien=None,
                    items=[OrderItem(madichvu=1, soluong=0)],
                )
            )

    def test_unknown_madichvu_rejected_before_header_insert(self) -> None:
        service, dond, ctd, *_ = _make_service(dichvu_rows=[])
        with pytest.raises(ValueError, match="does not exist"):
            _run(
                service.create(
                    makhachhang=1,
                    maphien=None,
                    items=[OrderItem(madichvu=99, soluong=1)],
                )
            )
        assert dond.insert_calls == []
        assert ctd.insert_calls == []


# ---------------------------------------------------------------------------
# update_status
# ---------------------------------------------------------------------------
class TestUpdateStatus:
    def test_persists_status_change_and_writes_log(self) -> None:
        service, dond, _ctd, _dvr, _phr, logsvc = _make_service()
        rowcount = _run(service.update_status(7, "ĐÃ GIAO"))
        assert rowcount == 1
        assert dond.update_status_calls == [
            {"madondichvu": 7, "trangthai": "ĐÃ GIAO"}
        ]
        assert any(
            call["action"] == "ORDER_STATUS_CHANGE" and call["target_id"] == 7
            for call in logsvc.calls
        )

    @pytest.mark.parametrize("bad_status", ["", "DONE", "ĐANG GỌI"])
    def test_invalid_status_rejected(self, bad_status: str) -> None:
        service, *_ = _make_service()
        with pytest.raises(ValueError, match="status"):
            _run(service.update_status(1, bad_status))

    def test_invalid_madondichvu_rejected(self) -> None:
        service, *_ = _make_service()
        with pytest.raises(ValueError, match="madondichvu"):
            _run(service.update_status(0, "ĐÃ GIAO"))

    def test_actor_payload_passed_through(self) -> None:
        service, _dond, _ctd, _dvr, _phr, logsvc = _make_service()
        _run(
            service.update_status(
                3,
                "ĐÃ THANH TOÁN",
                actor={"type": "OPERATOR", "id": 5, "name": "Admin"},
            )
        )
        log_call = next(
            c for c in logsvc.calls if c["action"] == "ORDER_STATUS_CHANGE"
        )
        assert log_call["actor"] == {
            "type": "OPERATOR",
            "id": 5,
            "name": "Admin",
        }
