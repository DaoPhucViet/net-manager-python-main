"""Repository for the ``NHATKYHETHONG`` (system activity log) table.

Requirements: 13.2.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List, Mapping, Optional

from server.database.db import Database

from ._async_repo_base import execute_returning_id, fetch_all


@dataclass(frozen=True)
class Nhatky:
    manhatky: int
    hanhdong: str
    doituong: Optional[str]
    madoituong: Optional[int]
    thoigian: datetime
    noidung: Optional[str]


def _map(row: Mapping[str, object]) -> Nhatky:
    return Nhatky(
        manhatky=int(row["MANHATKY"]),
        hanhdong=str(row["HANHDONG"]),
        doituong=None if row["DOITUONG"] is None else str(row["DOITUONG"]),
        madoituong=None if row["MADOITUONG"] is None else int(row["MADOITUONG"]),
        thoigian=row["THOIGIAN"],  # type: ignore[arg-type]
        noidung=None if row["NOIDUNG"] is None else str(row["NOIDUNG"]),
    )


_SELECT = (
    "SELECT MANHATKY, HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG FROM NHATKYHETHONG"
)


class NhatkyHethongRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def list_recent(self, limit: int = 100) -> List[Nhatky]:
        return await fetch_all(
            self._db,
            f"{_SELECT} ORDER BY THOIGIAN DESC OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY",
            (int(limit),),
            _map,
        )

    async def list_filtered(
        self,
        hanhdong: Optional[str],
        doituong: Optional[str],
        frm: Optional[datetime],
        to: Optional[datetime],
        limit: int = 500,
    ) -> List[Nhatky]:
        clauses: list[str] = []
        params: list[object] = []
        if hanhdong is not None:
            clauses.append("HANHDONG = ?")
            params.append(hanhdong)
        if doituong is not None:
            clauses.append("DOITUONG = ?")
            params.append(doituong)
        if frm is not None:
            clauses.append("THOIGIAN >= ?")
            params.append(frm)
        if to is not None:
            clauses.append("THOIGIAN < ?")
            params.append(to)

        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = (
            f"{_SELECT}{where} ORDER BY THOIGIAN DESC "
            "OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY"
        )
        params.append(int(limit))
        return await fetch_all(self._db, sql, tuple(params), _map)

    async def insert(
        self,
        hanhdong: str,
        doituong: Optional[str],
        madoituong: Optional[int],
        thoigian: datetime,
        noidung: Optional[str],
    ) -> Optional[int]:
        return await execute_returning_id(
            self._db,
            "INSERT INTO NHATKYHETHONG (HANHDONG, DOITUONG, MADOITUONG, THOIGIAN, NOIDUNG) "
            "OUTPUT INSERTED.MANHATKY VALUES (?, ?, ?, ?, ?)",
            (hanhdong, doituong, madoituong, thoigian, noidung),
        )


__all__ = ["NhatkyHethongRepo", "Nhatky"]
