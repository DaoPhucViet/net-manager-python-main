"""Unit tests for the async revamp repositories under
``server.app.repositories``.

These tests cover a representative sample of the eleven repositories
(``KhachhangRepo``, ``MaytramRepo``, ``MachineTokenRepo``) and verify that:

* Every issued SQL statement uses ``?`` placeholders (i.e. flows through
  :func:`server.database.db.parameterized`) - any string-formatted SQL would
  raise :class:`DatabaseError` before ``cursor.execute`` is reached.
* Bound parameters are forwarded verbatim and in order.
* Returned rows are mapped into the per-table dataclass without altering
  values.

The tests mirror the ``FakeConnection`` technique used in
``tests/unit/test_database_db.py``: ``Database._connect`` is monkey-patched to
yield a stub connection whose cursor records the ``(sql, params)`` pair and
returns canned rows.

Requirements: 13.2.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from decimal import Decimal
from typing import Any, List, Mapping, Sequence, Tuple

import pytest

from server.app.repositories import (
    Khachhang,
    KhachhangRepo,
    MachineToken,
    MachineTokenRepo,
    Maytram,
    MaytramRepo,
)
from server.database.db import Database


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------


class _FakeCursor:
    """Records ``execute`` calls and returns scripted fetch results."""

    def __init__(
        self,
        columns: Sequence[str] = (),
        rows: Sequence[Sequence[Any]] = (),
        rowcount: int = 0,
    ) -> None:
        self._columns = list(columns)
        self._rows = [list(r) for r in rows]
        self.rowcount = rowcount
        self.executions: List[Tuple[str, Tuple[Any, ...]]] = []
        self.description: List[Tuple[str, ...]] | None = (
            [(c,) for c in columns] if columns else None
        )
        self.closed = False
        self._next_row_index = 0

    def execute(self, sql: str, params: Tuple[Any, ...] = ()) -> None:
        # ``pyodbc.Cursor.execute`` accepts the params tuple as a single
        # positional argument - mirror that contract here.
        self.executions.append((sql, tuple(params)))
        self._next_row_index = 0
        self.description = (
            [(c,) for c in self._columns] if self._columns else self.description
        )

    def fetchone(self) -> Sequence[Any] | None:
        if self._next_row_index >= len(self._rows):
            return None
        row = self._rows[self._next_row_index]
        self._next_row_index += 1
        return row

    def fetchall(self) -> List[Sequence[Any]]:
        rows = self._rows[self._next_row_index :]
        self._next_row_index = len(self._rows)
        return [list(r) for r in rows]

    def close(self) -> None:
        self.closed = True


class _FakeConnection:
    def __init__(self, cursors: Sequence[_FakeCursor]) -> None:
        self._cursors = list(cursors)
        self.commits = 0
        self.rollbacks = 0
        self.closed = False

    def cursor(self) -> _FakeCursor:
        if not self._cursors:
            raise AssertionError("Test asked for more cursors than scripted")
        return self._cursors.pop(0)

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def close(self) -> None:
        self.closed = True


def _make_db(connection: _FakeConnection) -> Database:
    """Build a ``Database`` whose ``_connect`` returns ``connection`` once."""
    db = Database(connection_string="UNUSED", max_size=1)
    used = False

    async def _fake_connect() -> _FakeConnection:
        nonlocal used
        if used:
            raise AssertionError("Single-connection fake reused unexpectedly")
        used = True
        return connection  # type: ignore[return-value]

    db._connect = _fake_connect  # type: ignore[assignment]
    return db


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# KhachhangRepo
# ---------------------------------------------------------------------------


class TestKhachhangRepo:
    _COLS = (
        "MAKHACHHANG",
        "HOTEN",
        "SODIENTHOAI",
        "TENDANGNHAP",
        "MATKHAU",
        "SODU",
        "LOAIKHACH",
        "TRANGTHAI",
        "NGAYTAO",
    )

    def _row(self, **overrides: Any) -> Tuple[Any, ...]:
        defaults: dict[str, Any] = {
            "MAKHACHHANG": 7,
            "HOTEN": "Nguyen Van A",
            "SODIENTHOAI": "0900000001",
            "TENDANGNHAP": "user1",
            "MATKHAU": "$2b$12$abcdefghijklmnopqrstuv",
            "SODU": Decimal("12345.67"),
            "LOAIKHACH": "THƯỜNG",
            "TRANGTHAI": "HOẠT ĐỘNG",
            "NGAYTAO": datetime(2026, 1, 1, 12, 0, 0),
        }
        defaults.update(overrides)
        return tuple(defaults[c] for c in self._COLS)

    def test_get_uses_placeholder_and_maps_row(self) -> None:
        cursor = _FakeCursor(self._COLS, [self._row()])
        conn = _FakeConnection([cursor])
        repo = KhachhangRepo(_make_db(conn))

        result = _run(repo.get(7))

        sql, params = cursor.executions[0]
        assert "?" in sql and "%s" not in sql and "{" not in sql
        assert params == (7,)
        assert isinstance(result, Khachhang)
        assert result.makhachhang == 7
        assert result.sodu == Decimal("12345.67")

    def test_find_by_username_binds_username(self) -> None:
        cursor = _FakeCursor(self._COLS, [self._row(TENDANGNHAP="alice")])
        conn = _FakeConnection([cursor])
        repo = KhachhangRepo(_make_db(conn))

        _run(repo.find_by_username("alice"))

        sql, params = cursor.executions[0]
        assert "WHERE TENDANGNHAP = ?" in sql
        assert params == ("alice",)

    def test_get_returns_none_when_no_row(self) -> None:
        cursor = _FakeCursor(self._COLS, [])
        conn = _FakeConnection([cursor])
        repo = KhachhangRepo(_make_db(conn))

        result = _run(repo.get(999))
        assert result is None

    def test_list_passes_limit_through_placeholder(self) -> None:
        cursor = _FakeCursor(self._COLS, [self._row(MAKHACHHANG=1), self._row(MAKHACHHANG=2)])
        conn = _FakeConnection([cursor])
        repo = KhachhangRepo(_make_db(conn))

        rows = _run(repo.list(limit=50))

        sql, params = cursor.executions[0]
        assert "FETCH NEXT ? ROWS ONLY" in sql
        assert params == (50,)
        assert [r.makhachhang for r in rows] == [1, 2]

    def test_deduct_balance_uses_compare_and_swap(self) -> None:
        cursor = _FakeCursor(rowcount=1)
        conn = _FakeConnection([cursor])
        repo = KhachhangRepo(_make_db(conn))

        affected = _run(
            repo.deduct_balance(7, Decimal("100.00"), Decimal("0.50"))
        )

        sql, params = cursor.executions[0]
        assert sql == (
            "UPDATE KHACHHANG SET SODU = SODU - ? "
            "WHERE MAKHACHHANG = ? AND SODU = ?"
        )
        assert params == (Decimal("0.50"), 7, Decimal("100.00"))
        assert affected == 1
        assert conn.commits == 1

    def test_update_password_commits_on_success(self) -> None:
        cursor = _FakeCursor(rowcount=1)
        conn = _FakeConnection([cursor])
        repo = KhachhangRepo(_make_db(conn))

        affected = _run(repo.update_password(7, "$2b$12$xyz"))

        sql, params = cursor.executions[0]
        assert "UPDATE KHACHHANG SET MATKHAU = ? WHERE MAKHACHHANG = ?" == sql
        assert params == ("$2b$12$xyz", 7)
        assert affected == 1
        assert conn.commits == 1


# ---------------------------------------------------------------------------
# MaytramRepo
# ---------------------------------------------------------------------------


class TestMaytramRepo:
    _COLS = (
        "MAMAY",
        "TENMAY",
        "LOAIMAY",
        "TRANGTHAI",
        "VITRI",
        "GHICHU",
        "IPMAY",
        "NGAYTAO",
    )

    def _row(self, **overrides: Any) -> Tuple[Any, ...]:
        defaults: dict[str, Any] = {
            "MAMAY": 1,
            "TENMAY": "PC-01",
            "LOAIMAY": "THƯỜNG",
            "TRANGTHAI": "TRỐNG",
            "VITRI": "Tầng 1",
            "GHICHU": None,
            "IPMAY": "26.10.0.1",
            "NGAYTAO": datetime(2026, 1, 1, 9, 0, 0),
        }
        defaults.update(overrides)
        return tuple(defaults[c] for c in self._COLS)

    def test_find_by_ip_uses_placeholder(self) -> None:
        cursor = _FakeCursor(self._COLS, [self._row()])
        conn = _FakeConnection([cursor])
        repo = MaytramRepo(_make_db(conn))

        machine = _run(repo.find_by_ip("26.10.0.1"))

        sql, params = cursor.executions[0]
        assert "WHERE IPMAY = ?" in sql
        assert params == ("26.10.0.1",)
        assert isinstance(machine, Maytram)
        assert machine.ipmay == "26.10.0.1"
        assert machine.tenmay == "PC-01"

    def test_list_orders_by_id_and_returns_all_rows(self) -> None:
        rows = [self._row(MAMAY=1), self._row(MAMAY=2, TENMAY="PC-02")]
        cursor = _FakeCursor(self._COLS, rows)
        conn = _FakeConnection([cursor])
        repo = MaytramRepo(_make_db(conn))

        machines = _run(repo.list())

        sql, params = cursor.executions[0]
        assert sql.endswith("ORDER BY MAMAY")
        assert params == ()
        assert [m.mamay for m in machines] == [1, 2]

    def test_update_status_commits_change(self) -> None:
        cursor = _FakeCursor(rowcount=1)
        conn = _FakeConnection([cursor])
        repo = MaytramRepo(_make_db(conn))

        rowcount = _run(repo.update_status(1, "ĐANG SỬ DỤNG"))

        sql, params = cursor.executions[0]
        assert sql == "UPDATE MAYTRAM SET TRANGTHAI = ? WHERE MAMAY = ?"
        assert params == ("ĐANG SỬ DỤNG", 1)
        assert rowcount == 1
        assert conn.commits == 1

    def test_insert_returns_new_id(self) -> None:
        cursor = _FakeCursor(("MAMAY",), [(42,)], rowcount=1)
        conn = _FakeConnection([cursor])
        repo = MaytramRepo(_make_db(conn))

        new_id = _run(repo.insert("PC-99", "VIP", ipmay="26.10.0.99"))

        sql, params = cursor.executions[0]
        assert "INSERT INTO MAYTRAM" in sql
        assert "OUTPUT INSERTED.MAMAY" in sql
        # ``?`` placeholders for the six bound columns.
        assert sql.count("?") == 6
        assert params == ("PC-99", "VIP", "TRỐNG", None, None, "26.10.0.99")
        assert new_id == 42


# ---------------------------------------------------------------------------
# MachineTokenRepo
# ---------------------------------------------------------------------------


class TestMachineTokenRepo:
    _COLS = ("MATOKEN", "MAMAY", "TOKEN_HASH", "TRANGTHAI", "NGAYTAO", "NGAYTHUHOI")

    def _row(self, **overrides: Any) -> Tuple[Any, ...]:
        defaults: dict[str, Any] = {
            "MATOKEN": 5,
            "MAMAY": 1,
            "TOKEN_HASH": "a" * 64,
            "TRANGTHAI": "ÁP DỤNG",
            "NGAYTAO": datetime(2026, 1, 1, 9, 0, 0),
            "NGAYTHUHOI": None,
        }
        defaults.update(overrides)
        return tuple(defaults[c] for c in self._COLS)

    def test_find_by_hash_uses_placeholder(self) -> None:
        cursor = _FakeCursor(self._COLS, [self._row()])
        conn = _FakeConnection([cursor])
        repo = MachineTokenRepo(_make_db(conn))

        token = _run(repo.find_by_hash("a" * 64))

        sql, params = cursor.executions[0]
        assert "WHERE TOKEN_HASH = ?" in sql
        assert params == ("a" * 64,)
        assert isinstance(token, MachineToken)
        assert token.mamay == 1
        assert token.trangthai == "ÁP DỤNG"

    def test_revoke_updates_only_active_tokens(self) -> None:
        cursor = _FakeCursor(rowcount=2)
        conn = _FakeConnection([cursor])
        repo = MachineTokenRepo(_make_db(conn))

        when = datetime(2026, 2, 1, 10, 0, 0)
        affected = _run(repo.revoke(1, when))

        sql, params = cursor.executions[0]
        assert "UPDATE MACHINE_TOKEN" in sql
        assert "WHERE MAMAY = ? AND TRANGTHAI = ?" in sql
        assert params == ("THU HỒI", when, 1, "ÁP DỤNG")
        assert affected == 2
        assert conn.commits == 1

    def test_insert_returns_new_token_id(self) -> None:
        cursor = _FakeCursor(("MATOKEN",), [(11,)], rowcount=1)
        conn = _FakeConnection([cursor])
        repo = MachineTokenRepo(_make_db(conn))

        when = datetime(2026, 1, 1, 9, 0, 0)
        new_id = _run(repo.insert(1, "b" * 64, when))

        sql, params = cursor.executions[0]
        assert "INSERT INTO MACHINE_TOKEN" in sql
        assert sql.count("?") == 4
        assert params == (1, "b" * 64, "ÁP DỤNG", when)
        assert new_id == 11
