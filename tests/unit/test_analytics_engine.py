"""Unit tests for :class:`server.app.services.analytics_engine.AnalyticsEngine`.

Covers the seven public methods from task 14.1:

* ``top_items`` - ranked DICHVU usage from CHITIETDONDICHVU + DONDICHVU.
* ``services_per_customer`` - per-customer service category ranking.
* ``session_starts_by_hour`` - exactly 24 non-negative integers summing to
  the total session-start count in range.
* ``top_machines`` - ranked MAYTRAM usage by total session duration.
* ``revenue_forecast`` - 7-entry SMA-30 projection from HOADON.
* ``top_depositors`` - top customers by deposit amount derived from
  NHATKYHETHONG entries.
* ``ai_summary`` - returns ``None`` when AI is disabled or the OpenAI
  call fails for any reason; returns a one-paragraph string otherwise.

The tests use the same ``FakeCursor`` / ``FakeConnection`` technique used
by ``tests/unit/test_async_repositories.py`` so that the SQL emitted by the
engine is asserted to use ``?`` parameter binding without spinning up a
real SQL Server.

Requirements: 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7, 11.8, 11.9.
"""
from __future__ import annotations

import asyncio
import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any, List, Sequence, Tuple

import pytest

from server.app.services.analytics_engine import (
    AnalyticsEngine,
    DepositStat,
    FORECAST_HORIZON_DAYS,
    HOUR_BINS,
    ItemStat,
    MachineStat,
    ServiceStat,
    SMA_WINDOW_DAYS,
)
from server.config import ServerConfig
from server.database.db import Database


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Test doubles - mirror the FakeCursor / FakeConnection used elsewhere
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
        # Re-set description in case the test set columns after construction.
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


def _disabled_config() -> ServerConfig:
    """A ServerConfig that has AI summary disabled and no API key."""
    return ServerConfig(
        db_dsn="",
        rt_host="0.0.0.0",
        rt_port=9999,
        openai_api_key="",
        ai_summary_enabled=False,
    )


def _enabled_config(api_key: str = "sk-test-key") -> ServerConfig:
    return ServerConfig(
        db_dsn="",
        rt_host="0.0.0.0",
        rt_port=9999,
        openai_api_key=api_key,
        ai_summary_enabled=True,
    )


def _engine(
    cursors: Sequence[_FakeCursor],
    *,
    config: ServerConfig | None = None,
    openai_client_factory=None,
) -> Tuple[AnalyticsEngine, _FakeConnection]:
    conn = _FakeConnection(cursors)
    return (
        AnalyticsEngine(
            _make_db(conn),
            config or _disabled_config(),
            openai_client_factory=openai_client_factory,
        ),
        conn,
    )


# ---------------------------------------------------------------------------
# top_items
# ---------------------------------------------------------------------------


class TestTopItems:
    _COLS = ("MADICHVU", "TENDICHVU", "TOTAL_QUANTITY", "TOTAL_REVENUE")

    def test_returns_ranked_items_with_parameterized_sql(self) -> None:
        cursor = _FakeCursor(
            self._COLS,
            [
                (1, "Mì gói", 50, Decimal("250000")),
                (2, "Coca", 30, Decimal("180000")),
            ],
        )
        engine, _conn = _engine([cursor])

        result = _run(engine.top_items(date(2026, 1, 1), date(2026, 1, 31), limit=5))

        sql, params = cursor.executions[0]
        assert "?" in sql and "%s" not in sql and "{" not in sql
        # ``TOP (?)`` then range start, then range end.
        assert params[0] == 5
        assert params[1] == datetime(2026, 1, 1, 0, 0)
        assert params[2] == datetime(2026, 2, 1, 0, 0)
        assert "GROUP BY ct.MADICHVU" in sql
        assert "ORDER BY TOTAL_QUANTITY DESC" in sql
        assert result == [
            ItemStat(
                madichvu=1,
                tendichvu="Mì gói",
                total_quantity=50,
                total_revenue=Decimal("250000"),
            ),
            ItemStat(
                madichvu=2,
                tendichvu="Coca",
                total_quantity=30,
                total_revenue=Decimal("180000"),
            ),
        ]

    def test_default_limit_is_ten(self) -> None:
        cursor = _FakeCursor(self._COLS, [])
        engine, _ = _engine([cursor])
        _run(engine.top_items(date(2026, 1, 1), date(2026, 1, 31)))
        _, params = cursor.executions[0]
        assert params[0] == 10

    def test_empty_result_returns_empty_list(self) -> None:
        cursor = _FakeCursor(self._COLS, [])
        engine, _ = _engine([cursor])
        assert _run(engine.top_items(date(2026, 1, 1), date(2026, 1, 31))) == []

    def test_invalid_range_rejected(self) -> None:
        engine, _ = _engine([])
        with pytest.raises(ValueError):
            _run(engine.top_items(date(2026, 2, 1), date(2026, 1, 1)))

    def test_invalid_limit_rejected(self) -> None:
        engine, _ = _engine([])
        with pytest.raises(ValueError):
            _run(engine.top_items(date(2026, 1, 1), date(2026, 1, 31), limit=0))


