"""Repository for the ``KHACHHANG`` (customer) table.

All queries are bound via :func:`server.database.db.parameterized` and return
plain dataclasses defined in this module.

Requirements: 13.2.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import List, Mapping, Optional

from server.database.db import Database

from ._async_repo_base import execute, fetch_all, fetch_one


@dataclass(frozen=True)
class Khachhang:
    """Plain row from ``KHACHHANG``."""

    makhachhang: int
    hoten: str
    sodienthoai: Optional[str]
    tendangnhap: Optional[str]
    matkhau: Optional[str]
    sodu: Decimal
    loaikhach: str
    trangthai: str
    ngaytao: Optional[datetime]


def _map(row: Mapping[str, object]) -> Khachhang:
    return Khachhang(
        makhachhang=int(row["MAKHACHHANG"]),
        hoten=str(row["HOTEN"]),
        sodienthoai=row["SODIENTHOAI"] if row["SODIENTHOAI"] is None else str(row["SODIENTHOAI"]),
        tendangnhap=row["TENDANGNHAP"] if row["TENDANGNHAP"] is None else str(row["TENDANGNHAP"]),
        matkhau=row["MATKHAU"] if row["MATKHAU"] is None else str(row["MATKHAU"]),
        sodu=Decimal(row["SODU"]),
        loaikhach=str(row["LOAIKHACH"]),
        trangthai=str(row["TRANGTHAI"]),
        ngaytao=row.get("NGAYTAO") if isinstance(row.get("NGAYTAO"), datetime) or row.get("NGAYTAO") is None else None,  # type: ignore[arg-type]
    )


_SELECT = (
    "SELECT MAKHACHHANG, HOTEN, SODIENTHOAI, TENDANGNHAP, MATKHAU, SODU, "
    "LOAIKHACH, TRANGTHAI, NGAYTAO FROM KHACHHANG"
)


class KhachhangRepo:
    """Async repository for ``KHACHHANG``."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def get(self, makhachhang: int) -> Optional[Khachhang]:
        return await fetch_one(
            self._db,
            f"{_SELECT} WHERE MAKHACHHANG = ?",
            (makhachhang,),
            _map,
        )

    async def find_by_username(self, username: str) -> Optional[Khachhang]:
        return await fetch_one(
            self._db,
            f"{_SELECT} WHERE TENDANGNHAP = ?",
            (username,),
            _map,
        )

    async def list(self, limit: int = 200) -> List[Khachhang]:
        return await fetch_all(
            self._db,
            f"{_SELECT} ORDER BY MAKHACHHANG OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY",
            (int(limit),),
            _map,
        )

    async def update_password(self, makhachhang: int, password_hash: str) -> int:
        """Persist a bcrypt hash into ``MATKHAU``."""
        return await execute(
            self._db,
            "UPDATE KHACHHANG SET MATKHAU = ? WHERE MAKHACHHANG = ?",
            (password_hash, makhachhang),
        )

    async def deduct_balance(
        self,
        makhachhang: int,
        previous: Decimal,
        delta: Decimal,
    ) -> int:
        """Compare-and-swap balance deduction.

        Returns the number of rows updated (``1`` on success, ``0`` if the row
        had already changed - the caller is expected to retry).
        """
        return await execute(
            self._db,
            "UPDATE KHACHHANG SET SODU = SODU - ? WHERE MAKHACHHANG = ? AND SODU = ?",
            (delta, makhachhang, previous),
        )

    async def add_balance(self, makhachhang: int, delta: Decimal) -> int:
        return await execute(
            self._db,
            "UPDATE KHACHHANG SET SODU = SODU + ? WHERE MAKHACHHANG = ?",
            (delta, makhachhang),
        )

    async def add_playtime(self, makhachhang: int, minutes: int) -> int:
        return await execute(
            self._db,
            "UPDATE KHACHHANG SET TONGGIOCHOI = ISNULL(TONGGIOCHOI, 0) + ? WHERE MAKHACHHANG = ?",
            (int(minutes), makhachhang),
        )


__all__ = ["KhachhangRepo", "Khachhang"]
