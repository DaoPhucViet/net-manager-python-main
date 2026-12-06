"""Property test for the top-N analytics shape.

Covers task 14.2 of the game-cafe-system-revamp spec.

**Property 23: Top-N analytics shape**

For any date range and any source dataset (services, sessions, deposits),
the four top-N analytics methods exposed by
:class:`server.app.services.analytics_engine.AnalyticsEngine`:

* :meth:`AnalyticsEngine.top_items`,
* :meth:`AnalyticsEngine.services_per_customer`,
* :meth:`AnalyticsEngine.top_machines`,
* :meth:`AnalyticsEngine.top_depositors`,

return a list whose length is at most the requested ``limit`` and whose
entries are sorted in descending order by their documented metric (total
quantity, total minutes or total deposit amount).

The test wires the engine to a synthetic cursor backed by the same
``FakeCursor`` / ``FakeConnection`` doubles used by
``tests/unit/test_analytics_engine.py``.  Hypothesis generates the source
rows that the cursor will hand back to the engine; for the SQL-driven
methods the rows are pre-sorted by their metric to simulate the
``ORDER BY`` clause executed by SQL Server, while for the Python-driven
``top_depositors`` aggregation the rows are intentionally fed in arbitrary
order so the engine performs the ranking itself.

**Validates: Requirements 11.1, 11.2, 11.4, 11.6**
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, List, Sequence, Tuple

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.analytics_engine import (
    AnalyticsEngine,
    DepositStat,
    ItemStat,
    MachineStat,
    ServiceStat,
)
from server.config import ServerConfig
from server.database.db import Database


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Test doubles - mirror tests/unit/test_analytics_engine.py
# ---------------------------------------------------------------------------


class _FakeCursor:
    """Minimal pyodbc-compatible cursor that replays scripted rows."""

    def __init__(
        self,
        columns: Sequence[str],
        rows: Sequence[Sequence[Any]],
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

    def fetchone(self) -> Sequence[Any] | None:
        if not self._rows:
            return None
        return list(self._rows.pop(0))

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
    """Wrap a ``_FakeConnection`` in a ``Database`` instance.

    The internal ``_connect`` hook is replaced by a single-shot stub so
    that ``async with db.acquire()`` returns the prepared fake connection.
    """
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
    """ServerConfig with the AI summary path disabled."""
    return ServerConfig(
        db_dsn="",
        rt_host="0.0.0.0",
        rt_port=9999,
        openai_api_key="",
        ai_summary_enabled=False,
    )


def _engine(cursors: Sequence[_FakeCursor]) -> AnalyticsEngine:
    conn = _FakeConnection(cursors)
    return AnalyticsEngine(_make_db(conn), _disabled_config())


def _run(coro):
    """Run a coroutine on a fresh event loop so Hypothesis examples are
    isolated from one another."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------


_LIMIT_STRATEGY = st.integers(min_value=1, max_value=20)


@st.composite
def _date_range(draw) -> Tuple[date, date]:
    start = draw(
        st.dates(min_value=date(2024, 1, 1), max_value=date(2026, 12, 31))
    )
    span = draw(st.integers(min_value=0, max_value=120))
    return start, start + timedelta(days=span)


# Source-dataset row strategies.  We model what the SQL aggregation would
# produce for each top-N method *before* the ``ORDER BY ... DESC`` clause
# is applied: a list of distinct rows keyed by the entity identifier.
_ITEM_ROW = st.tuples(
    st.integers(min_value=1, max_value=200),     # MADICHVU
    st.text(min_size=0, max_size=24),            # TENDICHVU
    st.integers(min_value=0, max_value=10_000),  # TOTAL_QUANTITY
    st.integers(min_value=0, max_value=10_000_000),  # TOTAL_REVENUE
)


_SERVICE_ROW = st.tuples(
    st.text(min_size=1, max_size=24),            # LOAIDICHVU
    st.integers(min_value=0, max_value=10_000),  # TOTAL_QUANTITY
)


_MACHINE_ROW = st.tuples(
    st.integers(min_value=1, max_value=200),     # MAMAY
    st.text(min_size=0, max_size=24),            # TENMAY
    st.integers(min_value=0, max_value=100_000), # TOTAL_MINUTES
)


@st.composite
def _items_dataset(draw) -> List[Tuple[int, str, int, int]]:
    """Generate a list of distinct ``MADICHVU`` rows."""
    rows = draw(st.lists(_ITEM_ROW, min_size=0, max_size=30))
    seen: dict[int, Tuple[int, str, int, int]] = {}
    for row in rows:
        seen.setdefault(row[0], row)
    return list(seen.values())


