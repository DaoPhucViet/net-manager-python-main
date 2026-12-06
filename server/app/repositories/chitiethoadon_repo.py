"""Repository for the ``CHITIETHOADON`` (invoice line item) table.

Requirements: 13.2.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import List, Mapping, Optional

from server.database.db import Database

from ._async_repo_base import execute_returning_id, fetch_all


@dataclass(frozen=True)
class Chitiethoadon:
    machitiethoadon: int
    mahoadon: int
    loaimuc: str
    mota: Optional[str]
    soluong: int
    dongia: Decimal
    thanhtien: Decimal


def _map(row: Mapping[str, object]) -> Chitiethoadon:
    return Chitiethoadon(
        machitiethoadon=int(row["MACHITIETHOADON"]),
        mahoadon=int(row["MAHOADON"]),
        loaimuc=str(row["LOAIMUC"]),
        mota=None if row["MOTA"] is None else str(row["MOTA"]),
        soluong=int(row["SOLUONG"]),
        dongia=Decimal(row["DONGIA"]),
        thanhtien=Decimal(row["THANHTIEN"]),
    )


_SELECT = (
    "SELECT MACHITIETHOADON, MAHOADON, LOAIMUC, MOTA, SOLUONG, DONGIA, THANHTIEN "
    "FROM CHITIETHOADON"
)


class ChitiethoadonRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def list_by_invoice(self, mahoadon: int) -> List[Chitiethoadon]:
        return await fetch_all(
            self._db,
            f"{_SELECT} WHERE MAHOADON = ? ORDER BY MACHITIETHOADON",
            (mahoadon,),
            _map,
        )

    async def insert(
        self,
        mahoadon: int,
        loaimuc: str,
        soluong: int,
        dongia: Decimal,
        thanhtien: Decimal,
        mota: Optional[str] = None,
    ) -> Optional[int]:
        return await execute_returning_id(
            self._db,
            "INSERT INTO CHITIETHOADON (MAHOADON, LOAIMUC, MOTA, SOLUONG, DONGIA, THANHTIEN) "
            "OUTPUT INSERTED.MACHITIETHOADON VALUES (?, ?, ?, ?, ?, ?)",
            (mahoadon, loaimuc, mota, soluong, dongia, thanhtien),
        )


__all__ = ["ChitiethoadonRepo", "Chitiethoadon"]
