"""Repository for the ``DICHVU`` (service catalogue) table.

Requirements: 13.2.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import List, Mapping, Optional

from server.database.db import Database

from ._async_repo_base import fetch_all, fetch_one


@dataclass(frozen=True)
class Dichvu:
    madichvu: int
    tendichvu: str
    loaidichvu: str
    dongia: Decimal
    soluongton: int
    trangthai: str


def _map(row: Mapping[str, object]) -> Dichvu:
    return Dichvu(
        madichvu=int(row["MADICHVU"]),
        tendichvu=str(row["TENDICHVU"]),
        loaidichvu=str(row["LOAIDICHVU"]),
        dongia=Decimal(row["DONGIA"]),
        soluongton=int(row["SOLUONGTON"]),
        trangthai=str(row["TRANGTHAI"]),
    )


_SELECT = (
    "SELECT MADICHVU, TENDICHVU, LOAIDICHVU, DONGIA, SOLUONGTON, TRANGTHAI FROM DICHVU"
)


class DichvuRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def get(self, madichvu: int) -> Optional[Dichvu]:
        return await fetch_one(
            self._db, f"{_SELECT} WHERE MADICHVU = ?", (madichvu,), _map
        )

    async def list_active(self) -> List[Dichvu]:
        return await fetch_all(
            self._db,
            f"{_SELECT} WHERE TRANGTHAI = ? ORDER BY MADICHVU",
            ("ĐANG BÁN",),
            _map,
        )

    async def list(self) -> List[Dichvu]:
        return await fetch_all(self._db, f"{_SELECT} ORDER BY MADICHVU", (), _map)


__all__ = ["DichvuRepo", "Dichvu"]