@st.composite
def _services_dataset(draw) -> List[Tuple[str, int]]:
    """Generate a list of distinct ``LOAIDICHVU`` rows."""
    rows = draw(st.lists(_SERVICE_ROW, min_size=0, max_size=30))
    seen: dict[str, Tuple[str, int]] = {}
    for row in rows:
        seen.setdefault(row[0], row)
    return list(seen.values())


@st.composite
def _machines_dataset(draw) -> List[Tuple[int, str, int]]:
    """Generate a list of distinct ``MAMAY`` rows."""
    rows = draw(st.lists(_MACHINE_ROW, min_size=0, max_size=30))
    seen: dict[int, Tuple[int, str, int]] = {}
    for row in rows:
        seen.setdefault(row[0], row)
    return list(seen.values())


@st.composite
def _deposit_log(draw) -> List[Tuple[int, int]]:
    """Generate raw deposit log rows as ``(makhachhang, amount)`` tuples.

    Multiple rows for the same customer are explicitly allowed because
    ``top_depositors`` aggregates amounts in Python before ranking.
    """
    return draw(
        st.lists(
            st.tuples(
                st.integers(min_value=1, max_value=20),
                st.integers(min_value=1, max_value=1_000_000),
            ),
            min_size=0,
            max_size=40,
        )
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _is_descending(values: Sequence[Any]) -> bool:
    """Return True iff every adjacent pair is non-increasing."""
    return all(a >= b for a, b in zip(values, values[1:]))


def _deposit_payload(amount: int) -> str:
    """Build a ``NHATKYHETHONG.NOIDUNG`` JSON payload carrying ``amount``."""
    return json.dumps(
        {
            "actor": {"type": "OPERATOR", "id": 1, "name": "Admin"},
            "details": {"amount": amount, "method": "cash"},
        }
    )


# ---------------------------------------------------------------------------
# Property: top_items (Req 11.1)
# ---------------------------------------------------------------------------


@settings(
    max_examples=150,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    dataset=_items_dataset(),
    rng=_date_range(),
    limit=_LIMIT_STRATEGY,
)
def test_top_items_shape_and_ordering(
    dataset: List[Tuple[int, str, int, int]],
    rng: Tuple[date, date],
    limit: int,
) -> None:
    """Property 23: ``top_items`` returns at most ``limit`` items sorted desc.

    Validates: Requirements 11.1.
    """
    frm, to = rng
    # Simulate the SQL ``ORDER BY TOTAL_QUANTITY DESC, MADICHVU ASC`` and
    # ``TOP (limit)`` clauses by sorting and trimming the dataset before it
    # ever reaches the engine.
    ordered = sorted(dataset, key=lambda r: (-r[2], r[0]))[:limit]
    cursor = _FakeCursor(
        ("MADICHVU", "TENDICHVU", "TOTAL_QUANTITY", "TOTAL_REVENUE"),
        [(mid, name, qty, Decimal(rev)) for mid, name, qty, rev in ordered],
    )
    engine = _engine([cursor])

    result = _run(engine.top_items(frm, to, limit=limit))

    assert isinstance(result, list)
    assert all(isinstance(r, ItemStat) for r in result)
    assert len(result) <= limit
    assert _is_descending([r.total_quantity for r in result])

    # The engine is a thin pass-through over the cursor result so we also
    # check the values round-trip without being mutated.
    assert [r.madichvu for r in result] == [row[0] for row in ordered]
    assert [r.total_quantity for r in result] == [row[2] for row in ordered]


# ---------------------------------------------------------------------------
# Property: services_per_customer (Req 11.2)
# ---------------------------------------------------------------------------


@settings(
    max_examples=150,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    dataset=_services_dataset(),
    rng=_date_range(),
    makhachhang=st.integers(min_value=1, max_value=10_000),
)
def test_services_per_customer_shape_and_ordering(
    dataset: List[Tuple[str, int]],
    rng: Tuple[date, date],
    makhachhang: int,
) -> None:
    """Property 23: ``services_per_customer`` is sorted desc by quantity.

    The customer-scoped ranking has no explicit ``limit`` parameter; it is
    bounded by the number of distinct ``LOAIDICHVU`` categories in the
    dataset.  The shape constraint therefore reduces to "len(result) <=
    len(input)" with descending order on the metric.

    Validates: Requirements 11.2.
    """
    frm, to = rng
    ordered = sorted(dataset, key=lambda r: (-r[1], r[0]))
    cursor = _FakeCursor(
        ("LOAIDICHVU", "TOTAL_QUANTITY"),
        [(name, qty) for name, qty in ordered],
    )
    engine = _engine([cursor])

    result = _run(engine.services_per_customer(makhachhang, frm, to))

    assert isinstance(result, list)
    assert all(isinstance(r, ServiceStat) for r in result)
    assert len(result) <= len(dataset)
    assert _is_descending([r.total_quantity for r in result])
    assert [r.loaidichvu for r in result] == [row[0] for row in ordered]


# ---------------------------------------------------------------------------
# Property: top_machines (Req 11.4)
# ---------------------------------------------------------------------------


@settings(
    max_examples=150,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    dataset=_machines_dataset(),
    rng=_date_range(),
    limit=_LIMIT_STRATEGY,
)
def test_top_machines_shape_and_ordering(
    dataset: List[Tuple[int, str, int]],
    rng: Tuple[date, date],
    limit: int,
) -> None:
    """Property 23: ``top_machines`` returns at most ``limit`` rows desc by minutes.

    Validates: Requirements 11.4.
    """
    frm, to = rng
    ordered = sorted(dataset, key=lambda r: (-r[2], r[0]))[:limit]
    cursor = _FakeCursor(
        ("MAMAY", "TENMAY", "TOTAL_MINUTES"),
        [(mid, name, minutes) for mid, name, minutes in ordered],
    )
    engine = _engine([cursor])

    result = _run(engine.top_machines(frm, to, limit=limit))

    assert isinstance(result, list)
    assert all(isinstance(r, MachineStat) for r in result)
    assert len(result) <= limit
    assert _is_descending([r.total_minutes for r in result])
    assert [r.mamay for r in result] == [row[0] for row in ordered]


# ---------------------------------------------------------------------------
# Property: top_depositors (Req 11.6)
# ---------------------------------------------------------------------------


@settings(
    max_examples=150,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    log_rows=_deposit_log(),
    rng=_date_range(),
    limit=_LIMIT_STRATEGY,
)
def test_top_depositors_shape_and_ordering(
    log_rows: List[Tuple[int, int]],
    rng: Tuple[date, date],
    limit: int,
) -> None:
    """Property 23: ``top_depositors`` returns at most ``limit`` rows desc by amount.

    Unlike the other three top-N methods the ranking here is performed in
    Python by the engine itself.  Hypothesis therefore feeds the cursor
    raw, unsorted log rows; the engine's aggregation logic must still
    produce a result that satisfies the shape contract.

    Validates: Requirements 11.6.
    """
    frm, to = rng

    log_cursor = _FakeCursor(
        ("MADOITUONG", "NOIDUNG"),
        [(makh, _deposit_payload(amount)) for makh, amount in log_rows],
    )

    # Resolve the customer ids the engine will look up after aggregation.
    customer_ids = sorted({makh for makh, _ in log_rows})
    name_cursor = _FakeCursor(
        ("MAKHACHHANG", "HOTEN"),
        [(cid, f"Customer-{cid}") for cid in customer_ids],
    )

    cursors: List[_FakeCursor] = [log_cursor]
    if customer_ids:
        cursors.append(name_cursor)
    engine = _engine(cursors)

    result = _run(engine.top_depositors(frm, to, limit=limit))

    assert isinstance(result, list)
    assert all(isinstance(r, DepositStat) for r in result)
    assert len(result) <= limit

    # Entries are sorted in non-increasing order by total deposit amount.
    amounts = [r.total_amount for r in result]
    assert _is_descending(amounts)

    # No customer appears twice in the leaderboard - the engine aggregates
    # all log rows for the same MAKHACHHANG before ranking.
    seen = [r.makhachhang for r in result]
    assert len(seen) == len(set(seen))

    # Cross-check the aggregation against an independent Python reference.
    expected_totals: dict[int, Decimal] = {}
    for makh, amount in log_rows:
        expected_totals[makh] = expected_totals.get(makh, Decimal(0)) + Decimal(amount)
    expected_ranking = sorted(
        expected_totals.items(),
        key=lambda pair: (-pair[1], pair[0]),
    )[:limit]
    assert [(r.makhachhang, r.total_amount) for r in result] == expected_ranking
