"""Repository for the ``PHIENCHOI`` (play session) table.

Requirements: 13.2.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import List, Mapping, Optional

from server.database.db import Database

from ._async_repo_base import execute, execute_returning_id, fetch_all, fetch_one


@dataclass(frozen=True)
class Phienchoi:
    maphien: int
    makhachhang: Optional[int]
    mamay: int
    thoigianbatdau: datetime
    thoigianketthuc: Optional[datetime]
    tongthoigianphut: int
    dongiagio: Decimal
    thanhtien: Decimal
    trangthai: str


def _map(row: Mapping[str, object]) -> Phienchoi:
    return Phienchoi(
        maphien=int(row["MAPHIEN"]),
        makhachhang=None if row["MAKHACHHANG"] is None else int(row["MAKHACHHANG"]),
        mamay=int(row["MAMAY"]),
        thoigianbatdau=row["THOIGIANBATDAU"],  # type: ignore[arg-type]
        thoigianketthuc=row["THOIGIANKETTHUC"] if row["THOIGIANKETTHUC"] is not None else None,  # type: ignore[arg-type]
        tongthoigianphut=int(row["TONGTHOIGIANPHUT"]),
        dongiagio=Decimal(row["DONGIAGIO"]),
        thanhtien=Decimal(row["THANHTIEN"]),
        trangthai=str(row["TRANGTHAI"]),
    )


_SELECT = (
    "SELECT MAPHIEN, MAKHACHHANG, MAMAY, THOIGIANBATDAU, THOIGIANKETTHUC, "
    "TONGTHOIGIANPHUT, DONGIAGIO, THANHTIEN, TRANGTHAI FROM PHIENCHOI"
)


class PhienchoiRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def get(self, maphien: int) -> Optional[Phienchoi]:
        return await fetch_one(
            self._db, f"{_SELECT} WHERE MAPHIEN = ?", (maphien,), _map
        )

    async def find_active_by_machine(self, mamay: int) -> Optional[Phienchoi]:
        return await fetch_one(
            self._db,
            f"{_SELECT} WHERE MAMAY = ? AND TRANGTHAI = ?",
            (mamay, "ĐANG CHƠI"),
            _map,
        )

    async def list_active(self) -> List[Phienchoi]:
        return await fetch_all(
            self._db,
            f"{_SELECT} WHERE TRANGTHAI = ? ORDER BY MAPHIEN",
            ("ĐANG CHƠI",),
            _map,
        )

    async def list_in_range(self, frm: datetime, to: datetime) -> List[Phienchoi]:
        return await fetch_all(
            self._db,
            f"{_SELECT} WHERE THOIGIANBATDAU >= ? AND THOIGIANBATDAU < ? "
            "ORDER BY THOIGIANBATDAU",
            (frm, to),
            _map,
        )

    async def insert(
        self,
        makhachhang: Optional[int],
        mamay: int,
        thoigianbatdau: datetime,
        dongiagio: Decimal,
        trangthai: str = "ĐANG CHƠI",
    ) -> Optional[int]:
        return await execute_returning_id(
            self._db,
            "INSERT INTO PHIENCHOI (MAKHACHHANG, MAMAY, THOIGIANBATDAU, "
            "TONGTHOIGIANPHUT, DONGIAGIO, THANHTIEN, TRANGTHAI) "
            "OUTPUT INSERTED.MAPHIEN VALUES (?, ?, ?, 0, ?, 0, ?)",
            (makhachhang, mamay, thoigianbatdau, dongiagio, trangthai),
        )

    async def finalize(
        self,
        maphien: int,
        thoigianketthuc: datetime,
        tongthoigianphut: int,
        thanhtien: Decimal,
        trangthai: str = "ĐÃ KẾT THÚC",
    ) -> int:
        return await execute(
            self._db,
            "UPDATE PHIENCHOI SET THOIGIANKETTHUC = ?, TONGTHOIGIANPHUT = ?, "
            "THANHTIEN = ?, TRANGTHAI = ? WHERE MAPHIEN = ?",
            (thoigianketthuc, tongthoigianphut, thanhtien, trangthai, maphien),
        )


__all__ = ["PhienchoiRepo", "Phienchoi"]
