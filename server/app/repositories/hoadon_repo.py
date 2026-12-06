"""Repository for the ``HOADON`` (invoice) table.

Requirements: 13.2.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import List, Mapping, Optional

from server.database.db import Database

from ._async_repo_base import execute_returning_id, fetch_all, fetch_one


@dataclass(frozen=True)
class Hoadon:
    mahoadon: int
    makhachhang: Optional[int]
    maphien: Optional[int]
    ngaylap: datetime
    tongtiengio: Decimal
    tongtiendichvu: Decimal
    giamgia: Decimal
    tongthanhtoan: Decimal
    phuongthucthanhtoan: str
    loaihoadon: str
    trangthai: str


def _map(row: Mapping[str, object]) -> Hoadon:
    return Hoadon(
        mahoadon=int(row["MAHOADON"]),
        makhachhang=None if row["MAKHACHHANG"] is None else int(row["MAKHACHHANG"]),
        maphien=None if row["MAPHIEN"] is None else int(row["MAPHIEN"]),
        ngaylap=row["NGAYLAP"],  # type: ignore[arg-type]
        tongtiengio=Decimal(row["TONGTIENGIO"]),
        tongtiendichvu=Decimal(row["TONGTIENDICHVU"]),
        giamgia=Decimal(row["GIAMGIA"]),
        tongthanhtoan=Decimal(row["TONGTHANHTOAN"]),
        phuongthucthanhtoan=str(row["PHUONGTHUCTHANHTOAN"]),
        loaihoadon=str(row["LOAIHOADON"]),
        trangthai=str(row["TRANGTHAI"]),
    )


_SELECT = (
    "SELECT MAHOADON, MAKHACHHANG, MAPHIEN, NGAYLAP, TONGTIENGIO, TONGTIENDICHVU, "
    "GIAMGIA, TONGTHANHTOAN, PHUONGTHUCTHANHTOAN, LOAIHOADON, TRANGTHAI FROM HOADON"
)


class HoadonRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def get(self, mahoadon: int) -> Optional[Hoadon]:
        return await fetch_one(
            self._db, f"{_SELECT} WHERE MAHOADON = ?", (mahoadon,), _map
        )

    async def find_by_session(self, maphien: int) -> Optional[Hoadon]:
        return await fetch_one(
            self._db, f"{_SELECT} WHERE MAPHIEN = ?", (maphien,), _map
        )

    async def list_in_range(self, frm: date, to: date) -> List[Hoadon]:
        return await fetch_all(
            self._db,
            f"{_SELECT} WHERE NGAYLAP >= ? AND NGAYLAP < ? ORDER BY NGAYLAP",
            (frm, to),
            _map,
        )

    async def insert(
        self,
        makhachhang: Optional[int],
        maphien: Optional[int],
        ngaylap: datetime,
        tongtiengio: Decimal,
        tongtiendichvu: Decimal,
        giamgia: Decimal,
        tongthanhtoan: Decimal,
        phuongthucthanhtoan: str,
        loaihoadon: str,
        trangthai: str = "ĐÃ THANH TOÁN",
    ) -> Optional[int]:
        return await execute_returning_id(
            self._db,
            "INSERT INTO HOADON (MAKHACHHANG, MAPHIEN, NGAYLAP, TONGTIENGIO, "
            "TONGTIENDICHVU, GIAMGIA, TONGTHANHTOAN, PHUONGTHUCTHANHTOAN, "
            "LOAIHOADON, TRANGTHAI) "
            "OUTPUT INSERTED.MAHOADON VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                makhachhang,
                maphien,
                ngaylap,
                tongtiengio,
                tongtiendichvu,
                giamgia,
                tongthanhtoan,
                phuongthucthanhtoan,
                loaihoadon,
                trangthai,
            ),
        )


__all__ = ["HoadonRepo", "Hoadon"]
