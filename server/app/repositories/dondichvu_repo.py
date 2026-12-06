"""Repository for the ``DONDICHVU`` (service order header) table.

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
class Dondichvu:
    madondichvu: int
    makhachhang: Optional[int]
    maphien: Optional[int]
    mamay: Optional[int]
    thoigiangoi: datetime
    tongtien: Decimal
    trangthai: str


def _map(row: Mapping[str, object]) -> Dondichvu:
    return Dondichvu(
        madondichvu=int(row["MADONDICHVU"]),
        makhachhang=None if row["MAKHACHHANG"] is None else int(row["MAKHACHHANG"]),
        maphien=None if row["MAPHIEN"] is None else int(row["MAPHIEN"]),
        mamay=None if row["MAMAY"] is None else int(row["MAMAY"]),
        thoigiangoi=row["THOIGIANGOI"],  # type: ignore[arg-type]
        tongtien=Decimal(row["TONGTIEN"]),
        trangthai=str(row["TRANGTHAI"]),
    )


_SELECT = (
    "SELECT MADONDICHVU, MAKHACHHANG, MAPHIEN, MAMAY, THOIGIANGOI, TONGTIEN, TRANGTHAI "
    "FROM DONDICHVU"
)


class DondichvuRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def get(self, madondichvu: int) -> Optional[Dondichvu]:
        return await fetch_one(
            self._db, f"{_SELECT} WHERE MADONDICHVU = ?", (madondichvu,), _map
        )

    async def list_pending(self) -> List[Dondichvu]:
        return await fetch_all(
            self._db,
            f"{_SELECT} WHERE TRANGTHAI = ? ORDER BY MADONDICHVU",
            ("ĐÃ GỌI",),
            _map,
        )

    async def list_by_machine(self, mamay: int) -> List[Dondichvu]:
        return await fetch_all(
            self._db,
            f"{_SELECT} WHERE MAMAY = ? ORDER BY MADONDICHVU",
            (mamay,),
            _map,
        )

    async def insert(
        self,
        makhachhang: Optional[int],
        maphien: Optional[int],
        mamay: Optional[int],
        thoigiangoi: datetime,
        tongtien: Decimal,
        trangthai: str = "ĐÃ GỌI",
    ) -> Optional[int]:
        return await execute_returning_id(
            self._db,
            "INSERT INTO DONDICHVU (MAKHACHHANG, MAPHIEN, MAMAY, THOIGIANGOI, TONGTIEN, TRANGTHAI) "
            "OUTPUT INSERTED.MADONDICHVU VALUES (?, ?, ?, ?, ?, ?)",
            (makhachhang, maphien, mamay, thoigiangoi, tongtien, trangthai),
        )

    async def update_status(self, madondichvu: int, trangthai: str) -> int:
        return await execute(
            self._db,
            "UPDATE DONDICHVU SET TRANGTHAI = ? WHERE MADONDICHVU = ?",
            (trangthai, madondichvu),
        )


__all__ = ["DondichvuRepo", "Dondichvu"]
