"""Repository for the ``MACHINE_TOKEN`` table.

Defined by ``migrations/001_machine_token.sql``. Stores SHA-256 hashes of the
plaintext machine token issued to each Client_App.

Requirements: 13.1, 4.7, 13.2.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List, Mapping, Optional

from server.database.db import Database

from ._async_repo_base import execute, execute_returning_id, fetch_all, fetch_one


@dataclass(frozen=True)
class MachineToken:
    matoken: int
    mamay: int
    token_hash: str
    trangthai: str
    ngaytao: datetime
    ngaythuhoi: Optional[datetime]


def _map(row: Mapping[str, object]) -> MachineToken:
    return MachineToken(
        matoken=int(row["MATOKEN"]),
        mamay=int(row["MAMAY"]),
        token_hash=str(row["TOKEN_HASH"]),
        trangthai=str(row["TRANGTHAI"]),
        ngaytao=row["NGAYTAO"],  # type: ignore[arg-type]
        ngaythuhoi=row["NGAYTHUHOI"] if row["NGAYTHUHOI"] is not None else None,  # type: ignore[arg-type]
    )


_SELECT = (
    "SELECT MATOKEN, MAMAY, TOKEN_HASH, TRANGTHAI, NGAYTAO, NGAYTHUHOI FROM MACHINE_TOKEN"
)


class MachineTokenRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def get(self, matoken: int) -> Optional[MachineToken]:
        return await fetch_one(
            self._db, f"{_SELECT} WHERE MATOKEN = ?", (matoken,), _map
        )

    async def find_by_hash(self, token_hash: str) -> Optional[MachineToken]:
        return await fetch_one(
            self._db, f"{_SELECT} WHERE TOKEN_HASH = ?", (token_hash,), _map
        )

    async def find_active_by_machine(self, mamay: int) -> Optional[MachineToken]:
        return await fetch_one(
            self._db,
            f"{_SELECT} WHERE MAMAY = ? AND TRANGTHAI = ?",
            (mamay, "ÁP DỤNG"),
            _map,
        )

    async def list_active(self) -> List[MachineToken]:
        return await fetch_all(
            self._db,
            f"{_SELECT} WHERE TRANGTHAI = ? ORDER BY MATOKEN",
            ("ÁP DỤNG",),
            _map,
        )

    async def insert(
        self,
        mamay: int,
        token_hash: str,
        ngaytao: datetime,
        trangthai: str = "ÁP DỤNG",
    ) -> Optional[int]:
        return await execute_returning_id(
            self._db,
            "INSERT INTO MACHINE_TOKEN (MAMAY, TOKEN_HASH, TRANGTHAI, NGAYTAO) "
            "OUTPUT INSERTED.MATOKEN VALUES (?, ?, ?, ?)",
            (mamay, token_hash, trangthai, ngaytao),
        )

    async def revoke(self, mamay: int, ngaythuhoi: datetime) -> int:
        """Mark every active token for ``mamay`` as ``THU HỒI``."""
        return await execute(
            self._db,
            "UPDATE MACHINE_TOKEN SET TRANGTHAI = ?, NGAYTHUHOI = ? "
            "WHERE MAMAY = ? AND TRANGTHAI = ?",
            ("THU HỒI", ngaythuhoi, mamay, "ÁP DỤNG"),
        )


__all__ = ["MachineTokenRepo", "MachineToken"]
