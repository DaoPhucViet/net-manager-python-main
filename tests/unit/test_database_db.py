"""Unit tests for ``server.database.db``.

Covers:

* ``parameterized`` rejects every form of string-formatted SQL and validates
  placeholder count.
* ``Database.acquire`` returns a connection from the pool, reuses it, and
  re-raises ``pyodbc.Error`` as ``DatabaseError`` while dropping the broken
  connection.

Requirement reference: 13.2.
"""
from __future__ import annotations

import asyncio
from typing import List

import pyodbc
import pytest

from server.database.db import Database, DatabaseError, parameterized


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# parameterized()
# ---------------------------------------------------------------------------


class TestParameterized:
    def test_returns_sql_and_args_on_valid_input(self) -> None:
        sql, params = parameterized(
            "SELECT * FROM KHACHHANG WHERE MAKHACHHANG = ?", "K001"
        )
        assert sql == "SELECT * FROM KHACHHANG WHERE MAKHACHHANG = ?"
        assert params == ("K001",)

    def test_accepts_zero_placeholders_and_zero_args(self) -> None:
        sql, params = parameterized("SELECT 1")
        assert sql == "SELECT 1"
        assert params == ()

    @pytest.mark.parametrize(
        "bad_sql",
        [
            "SELECT * FROM T WHERE id = %s",
            "SELECT * FROM T WHERE id = %d",
            "SELECT * FROM T WHERE id = %(uid)s",
            "SELECT * FROM T WHERE id = {}",
            "SELECT * FROM T WHERE id = {uid}",
            "SELECT * FROM T WHERE id = {0}",
        ],
    )
    def test_rejects_string_formatted_sql(self, bad_sql: str) -> None:
        with pytest.raises(DatabaseError):
            parameterized(bad_sql, 1)

    def test_rejects_format_method_call_in_sql(self) -> None:
        # Reproduces a common bug: SQL assembled via ``str.format`` and the
        # call site forgot to actually format the values.
        with pytest.raises(DatabaseError):
            parameterized("SELECT * FROM T WHERE id = ?.format(1)", 1)

    def test_rejects_placeholder_arg_count_mismatch(self) -> None:
        with pytest.raises(DatabaseError):
            parameterized("SELECT * FROM T WHERE id = ? AND name = ?", 1)

    def test_rejects_non_string_sql(self) -> None:
        with pytest.raises(DatabaseError):
            parameterized(b"SELECT 1")  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Database.acquire()
# ---------------------------------------------------------------------------


class _FakeConnection:
    """Minimal stand-in for ``pyodbc.Connection`` used in unit tests."""

    def __init__(self, label: str) -> None:
        self.label = label
        self.closed = False

    def close(self) -> None:
        self.closed = True


def _make_pool(connections: List[_FakeConnection], **kwargs) -> Database:
    """Build a ``Database`` whose ``_connect`` yields a queue of fakes."""
    db = Database(connection_string="UNUSED", **kwargs)
    queue = list(connections)

    async def _fake_connect() -> _FakeConnection:
        if not queue:
            raise AssertionError("Test asked for more connections than provided")
        return queue.pop(0)

    db._connect = _fake_connect  # type: ignore[assignment]
    return db


def test_acquire_yields_and_returns_connection_to_pool() -> None:
    fake = _FakeConnection("c1")
    db = _make_pool([fake])

    async def scenario() -> None:
        async with db.acquire() as conn:
            assert conn is fake
        # Acquire again - the same connection must be re-used because the
        # context manager exited cleanly.
        async with db.acquire() as conn2:
            assert conn2 is fake

    asyncio.run(scenario())
    assert fake.closed is False


def test_acquire_wraps_pyodbc_error_and_drops_connection() -> None:
    fake = _FakeConnection("c1")
    db = _make_pool([fake, _FakeConnection("c2")], max_size=2)

    async def scenario() -> None:
        with pytest.raises(DatabaseError):
            async with db.acquire():
                raise pyodbc.Error("boom")
        # Broken connection must not be reused; next acquire opens a fresh one.
        async with db.acquire() as conn:
            assert conn.label == "c2"

    asyncio.run(scenario())
    assert fake.closed is True


def test_acquire_after_close_raises() -> None:
    db = _make_pool([_FakeConnection("c1")])

    async def scenario() -> None:
        await db.close()
        with pytest.raises(DatabaseError):
            async with db.acquire():
                pass

    asyncio.run(scenario())


def test_close_disposes_pooled_connections() -> None:
    fake = _FakeConnection("c1")
    db = _make_pool([fake])

    async def scenario() -> None:
        async with db.acquire():
            pass
        await db.close()

    asyncio.run(scenario())
    assert fake.closed is True
