"""Repository for the ``BANGGIA`` (price book) table.

Requirements: 13.2.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import time
from decimal import Decimal
from typing import List, Mapping, Optional

from server.database.db import Database

from ._async_repo_base import fetch_all, fetch_one


@dataclass(frozen=True)
class Banggia:
    mabanggia: int
    loaimay: str
    loaingay: str
    giobatdau: time
    gioketthuc: time
    dongiagio: Decimal
    trangthai: str


def _map(row: Mapping[str, object]) -> Banggia:
    return Banggia(
        mabanggia=int(row["MABANGGIA"]),
        loaimay=str(row["LOAIMAY"]),
        loaingay=str(row["LOAINGAY"]),
        giobatdau=row["GIOBATDAU"],  # type: ignore[arg-type]
        gioketthuc=row["GIOKETTHUC"],  # type: ignore[arg-type]
        dongiagio=Decimal(row["DONGIAGIO"]),
        trangthai=str(row["TRANGTHAI"]),
    )


_SELECT = (
    "SELECT MABANGGIA, LOAIMAY, LOAINGAY, GIOBATDAU, GIOKETTHUC, DONGIAGIO, TRANGTHAI "
    "FROM BANGGIA"
)


class BanggiaRepo:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def get(self, mabanggia: int) -> Optional[Banggia]:
        return await fetch_one(
            self._db, f"{_SELECT} WHERE MABANGGIA = ?", (mabanggia,), _map
        )

    async def list_active(self) -> List[Banggia]:
        return await fetch_all(
            self._db,
            f"{_SELECT} WHERE TRANGTHAI = ? ORDER BY MABANGGIA",
            ("ÁP DỤNG",),
            _map,
        )

    async def find_applicable(
        self,
        loaimay: str,
        loaingay: str,
        at: time,
    ) -> Optional[Banggia]:
        """Return the active rate row matching machine type, day type and time-of-day."""
        # Convert time to string for compatibility with legacy ODBC drivers
        # that do not support binding Python time objects directly.
        at_str = at.strftime("%H:%M:%S") if isinstance(at, time) else str(at)
        return await fetch_one(
            self._db,
            f"{_SELECT} WHERE TRANGTHAI = ? AND LOAIMAY = ? "
            "AND (LOAINGAY = ? OR LOAINGAY = ?) "
            "AND GIOBATDAU <= ? AND GIOKETTHUC > ? "
            "ORDER BY CASE WHEN LOAINGAY = ? THEN 0 ELSE 1 END, MABANGGIA",
            ("ÁP DỤNG", loaimay, loaingay, "TẤT CẢ", at_str, at_str, loaingay),
            _map,
        )


__all__ = ["BanggiaRepo", "Banggia"]