# ---------------------------------------------------------------------------
# services_per_customer
# ---------------------------------------------------------------------------


class TestServicesPerCustomer:
    _COLS = ("LOAIDICHVU", "TOTAL_QUANTITY")

    def test_groups_by_loaidichvu_and_orders_by_quantity(self) -> None:
        cursor = _FakeCursor(
            self._COLS,
            [("ĐỒ ĂN", 12), ("NƯỚC NGỌT", 5)],
        )
        engine, _ = _engine([cursor])

        result = _run(
            engine.services_per_customer(
                42, date(2026, 1, 1), date(2026, 1, 31)
            )
        )

        sql, params = cursor.executions[0]
        assert "WHERE dd.MAKHACHHANG = ?" in sql
        assert "GROUP BY dv.LOAIDICHVU" in sql
        assert "ORDER BY TOTAL_QUANTITY DESC" in sql
        assert params[0] == 42
        assert params[1] == datetime(2026, 1, 1, 0, 0)
        assert params[2] == datetime(2026, 2, 1, 0, 0)
        assert result == [
            ServiceStat(loaidichvu="ĐỒ ĂN", total_quantity=12),
            ServiceStat(loaidichvu="NƯỚC NGỌT", total_quantity=5),
        ]

    @pytest.mark.parametrize("makh", [0, -1, None])
    def test_invalid_customer_rejected(self, makh) -> None:
        engine, _ = _engine([])
        with pytest.raises(ValueError):
            _run(
                engine.services_per_customer(
                    makh,  # type: ignore[arg-type]
                    date(2026, 1, 1),
                    date(2026, 1, 31),
                )
            )


# ---------------------------------------------------------------------------
# session_starts_by_hour
# ---------------------------------------------------------------------------


class TestSessionStartsByHour:
    _COLS = ("HOUR_BUCKET", "TOTAL")

    def test_returns_24_buckets_with_zeros_for_empty_hours(self) -> None:
        # Only hours 7, 12 and 22 contain sessions.
        cursor = _FakeCursor(
            self._COLS,
            [(7, 3), (12, 8), (22, 1)],
        )
        engine, _ = _engine([cursor])

        result = _run(
            engine.session_starts_by_hour(date(2026, 1, 1), date(2026, 1, 8))
        )

        assert len(result) == HOUR_BINS == 24
        assert all(value >= 0 for value in result)
        assert sum(result) == 12  # exactly the number of session-start rows
        assert result[7] == 3
        assert result[12] == 8
        assert result[22] == 1
        # Every other bucket is zero.
        for idx, value in enumerate(result):
            if idx not in {7, 12, 22}:
                assert value == 0

    def test_empty_range_returns_24_zeros(self) -> None:
        cursor = _FakeCursor(self._COLS, [])
        engine, _ = _engine([cursor])
        result = _run(
            engine.session_starts_by_hour(date(2026, 1, 1), date(2026, 1, 1))
        )
        assert result == [0] * 24

    def test_uses_parameterized_range(self) -> None:
        cursor = _FakeCursor(self._COLS, [])
        engine, _ = _engine([cursor])
        _run(engine.session_starts_by_hour(date(2026, 1, 1), date(2026, 1, 31)))
        sql, params = cursor.executions[0]
        assert "DATEPART(HOUR, THOIGIANBATDAU)" in sql
        assert params == (
            datetime(2026, 1, 1, 0, 0),
            datetime(2026, 2, 1, 0, 0),
        )

    def test_out_of_range_buckets_are_ignored(self) -> None:
        # A misconfigured DATEPART (24, 25) value must not corrupt the
        # output; the engine clamps to ``[0, 24)`` defensively.
        cursor = _FakeCursor(self._COLS, [(24, 5), (-1, 7), (3, 2)])
        engine, _ = _engine([cursor])
        result = _run(
            engine.session_starts_by_hour(date(2026, 1, 1), date(2026, 1, 8))
        )
        assert result[3] == 2
        assert sum(result) == 2


