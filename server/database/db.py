"""Database access layer.

Provides:

* :class:`DatabaseError` - domain error raised in place of any ``pyodbc``
  failure so callers do not depend on ``pyodbc`` exception types.
* :func:`parameterized` - guard helper that asserts callers use ``?`` style
  parameter markers and rejects every form of ad-hoc string formatting in SQL.
* :class:`Database` - thin connection pool with an :py:meth:`Database.acquire`
  ``async`` context manager that yields a ``pyodbc.Connection``.

Requirements: 13.2 - The Database access layer SHALL use parameterized queries
through ``pyodbc`` for every SQL statement.
"""
from __future__ import annotations

import asyncio
import re
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Optional, Tuple

import pyodbc

from server.config import server_config


# ---------------------------------------------------------------------------
# Domain error
# ---------------------------------------------------------------------------


class DatabaseError(Exception):
    """Raised by the database access layer for any storage failure.

    Wrapping ``pyodbc.Error`` lets services and repositories catch a single
    domain-level exception type rather than reaching into a third-party
    driver's exception hierarchy.
    """


# ---------------------------------------------------------------------------
# Parameterized SQL guard
# ---------------------------------------------------------------------------

# Patterns that indicate SQL was assembled via Python string formatting rather
# than parameter binding.  Any of these in the SQL text is treated as a bug.
_FORBIDDEN_SUBSTRINGS: Tuple[str, ...] = (
    "%s",
    "%d",
    "%r",
    "%(",          # %(name)s style printf binding
    ".format(",    # str.format chained calls
)

# Brace placeholders such as ``{}`` or ``{0}`` produced by ``str.format`` and
# named placeholders such as ``{name}`` produced by f-strings / format.
_BRACE_PLACEHOLDER_RE = re.compile(r"\{[A-Za-z0-9_]*\}")


def parameterized(sql: str, *args: Any) -> Tuple[str, Tuple[Any, ...]]:
    """Validate and return a (sql, params) pair safe for ``cursor.execute``.

    The helper enforces three rules:

    1. ``sql`` must be a ``str``.
    2. ``sql`` must not contain any string-formatting marker (``%s``, ``{}``,
       ``.format(`` ...).  Callers must bind values via ``?`` placeholders.
    3. The number of ``?`` placeholders must equal the number of supplied
       positional arguments.

    Raises:
        DatabaseError: if any rule is violated.
    """
    if not isinstance(sql, str):
        raise DatabaseError("SQL statement must be a str literal")

    for pattern in _FORBIDDEN_SUBSTRINGS:
        if pattern in sql:
            raise DatabaseError(
                f"SQL contains forbidden string-formatting marker {pattern!r}; "
                "use '?' parameter binding instead"
            )

    if _BRACE_PLACEHOLDER_RE.search(sql):
        raise DatabaseError(
            "SQL contains forbidden brace placeholder; "
            "use '?' parameter binding instead"
        )

    expected = sql.count("?")
    if expected != len(args):
        raise DatabaseError(
            f"Parameter count mismatch: SQL has {expected} '?' placeholders "
            f"but {len(args)} argument(s) were supplied"
        )

    return sql, tuple(args)


# ---------------------------------------------------------------------------
# Connection string assembly
# ---------------------------------------------------------------------------


def _build_connection_string() -> str:
    """Build a SQL Server ODBC connection string from ``server_config``.

    When ``DB_DSN`` is set in the environment (e.g. inside a Docker
    container running against a containerised SQL Server with SA login)
    it takes precedence over the Trusted_Connection string assembled
    from ``DB_DRIVER`` / ``DB_SERVER`` / ``DB_NAME``. This lets the
    same image run unchanged on a developer workstation (Windows
    auth) and in production (SQL auth via DSN).
    """
    dsn = (server_config.db_dsn or "").strip()
    if dsn:
        return dsn
    return (
        f"DRIVER={{{server_config.DB_DRIVER}}};"
        f"SERVER={server_config.DB_SERVER};"
        f"DATABASE={server_config.DB_NAME};"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )


# ---------------------------------------------------------------------------
# Database connection pool
# ---------------------------------------------------------------------------


