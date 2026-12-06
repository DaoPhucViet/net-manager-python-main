"""Repository for the ``CHITIETDONDICHVU`` (service order line) table.

Requirements: 13.2.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import List, Mapping, Optional

from server.database.db import Database

from ._async_repo_base import execute_returning_id, fetch_all


@dataclass(frozen=True)
class Chitietdondichvu:
    machitietdondichvu: int
    madondichvu: int
    madichvu: int
    soluong: int
    dongia: Decimal
    thanhtien: Decimal


def _map(row: Mapping[str, object]) -> Chitietdondichvu:
    return Chitietdondichvu(
        machitietdondichvu=int(row["MACHITIETDONDICHVU"]),
        madondichvu=int(row["MADONDICHVU"]),
        madichvu=int(row["MADICHVU"]),
        soluong=int(row["SOLUONG"]),
        dongia=Decimal(row["DONGIA"]),
        thanhtien=Decimal(row["THANHTIEN"]),
    )


_SELECT = (
    "SELECT MACHITIETDONDICHVU, MADONDICHVU, MADICHVU, SOLUONG, DONGIA, THANHTIEN "
    "FROM CHITIETDONDICHVU"
)


class ChitietdondichvuRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def list_by_order(self, madondichvu: int) -> List[Chitietdondichvu]:
        return await fetch_all(
            self._db,
            f"{_SELECT} WHERE MADONDICHVU = ? ORDER BY MACHITIETDONDICHVU",
            (madondichvu,),
            _map,
        )

    async def insert(
        self,
        madondichvu: int,
        madichvu: int,
        soluong: int,
        dongia: Decimal,
        thanhtien: Decimal,
    ) -> Optional[int]:
        return await execute_returning_id(
            self._db,
            "INSERT INTO CHITIETDONDICHVU (MADONDICHVU, MADICHVU, SOLUONG, DONGIA, THANHTIEN) "
            "OUTPUT INSERTED.MACHITIETDONDICHVU VALUES (?, ?, ?, ?, ?)",
            (madondichvu, madichvu, soluong, dongia, thanhtien),
        )


__all__ = ["ChitietdondichvuRepo", "Chitietdondichvu"]