# ---------------------------------------------------------------------------
# top_machines
# ---------------------------------------------------------------------------


class TestTopMachines:
    _COLS = ("MAMAY", "TENMAY", "TOTAL_MINUTES")

    def test_returns_machines_ordered_by_total_minutes(self) -> None:
        cursor = _FakeCursor(
            self._COLS,
            [(3, "PC-03", 1200), (1, "PC-01", 800)],
        )
        engine, _ = _engine([cursor])

        result = _run(
            engine.top_machines(date(2026, 1, 1), date(2026, 1, 31), limit=2)
        )

        sql, params = cursor.executions[0]
        assert "TOP (?)" in sql
        assert params[0] == 2
        assert "GROUP BY p.MAMAY" in sql
        assert "ORDER BY TOTAL_MINUTES DESC" in sql
        assert result == [
            MachineStat(mamay=3, tenmay="PC-03", total_minutes=1200),
            MachineStat(mamay=1, tenmay="PC-01", total_minutes=800),
        ]

    def test_default_limit_is_ten(self) -> None:
        cursor = _FakeCursor(self._COLS, [])
        engine, _ = _engine([cursor])
        _run(engine.top_machines(date(2026, 1, 1), date(2026, 1, 31)))
        _, params = cursor.executions[0]
        assert params[0] == 10


# ---------------------------------------------------------------------------
# revenue_forecast
# ---------------------------------------------------------------------------


class TestRevenueForecast:
    _COLS = ("WINDOW_TOTAL",)

    def test_returns_seven_equal_sma_entries(self) -> None:
        # 30-day total = 60 000 -> SMA = 2 000 -> repeated 7 times.
        cursor = _FakeCursor(self._COLS, [(Decimal("60000"),)])
        engine, _ = _engine([cursor])

        result = _run(engine.revenue_forecast(date(2026, 2, 1)))

        assert len(result) == FORECAST_HORIZON_DAYS == 7
        assert all(value == Decimal("2000.00") for value in result)

    def test_window_is_thirty_days_ending_at_anchor(self) -> None:
        cursor = _FakeCursor(self._COLS, [(Decimal("0"),)])
        engine, _ = _engine([cursor])
        _run(engine.revenue_forecast(date(2026, 2, 1)))
        sql, params = cursor.executions[0]
        assert "FROM HOADON" in sql
        # ``[anchor - 30d, anchor)`` -> 2026-01-02 00:00 to 2026-02-01 00:00.
        assert params[0] == datetime(2026, 1, 2, 0, 0)
        assert params[1] == datetime(2026, 2, 1, 0, 0)

    def test_uses_zero_when_window_total_is_null(self) -> None:
        cursor = _FakeCursor(self._COLS, [(None,)])
        engine, _ = _engine([cursor])
        result = _run(engine.revenue_forecast(date(2026, 2, 1)))
        assert result == [Decimal("0.00")] * FORECAST_HORIZON_DAYS

    def test_each_entry_equals_total_divided_by_thirty(self) -> None:
        # Use a non-round total to ensure the engine actually divides.
        cursor = _FakeCursor(self._COLS, [(Decimal("123456.78"),)])
        engine, _ = _engine([cursor])
        result = _run(engine.revenue_forecast(date(2026, 2, 1)))
        expected = (Decimal("123456.78") / Decimal(SMA_WINDOW_DAYS)).quantize(
            Decimal("0.01")
        )
        assert all(v == expected for v in result)

    def test_invalid_anchor_rejected(self) -> None:
        engine, _ = _engine([])
        with pytest.raises(TypeError):
            _run(engine.revenue_forecast("2026-02-01"))  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# top_depositors