class Database:
    """Tiny ``pyodbc`` connection pool with an async ``acquire`` context.

    The pool holds at most ``max_size`` open connections.  Connections are
    created lazily and reused by repository code; broken connections (those
    that surfaced a ``pyodbc.Error`` during use) are discarded.
    """

    def __init__(
        self,
        connection_string: Optional[str] = None,
        *,
        max_size: int = 5,
        connect_timeout: int = 5,
    ) -> None:
        self._connection_string = connection_string or _build_connection_string()
        self._max_size = max_size
        self._connect_timeout = connect_timeout
        self._pool: list[pyodbc.Connection] = []
        self._size = 0
        self._lock = asyncio.Lock()
        self._closed = False

    # -- internal helpers -------------------------------------------------

    async def _connect(self) -> pyodbc.Connection:
        try:
            return await asyncio.to_thread(
                pyodbc.connect,
                self._connection_string,
                timeout=self._connect_timeout,
            )
        except pyodbc.Error as exc:
            raise DatabaseError(f"Failed to connect to database: {exc}") from exc

    async def _close_quietly(self, conn: pyodbc.Connection) -> None:
        try:
            await asyncio.to_thread(conn.close)
        except pyodbc.Error:
            # Connection was already broken; nothing we can do about it.
            pass

    # -- public API -------------------------------------------------------

    @asynccontextmanager
    async def acquire(self) -> AsyncIterator[pyodbc.Connection]:
        """Yield a pooled connection inside an ``async with`` block.

        Any ``pyodbc.Error`` raised by user code is converted to
        :class:`DatabaseError`, the underlying connection is dropped (not
        returned to the pool) and the pool size accounting is corrected.
        """
        if self._closed:
            raise DatabaseError("Database pool is closed")

        conn: Optional[pyodbc.Connection] = None

        # Try to reuse an idle connection; otherwise reserve a slot for a
        # fresh connection that we open outside the lock.
        async with self._lock:
            if self._pool:
                conn = self._pool.pop()
            elif self._size < self._max_size:
                self._size += 1

        if conn is None:
            try:
                conn = await self._connect()
            except DatabaseError:
                async with self._lock:
                    self._size -= 1
                raise

        broken = False
        try:
            yield conn
        except pyodbc.Error as exc:
            broken = True
            raise DatabaseError(str(exc)) from exc
        except DatabaseError:
            broken = True
            raise
        finally:
            if broken:
                await self._close_quietly(conn)
                async with self._lock:
                    self._size -= 1
            else:
                async with self._lock:
                    if self._closed:
                        await self._close_quietly(conn)
                        self._size -= 1
                    else:
                        self._pool.append(conn)

    async def close(self) -> None:
        """Close every pooled connection and reject further ``acquire`` calls."""
        async with self._lock:
            self._closed = True
            pool = list(self._pool)
            self._pool.clear()
            self._size = 0

        for conn in pool:
            await self._close_quietly(conn)


# ---------------------------------------------------------------------------
# Backwards-compatible synchronous helpers
# ---------------------------------------------------------------------------
#
# Existing modules (``server.app.repositories.base_repository`` and the legacy
# CLI test helpers under ``server/database/test_db.py``) rely on
# ``get_connection`` and ``test_connection`` returning a synchronous
# ``pyodbc.Connection``.  These helpers are preserved so the new ``Database``
# class can land without breaking the rest of the codebase.


def get_connection() -> Optional[pyodbc.Connection]:
    """Return a synchronous ``pyodbc`` connection or ``None`` on failure.

    Kept for backwards compatibility with the existing repository layer; new
    code should prefer :class:`Database`.
    """
    try:
        return pyodbc.connect(_build_connection_string(), timeout=5)
    except pyodbc.Error as exc:
        # Mirror the historical behaviour: log and return None rather than
        # propagate the driver exception.
        print(f"❌ Database connection failed: {exc}")
        return None


def test_connection() -> bool:
    """Smoke-check connectivity by issuing ``SELECT @@VERSION``."""
    conn = get_connection()
    if conn is None:
        return False
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT @@VERSION")
        cursor.fetchone()
        cursor.close()
        return True
    except pyodbc.Error as exc:
        print(f"❌ Test connection failed: {exc}")
        return False
    finally:
        try:
            conn.close()
        except pyodbc.Error:
            pass


__all__ = [
    "Database",
    "DatabaseError",
    "parameterized",
    "get_connection",
    "test_connection",
]
