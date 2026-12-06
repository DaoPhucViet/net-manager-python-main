"""Property test for the hour-of-day session-start histogram.

Covers task 14.3 of the game-cafe-system-revamp spec.

**Property 24: Hour-of-day histogram**

For any half-open range ``[frm, to)`` and any database state expressed as
``(hour, count)`` rows returned by the underlying aggregation query,
:meth:`AnalyticsEngine.session_starts_by_hour` returns a list with the
following invariants:

1. The list has length exactly 24 (one bucket per hour-of-day).
2. Every element is a non-negative integer.
3. Bucket ``h`` equals the count returned by the database for hour ``h``,
   defaulting to ``0`` when no row was emitted for that hour.
4. The sum of the list equals the total number of session-start rows that
   fall in the range, i.e. ``sum(buckets) == sum(counts)`` for every well
   formed input.

Hypothesis generates synthetic ``(hour, count)`` row sets ranging over all
24 hour-of-day buckets and the test feeds them through a ``FakeCursor``
that the engine consumes as if they came from SQL Server.  This isolates
the aggregation logic - the slice that has to honour Req 11.3 - from the
real ``PHIENCHOI`` table and the live database driver.

**Validates: Requirements 11.3**
"""
from __future__ import annotations

import asyncio
from datetime import date, timedelta
from typing import Any, List, Sequence, Tuple

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.analytics_engine import AnalyticsEngine, HOUR_BINS
from server.config import ServerConfig
from server.database.db import Database


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Test doubles - mirror the FakeCursor / FakeConnection used by the unit
# tests under ``tests/unit/test_analytics_engine.py`` so the property test
# exercises the same aggregation path without touching SQL Server.
# ---------------------------------------------------------------------------


class _FakeCursor:
    def __init__(
        self,
        columns: Sequence[str] = (),
        rows: Sequence[Sequence[Any]] = (),
    ) -> None:
        self._columns = list(columns)
        self._rows = [list(r) for r in rows]
        self.executions: List[Tuple[str, Tuple[Any, ...]]] = []
        self.description: List[Tuple[str, ...]] | None = (
            [(c,) for c in columns] if columns else None
        )
        self.closed = False

    def execute(self, sql: str, params: Tuple[Any, ...] = ()) -> None:
        self.executions.append((sql, tuple(params)))
        self.description = (
            [(c,) for c in self._columns] if self._columns else self.description
        )

    def fetchall(self) -> List[Sequence[Any]]:
        rows = list(self._rows)
        self._rows = []
        return [list(r) for r in rows]

    def close(self) -> None:
        self.closed = True


class _FakeConnection:
    def __init__(self, cursors: Sequence[_FakeCursor]) -> None:
        self._cursors = list(cursors)
        self.closed = False

    def cursor(self) -> _FakeCursor:
        if not self._cursors:
            raise AssertionError("Test asked for more cursors than scripted")
        return self._cursors.pop(0)

    def commit(self) -> None:  # pragma: no cover - aggregation queries do not commit
        pass

    def rollback(self) -> None:  # pragma: no cover - same
        pass

    def close(self) -> None:
        self.closed = True


def _make_db(connection: _FakeConnection) -> Database:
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


def _disabled_config() -> ServerConfig:
    return ServerConfig(
        db_dsn="",
        rt_host="0.0.0.0",
        rt_port=9999,
        openai_api_key="",
        ai_summary_enabled=False,
    )


def _engine_for_rows(rows: Sequence[Tuple[int, int]]) -> AnalyticsEngine:
    cursor = _FakeCursor(("HOUR_BUCKET", "TOTAL"), rows)
    conn = _FakeConnection([cursor])
    return AnalyticsEngine(_make_db(conn), _disabled_config())


def _run(coro):
    """Run a coroutine on a fresh event loop so each Hypothesis example is
    isolated from the others."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------


# Hypothesis builds a list of ``(hour, count)`` pairs with **unique hour
# values** in ``[0, 24)`` so the generated rows mirror the ``GROUP BY
# DATEPART(HOUR, ...)`` shape produced by SQL Server.  Counts are
# bounded but allowed to be zero (an explicit zero-row from the database
# must still survive the aggregation).
_db_rows_strategy = st.lists(
    st.tuples(
        st.integers(min_value=0, max_value=HOUR_BINS - 1),
        st.integers(min_value=0, max_value=10_000),
    ),
    min_size=0,
    max_size=HOUR_BINS,
    unique_by=lambda pair: pair[0],
)


# Date strategy keeps ``frm <= to`` so the engine's range validation
# never short-circuits the aggregation we want to exercise.
_date_strategy = st.dates(
    min_value=date(2020, 1, 1),
    max_value=date(2030, 12, 31),
)


@st.composite
def _date_ranges(draw: st.DrawFn) -> Tuple[date, date]:
    frm = draw(_date_strategy)
    span_days = draw(st.integers(min_value=0, max_value=365))
    to = frm + timedelta(days=span_days)
    return frm, to


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------


@settings(
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(rows=_db_rows_strategy, date_range=_date_ranges())
def test_session_starts_by_hour_returns_24_non_negative_buckets_summing_to_total(
    rows: List[Tuple[int, int]],
    date_range: Tuple[date, date],
) -> None:
    """Property 24: histogram length, non-negativity, per-bucket and sum.

    Validates: Requirements 11.3.
    """
    frm, to = date_range
    engine = _engine_for_rows(rows)

    buckets = _run(engine.session_starts_by_hour(frm, to))

    # 1. The list has length exactly 24.
    assert isinstance(buckets, list)
    assert len(buckets) == HOUR_BINS == 24

    # 2. Every element is a non-negative integer.
    for value in buckets:
        assert isinstance(value, int)
        assert value >= 0

    # 3. Per-bucket equality: each generated ``(hour, count)`` row lands in
    #    its own slot and every other bucket is zero.
    expected_by_hour = {hour: count for hour, count in rows}
    for hour in range(HOUR_BINS):
        assert buckets[hour] == expected_by_hour.get(hour, 0)

    # 4. The histogram sum equals the total number of session-start rows
    #    in [frm, to) - i.e. the sum of every per-hour count returned by
    #    the underlying aggregation query.
    expected_total = sum(count for _, count in rows)
    assert sum(buckets) == expected_total