# ---------------------------------------------------------------------------


class TestTopDepositors:
    _LOG_COLS = ("MADOITUONG", "NOIDUNG")
    _NAME_COLS = ("MAKHACHHANG", "HOTEN")

    @staticmethod
    def _payload(amount: Any) -> str:
        return json.dumps(
            {
                "actor": {"type": "OPERATOR", "id": 1, "name": "Admin"},
                "details": {"amount": amount, "method": "cash"},
            }
        )

    def test_aggregates_amounts_across_log_rows(self) -> None:
        log_cursor = _FakeCursor(
            self._LOG_COLS,
            [
                (1, self._payload(50000)),
                (2, self._payload(30000)),
                (1, self._payload(20000)),
            ],
        )
        name_cursor = _FakeCursor(
            self._NAME_COLS,
            [(1, "Nguyen Van A"), (2, "Tran Thi B")],
        )
        engine, _ = _engine([log_cursor, name_cursor])

        result = _run(
            engine.top_depositors(date(2026, 1, 1), date(2026, 1, 31), limit=5)
        )

        # First query reads the log; second resolves names.
        log_sql, log_params = log_cursor.executions[0]
        assert "FROM NHATKYHETHONG" in log_sql
        assert log_params[0] == "DEPOSIT"
        assert log_params[1] == "KHACHHANG"

        name_sql, name_params = name_cursor.executions[0]
        assert "FROM KHACHHANG" in name_sql
        assert "MAKHACHHANG IN (?,?)" in name_sql
        assert sorted(name_params) == [1, 2]

        # MAKHACHHANG=1 contributed 50 000 + 20 000 = 70 000 (top spot).
        assert result == [
            DepositStat(
                makhachhang=1,
                hoten="Nguyen Van A",
                total_amount=Decimal("70000"),
            ),
            DepositStat(
                makhachhang=2,
                hoten="Tran Thi B",
                total_amount=Decimal("30000"),
            ),
        ]

    def test_skips_rows_without_amount(self) -> None:
        log_cursor = _FakeCursor(
            self._LOG_COLS,
            [
                (1, self._payload(10000)),
                (2, json.dumps({"actor": {}})),  # no details/amount
                (3, "not-json"),
                (None, self._payload(99999)),  # missing customer id
            ],
        )
        name_cursor = _FakeCursor(self._NAME_COLS, [(1, "X")])
        engine, _ = _engine([log_cursor, name_cursor])
        result = _run(engine.top_depositors(date(2026, 1, 1), date(2026, 1, 31)))
        assert [row.makhachhang for row in result] == [1]
        assert result[0].total_amount == Decimal("10000")

    def test_no_deposits_returns_empty_list_without_name_query(self) -> None:
        log_cursor = _FakeCursor(self._LOG_COLS, [])
        engine, _ = _engine([log_cursor])
        # Only one cursor scripted - if the engine tried a second query
        # ``_FakeConnection.cursor`` would raise.
        assert _run(engine.top_depositors(date(2026, 1, 1), date(2026, 1, 31))) == []

    def test_limit_truncates_after_aggregation(self) -> None:
        log_cursor = _FakeCursor(
            self._LOG_COLS,
            [
                (1, self._payload(100)),
                (2, self._payload(200)),
                (3, self._payload(300)),
            ],
        )
        name_cursor = _FakeCursor(
            self._NAME_COLS,
            [(1, "A"), (2, "B"), (3, "C")],
        )
        engine, _ = _engine([log_cursor, name_cursor])
        result = _run(
            engine.top_depositors(date(2026, 1, 1), date(2026, 1, 31), limit=2)
        )
        assert [row.makhachhang for row in result] == [3, 2]


