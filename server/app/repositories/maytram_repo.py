"""Repository for the ``MAYTRAM`` (machine) table.

Includes the ``IPMAY`` column added by migration ``003_maytram_ipmay.sql``.

Requirements: 13.2.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List, Mapping, Optional

from server.database.db import Database

from ._async_repo_base import execute, execute_returning_id, fetch_all, fetch_one


@dataclass(frozen=True)
class Maytram:
    mamay: int
    tenmay: str
    loaimay: str
    trangthai: str
    vitri: Optional[str]
    ghichu: Optional[str]
    ipmay: Optional[str]
    ngaytao: Optional[datetime]


def _map(row: Mapping[str, object]) -> Maytram:
    return Maytram(
        mamay=int(row["MAMAY"]),
        tenmay=str(row["TENMAY"]),
        loaimay=str(row["LOAIMAY"]),
        trangthai=str(row["TRANGTHAI"]),
        vitri=None if row["VITRI"] is None else str(row["VITRI"]),
        ghichu=None if row["GHICHU"] is None else str(row["GHICHU"]),
        ipmay=None if row.get("IPMAY") is None else str(row["IPMAY"]),
        ngaytao=row["NGAYTAO"] if isinstance(row["NGAYTAO"], datetime) else None,
    )


_SELECT = (
    "SELECT MAMAY, TENMAY, LOAIMAY, TRANGTHAI, VITRI, GHICHU, IPMAY, NGAYTAO "
    "FROM MAYTRAM"
)


class MaytramRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def get(self, mamay: int) -> Optional[Maytram]:
        return await fetch_one(
            self._db, f"{_SELECT} WHERE MAMAY = ?", (mamay,), _map
        )

    async def find_by_ip(self, ipmay: str) -> Optional[Maytram]:
        return await fetch_one(
            self._db, f"{_SELECT} WHERE IPMAY = ?", (ipmay,), _map
        )

    async def find_by_name(self, tenmay: str) -> Optional[Maytram]:
        return await fetch_one(
            self._db, f"{_SELECT} WHERE TENMAY = ?", (tenmay,), _map
        )

    async def list(self) -> List[Maytram]:
        return await fetch_all(self._db, f"{_SELECT} ORDER BY MAMAY", (), _map)

    async def insert(
        self,
        tenmay: str,
        loaimay: str,
        trangthai: str = "TRỐNG",
        ipmay: Optional[str] = None,
        vitri: Optional[str] = None,
        ghichu: Optional[str] = None,
    ) -> Optional[int]:
        return await execute_returning_id(
            self._db,
            "INSERT INTO MAYTRAM (TENMAY, LOAIMAY, TRANGTHAI, VITRI, GHICHU, IPMAY) "
            "OUTPUT INSERTED.MAMAY VALUES (?, ?, ?, ?, ?, ?)",
            (tenmay, loaimay, trangthai, vitri, ghichu, ipmay),
        )

    async def update_status(self, mamay: int, trangthai: str) -> int:
        return await execute(
            self._db,
            "UPDATE MAYTRAM SET TRANGTHAI = ? WHERE MAMAY = ?",
            (trangthai, mamay),
        )

    async def update_ip(self, mamay: int, ipmay: str) -> int:
        return await execute(
            self._db,
            "UPDATE MAYTRAM SET IPMAY = ? WHERE MAMAY = ?",
            (ipmay, mamay),
        )

    async def confirm_pending(
        self, mamay: int, tenmay: str, ipmay: str, trangthai: str = "TRỐNG"
    ) -> int:
        """Flip a pending MAYTRAM row to an active one in a single update.

        Used by ``MachineRegistry.confirm_pending`` to commit an operator's
        approval of a previously auto-created pending registration row.
        """
        return await execute(
            self._db,
            "UPDATE MAYTRAM SET TENMAY = ?, IPMAY = ?, TRANGTHAI = ? "
            "WHERE MAMAY = ?",
            (tenmay, ipmay, trangthai, mamay),
        )


__all__ = ["MaytramRepo", "Maytram"]
