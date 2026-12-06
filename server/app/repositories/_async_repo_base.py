"""Shared helpers for the async repositories introduced by the revamp.

The new repositories under this package use :class:`server.database.db.Database`
(an async-friendly ``pyodbc`` connection pool) together with
:func:`server.database.db.parameterized` so every SQL statement is bound via
``?`` placeholders and validated before reaching the driver.

The helpers below centralise the boring "open cursor, execute, fetch" pattern
so each repository module stays focused on its table-specific dataclass and
queries.

All helpers re-raise ``pyodbc.Error`` as :class:`DatabaseError` to match the
contract documented on ``Database.acquire``.

Requirements: 13.2.
"""
from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable, List, Mapping, Optional, Sequence, Tuple, TypeVar

import pyodbc

from server.database.db import Database, DatabaseError, parameterized

T = TypeVar("T")

RowMapper = Callable[[Mapping[str, Any]], T]


def _row_to_mapping(cursor: pyodbc.Cursor, row: Sequence[Any]) -> dict[str, Any]:
    columns = [c[0] for c in cursor.description]
    return {col: row[idx] for idx, col in enumerate(columns)}


async def fetch_one(
    db: Database,
    sql: str,
    params: Tuple[Any, ...],
    mapper: RowMapper[T],
) -> Optional[T]:
    """Execute ``sql`` with ``params`` and return the first row mapped or ``None``."""
    sql, args = parameterized(sql, *params)

    def _run(conn: pyodbc.Connection) -> Optional[T]:
        cursor = conn.cursor()
        try:
            cursor.execute(sql, args)
            row = cursor.fetchone()
            if row is None:
                return None
            return mapper(_row_to_mapping(cursor, row))
        finally:
            cursor.close()

    async with db.acquire() as conn:
        try:
            return await asyncio.to_thread(_run, conn)
        except pyodbc.Error as exc:
            raise DatabaseError(str(exc)) from exc


async def fetch_all(
    db: Database,
    sql: str,
    params: Tuple[Any, ...],
    mapper: RowMapper[T],
) -> List[T]:
    """Execute ``sql`` and return every row mapped via ``mapper``."""
    sql, args = parameterized(sql, *params)

    def _run(conn: pyodbc.Connection) -> List[T]:
        cursor = conn.cursor()
        try:
            cursor.execute(sql, args)
            rows = cursor.fetchall()
            return [mapper(_row_to_mapping(cursor, row)) for row in rows]
        finally:
            cursor.close()

    async with db.acquire() as conn:
        try:
            return await asyncio.to_thread(_run, conn)
        except pyodbc.Error as exc:
            raise DatabaseError(str(exc)) from exc


async def execute(
    db: Database,
    sql: str,
    params: Tuple[Any, ...],
) -> int:
    """Execute a non-query statement and return ``cursor.rowcount``.

    The transaction is committed on success and rolled back on failure.
    """
    sql, args = parameterized(sql, *params)

    def _run(conn: pyodbc.Connection) -> int:
        cursor = conn.cursor()
        try:
            cursor.execute(sql, args)
            rowcount = cursor.rowcount
            conn.commit()
            return rowcount
        except pyodbc.Error:
            try:
                conn.rollback()
            except pyodbc.Error:
                pass
            raise
        finally:
            cursor.close()

    async with db.acquire() as conn:
        try:
            return await asyncio.to_thread(_run, conn)
        except pyodbc.Error as exc:
            raise DatabaseError(str(exc)) from exc


async def execute_returning_id(
    db: Database,
    sql: str,
    params: Tuple[Any, ...],
) -> Optional[int]:
    """Execute an ``INSERT ... OUTPUT INSERTED.<pk>`` and return the new id."""
    sql, args = parameterized(sql, *params)

    def _run(conn: pyodbc.Connection) -> Optional[int]:
        cursor = conn.cursor()
        try:
            cursor.execute(sql, args)
            row = cursor.fetchone()
            conn.commit()
            return None if row is None else int(row[0])
        except pyodbc.Error:
            try:
                conn.rollback()
            except pyodbc.Error:
                pass
            raise
        finally:
            cursor.close()

    async with db.acquire() as conn:
        try:
            return await asyncio.to_thread(_run, conn)
        except pyodbc.Error as exc:
            raise DatabaseError(str(exc)) from exc


__all__ = [
    "fetch_one",
    "fetch_all",
    "execute",
    "execute_returning_id",
]