# ---------------------------------------------------------------------------
# ai_summary
# ---------------------------------------------------------------------------


class _FakeMessage:
    def __init__(self, content: str) -> None:
        self.content = content


class _FakeChoice:
    def __init__(self, content: str) -> None:
        self.message = _FakeMessage(content)


class _FakeResponse:
    def __init__(self, content: str) -> None:
        self.choices = [_FakeChoice(content)]


class _FakeChatCompletions:
    def __init__(self, response: Any = None, exc: BaseException | None = None) -> None:
        self._response = response
        self._exc = exc
        self.calls: List[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self._exc is not None:
            raise self._exc
        return self._response


class _FakeChat:
    def __init__(self, completions: _FakeChatCompletions) -> None:
        self.completions = completions


class _FakeOpenAIClient:
    def __init__(self, completions: _FakeChatCompletions) -> None:
        self.chat = _FakeChat(completions)


class TestAiSummary:
    def test_returns_none_when_disabled(self) -> None:
        engine, _ = _engine([], config=_disabled_config())
        assert _run(engine.ai_summary({"top_items": []})) is None

    def test_returns_none_when_api_key_empty(self) -> None:
        config = ServerConfig(
            db_dsn="",
            rt_host="0",
            rt_port=1,
            openai_api_key="",
            ai_summary_enabled=True,
        )
        engine, _ = _engine([], config=config)
        assert _run(engine.ai_summary({"top_items": []})) is None

    def test_returns_paragraph_on_success(self) -> None:
        completions = _FakeChatCompletions(
            response=_FakeResponse(
                "Revenue trended upward this week with PC-03 leading utilisation."
            )
        )
        engine, _ = _engine(
            [],
            config=_enabled_config(),
            openai_client_factory=lambda key: _FakeOpenAIClient(completions),
        )
        result = _run(engine.ai_summary({"top_machines": [{"mamay": 3}]}))
        assert result is not None
        assert "PC-03" in result
        assert completions.calls and completions.calls[0]["model"]
        # Snapshot is forwarded as JSON inside the prompt.
        prompt = completions.calls[0]["messages"][0]["content"]
        assert "top_machines" in prompt

    def test_returns_none_when_factory_raises_import_error(self) -> None:
        def factory(_key: str):
            raise ImportError("openai package not installed")

        engine, _ = _engine(
            [],
            config=_enabled_config(),
            openai_client_factory=factory,
        )
        assert _run(engine.ai_summary({"k": "v"})) is None

    def test_returns_none_when_openai_call_raises(self) -> None:
        completions = _FakeChatCompletions(exc=RuntimeError("rate limit"))
        engine, _ = _engine(
            [],
            config=_enabled_config(),
            openai_client_factory=lambda key: _FakeOpenAIClient(completions),
        )
        assert _run(engine.ai_summary({"k": "v"})) is None

    def test_returns_none_when_response_has_no_choices(self) -> None:
        completions = _FakeChatCompletions(response=_FakeResponse(""))
        # Empty content -> stripped to empty string -> None.
        engine, _ = _engine(
            [],
            config=_enabled_config(),
            openai_client_factory=lambda key: _FakeOpenAIClient(completions),
        )
        assert _run(engine.ai_summary({"k": "v"})) is None

    def test_supports_dict_shaped_response(self) -> None:
        # OpenAI Python SDK can sometimes return dict-like responses; the
        # engine should accept both via ``_attr``.
        response = {
            "choices": [{"message": {"content": "Quiet day overall."}}]
        }
        completions = _FakeChatCompletions(response=response)
        engine, _ = _engine(
            [],
            config=_enabled_config(),
            openai_client_factory=lambda key: _FakeOpenAIClient(completions),
        )
        assert _run(engine.ai_summary({"k": "v"})) == "Quiet day overall."

    def test_returns_none_when_snapshot_is_none(self) -> None:
        engine, _ = _engine([], config=_enabled_config())
        # Even with AI enabled, a None snapshot short-circuits to None
        # without contacting OpenAI.
        assert _run(engine.ai_summary(None)) is None  # type: ignore[arg-type]
