"""Analytics engine (task 14.1).

Computes the six numeric analytics panels rendered by the dashboard's
``Analytics`` page plus an optional natural-language summary backed by the
OpenAI API.  Every aggregation query goes through
:func:`server.database.db.parameterized` and uses ``?`` placeholders so the
service layer never composes SQL via string formatting (Req 13.2).

Public API
----------
``top_items(frm, to, limit=10)``
    Top ``DICHVU`` items ranked by total quantity over an operator-selected
    date range, computed from ``CHITIETDONDICHVU`` joined with
    ``DONDICHVU`` (Req 11.1).

``services_per_customer(makhachhang, frm, to)``
    Service categories ranked by total quantity for a single customer over
    a date range (Req 11.2).

``session_starts_by_hour(frm, to)``
    Exactly 24 non-negative integers (one per hour-of-day bucket) whose
    sum equals the total number of ``PHIENCHOI`` rows whose
    ``THOIGIANBATDAU`` falls in the range (Req 11.3).

``top_machines(frm, to, limit=10)``
    Top ``MAYTRAM`` ranked by total session duration (Req 11.4).

``revenue_forecast(anchor)``
    Seven entries each equal to the simple moving average of the prior 30
    daily ``HOADON`` totals (Req 11.5).

``top_depositors(frm, to, limit=10)``
    Top customers by total deposit amount over a date range, derived from
    paid ``HOADON`` rows whose ``LOAIHOADON = 'NẠP TIỀN'`` (Req 11.6).

``ai_summary(snapshot)``
    Returns ``None`` when ``ai.summary.enabled`` is false or
    ``OPENAI_API_KEY`` is unset; otherwise asks the OpenAI API for a
    one-paragraph summary.  Every OpenAI error - including
    :class:`ImportError` from a missing optional dependency - is caught and
    converted to ``None`` so the dashboard renders the numeric panels
    regardless (Req 11.7, 11.8, 11.9).
"""
from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Callable, List, Mapping, Optional, Sequence

import pyodbc

from server.config import ServerConfig
from server.database.db import Database, DatabaseError, parameterized


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ItemStat:
    """Top-N entry returned by :meth:`AnalyticsEngine.top_items`."""

    madichvu: int
    tendichvu: str
    total_quantity: int
    total_revenue: Decimal


@dataclass(frozen=True)
class ServiceStat:
    """Per-customer ranked entry returned by ``services_per_customer``."""

    loaidichvu: str
    total_quantity: int


@dataclass(frozen=True)
class MachineStat:
    """Top-N entry returned by :meth:`AnalyticsEngine.top_machines`."""

    mamay: int
    tenmay: str
    total_minutes: int


@dataclass(frozen=True)
class DepositStat:
    """Top-N entry returned by :meth:`AnalyticsEngine.top_depositors`."""

    makhachhang: int
    hoten: str
    total_amount: Decimal


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


# Number of business days the SMA forecast looks back.  Required by Req 11.5.
SMA_WINDOW_DAYS = 30
# Number of forecast points returned by ``revenue_forecast``.  Req 11.5.
FORECAST_HORIZON_DAYS = 7
# Number of hour-of-day bins returned by ``session_starts_by_hour``.
HOUR_BINS = 24


def _to_datetime(value: date | datetime, *, end: bool = False) -> datetime:
    """Coerce a ``date`` or ``datetime`` into a ``datetime``.

    ``date`` instances are expanded to either ``00:00:00`` (start of day) or
    ``00:00:00`` of the following day (``end=True``) so range queries can
    use the half-open ``[from, to)`` convention enforced everywhere else
    in the codebase.
    """
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        if end:
            return datetime.combine(value + timedelta(days=1), time(0, 0))
        return datetime.combine(value, time(0, 0))
    raise TypeError(
        f"Expected date or datetime, got {type(value).__name__}"
    )


def _validate_range(frm: date | datetime, to: date | datetime) -> None:
    if not isinstance(frm, (date, datetime)):
        raise TypeError("frm must be a date or datetime")
    if not isinstance(to, (date, datetime)):
        raise TypeError("to must be a date or datetime")
    if _to_datetime(frm) > _to_datetime(to, end=True):
        raise ValueError("frm must be earlier than or equal to to")


def _validate_limit(limit: int) -> int:
    if not isinstance(limit, int) or limit <= 0:
        raise ValueError("limit must be a positive integer")
    return int(limit)


async def _fetch_rows(
    db: Database,
    sql: str,
    params: Sequence[Any] = (),
) -> List[dict[str, Any]]:
    """Execute ``sql`` and return every row as a dict keyed by column name."""

    bound_sql, args = parameterized(sql, *params)

    def _run(conn: pyodbc.Connection) -> List[dict[str, Any]]:
        cursor = conn.cursor()
        try:
            cursor.execute(bound_sql, args)
            columns = [c[0] for c in cursor.description]
            rows = cursor.fetchall()
            return [
                {col: row[idx] for idx, col in enumerate(columns)}
                for row in rows
            ]
        finally:
            cursor.close()

    async with db.acquire() as conn:
        try:
            return await asyncio.to_thread(_run, conn)
        except pyodbc.Error as exc:  # pragma: no cover - defensive only
            raise DatabaseError(str(exc)) from exc


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------


class AnalyticsEngine:
    """Aggregates analytics data and (optionally) calls OpenAI for a summary."""

    def __init__(
        self,
        db: Database,
        config: Optional[ServerConfig] = None,
        *,
        openai_client_factory: Optional[Callable[[str], Any]] = None,
        ai_model: str = "gpt-4o-mini",
        ai_timeout_seconds: float = 10.0,
    ) -> None:
        self._db = db
        self._config = config or ServerConfig()
        self._openai_client_factory = openai_client_factory
        self._ai_model = ai_model
        self._ai_timeout = float(ai_timeout_seconds)

    # ------------------------------------------------------------------
    # Numeric analytics
    # ------------------------------------------------------------------

    async def top_items(
        self,
        frm: date | datetime,
        to: date | datetime,
        limit: int = 10,
    ) -> List[ItemStat]:
        """Return the top ``limit`` ``DICHVU`` items by total quantity.

        Aggregates ``CHITIETDONDICHVU`` joined with ``DONDICHVU`` and
        ``DICHVU`` so each row carries the human-readable service name and
        the realised revenue across the date range.
        """

        _validate_range(frm, to)
        capped_limit = _validate_limit(limit)

        sql = (
            "SELECT TOP (?) "
            "ct.MADICHVU AS MADICHVU, "
            "MAX(dv.TENDICHVU) AS TENDICHVU, "
            "SUM(ct.SOLUONG) AS TOTAL_QUANTITY, "
            "SUM(ct.THANHTIEN) AS TOTAL_REVENUE "
            "FROM CHITIETDONDICHVU ct "
            "INNER JOIN DONDICHVU dd ON dd.MADONDICHVU = ct.MADONDICHVU "
            "INNER JOIN DICHVU dv ON dv.MADICHVU = ct.MADICHVU "
            "WHERE dd.THOIGIANGOI >= ? AND dd.THOIGIANGOI < ? "
            "GROUP BY ct.MADICHVU "
            "ORDER BY TOTAL_QUANTITY DESC, ct.MADICHVU ASC"
        )
        rows = await _fetch_rows(
            self._db,
            sql,
            (
                capped_limit,
                _to_datetime(frm),
                _to_datetime(to, end=True),
            ),
        )
        return [
            ItemStat(
                madichvu=int(row["MADICHVU"]),
                tendichvu=str(row["TENDICHVU"] or ""),
                total_quantity=int(row["TOTAL_QUANTITY"] or 0),
                total_revenue=Decimal(row["TOTAL_REVENUE"] or 0),
            )
            for row in rows
        ]

    async def services_per_customer(
        self,
        makhachhang: int,
        frm: date | datetime,
        to: date | datetime,
    ) -> List[ServiceStat]:
        """Return the customer's service categories ranked by quantity."""

        if not isinstance(makhachhang, int) or makhachhang <= 0:
            raise ValueError("makhachhang must be a positive integer")
        _validate_range(frm, to)

        sql = (
            "SELECT dv.LOAIDICHVU AS LOAIDICHVU, "
            "SUM(ct.SOLUONG) AS TOTAL_QUANTITY "
            "FROM CHITIETDONDICHVU ct "
            "INNER JOIN DONDICHVU dd ON dd.MADONDICHVU = ct.MADONDICHVU "
            "INNER JOIN DICHVU dv ON dv.MADICHVU = ct.MADICHVU "
            "WHERE dd.MAKHACHHANG = ? "
            "AND dd.THOIGIANGOI >= ? AND dd.THOIGIANGOI < ? "
            "GROUP BY dv.LOAIDICHVU "
            "ORDER BY TOTAL_QUANTITY DESC, dv.LOAIDICHVU ASC"
        )
        rows = await _fetch_rows(
            self._db,
            sql,
            (
                int(makhachhang),
                _to_datetime(frm),
                _to_datetime(to, end=True),
            ),
        )
        return [
            ServiceStat(
                loaidichvu=str(row["LOAIDICHVU"] or ""),
                total_quantity=int(row["TOTAL_QUANTITY"] or 0),
            )
            for row in rows
        ]

    async def session_starts_by_hour(
        self,
        frm: date | datetime,
        to: date | datetime,
    ) -> List[int]:
        """Return exactly 24 non-negative session-start counts.

        The output index ``h`` holds the count of ``PHIENCHOI`` rows whose
        ``THOIGIANBATDAU`` hour-of-day equals ``h`` and whose start
        timestamp falls within ``[frm, to)``.  Empty hours are zero, never
        absent, so the returned list always has length 24 and its sum
        equals the total number of session starts in the range.
        """

        _validate_range(frm, to)

        sql = (
            "SELECT DATEPART(HOUR, THOIGIANBATDAU) AS HOUR_BUCKET, "
            "COUNT(*) AS TOTAL "
            "FROM PHIENCHOI "
            "WHERE THOIGIANBATDAU >= ? AND THOIGIANBATDAU < ? "
            "GROUP BY DATEPART(HOUR, THOIGIANBATDAU) "
            "ORDER BY HOUR_BUCKET ASC"
        )
        rows = await _fetch_rows(
            self._db,
            sql,
            (
                _to_datetime(frm),
                _to_datetime(to, end=True),
            ),
        )
        buckets = [0] * HOUR_BINS
        for row in rows:
            hour = int(row["HOUR_BUCKET"] or 0)
            count = int(row["TOTAL"] or 0)
            if 0 <= hour < HOUR_BINS and count >= 0:
                buckets[hour] = count
        return buckets

    async def top_machines(
        self,
        frm: date | datetime,
        to: date | datetime,
        limit: int = 10,
    ) -> List[MachineStat]:
        """Return the top ``limit`` machines by total session duration."""

        _validate_range(frm, to)
        capped_limit = _validate_limit(limit)

        sql = (
            "SELECT TOP (?) "
            "p.MAMAY AS MAMAY, "
            "MAX(m.TENMAY) AS TENMAY, "
            "SUM(p.TONGTHOIGIANPHUT) AS TOTAL_MINUTES "
            "FROM PHIENCHOI p "
            "INNER JOIN MAYTRAM m ON m.MAMAY = p.MAMAY "
            "WHERE p.THOIGIANBATDAU >= ? AND p.THOIGIANBATDAU < ? "
            "GROUP BY p.MAMAY "
            "ORDER BY TOTAL_MINUTES DESC, p.MAMAY ASC"
        )
        rows = await _fetch_rows(
            self._db,
            sql,
            (
                capped_limit,
                _to_datetime(frm),
                _to_datetime(to, end=True),
            ),
        )
        return [
            MachineStat(
                mamay=int(row["MAMAY"]),
                tenmay=str(row["TENMAY"] or ""),
                total_minutes=int(row["TOTAL_MINUTES"] or 0),
            )
            for row in rows
        ]

    async def revenue_forecast(
        self,
        anchor: date | datetime,
    ) -> List[Decimal]:
        """Return seven entries each equal to the SMA of the prior 30 days.

        The window covers ``[anchor - 30 days, anchor)``.  Days with no
        ``HOADON`` rows contribute zero so the divisor is always
        :data:`SMA_WINDOW_DAYS` regardless of how many calendar days
        actually contain invoices.  All seven returned values are equal -
        a simple moving average is by definition a constant projection -
        which lets the dashboard render a flat seven-day forecast line
        next to the daily revenue chart.
        """

        if not isinstance(anchor, (date, datetime)):
            raise TypeError("anchor must be a date or datetime")

        anchor_dt = _to_datetime(anchor)
        window_start = anchor_dt - timedelta(days=SMA_WINDOW_DAYS)

        sql = (
            "WITH InvoiceRevenue AS ("
            "SELECT h.MAHOADON, h.TONGTHANHTOAN, "
            "COUNT(cth.MACHITIETHOADON) AS DETAIL_COUNT, "
            "ISNULL(SUM(CASE WHEN cth.LOAIMUC IN (N'TIỀN GIỜ', N'DỊCH VỤ', N'NẠP TIỀN') THEN cth.THANHTIEN ELSE 0 END), 0) AS DETAIL_POSITIVE, "
            "ISNULL(SUM(CASE WHEN cth.LOAIMUC = N'GIẢM GIÁ' THEN cth.THANHTIEN ELSE 0 END), 0) AS DETAIL_DISCOUNT "
            "FROM HOADON h "
            "LEFT JOIN CHITIETHOADON cth ON cth.MAHOADON = h.MAHOADON "
            "WHERE h.NGAYLAP >= ? AND h.NGAYLAP < ? "
            "AND h.TRANGTHAI = N'ĐÃ THANH TOÁN' "
            "AND h.LOAIHOADON IN (N'MUA DỊCH VỤ', N'NẠP TIỀN') "
            "GROUP BY h.MAHOADON, h.TONGTHANHTOAN"
            ") "
            "SELECT COALESCE(SUM(CASE WHEN DETAIL_COUNT > 0 THEN DETAIL_POSITIVE - DETAIL_DISCOUNT ELSE TONGTHANHTOAN END), 0) AS WINDOW_TOTAL "
            "FROM InvoiceRevenue"
        )
        rows = await _fetch_rows(
            self._db,
            sql,
            (window_start, anchor_dt),
        )
        total = Decimal(0)
        if rows:
            raw = rows[0].get("WINDOW_TOTAL")
            if raw is not None:
                total = Decimal(raw)

        sma = (total / Decimal(SMA_WINDOW_DAYS)).quantize(Decimal("0.01"))
        return [sma for _ in range(FORECAST_HORIZON_DAYS)]

    async def top_depositors(
        self,
        frm: date | datetime,
        to: date | datetime,
        limit: int = 10,
    ) -> List[DepositStat]:
        """Return the top ``limit`` customers by paid recharge invoices."""

        _validate_range(frm, to)
        capped_limit = _validate_limit(limit)

        sql = (
            "SELECT TOP (?) "
            "h.MAKHACHHANG AS MAKHACHHANG, "
            "MAX(k.HOTEN) AS HOTEN, "
            "SUM(CASE "
            "    WHEN cth.MACHITIETHOADON IS NOT NULL THEN "
            "        CASE WHEN cth.LOAIMUC = N'NẠP TIỀN' THEN cth.THANHTIEN ELSE 0 END "
            "    ELSE h.TONGTHANHTOAN "
            "END) AS TOTAL_AMOUNT "
            "FROM HOADON h "
            "LEFT JOIN KHACHHANG k ON k.MAKHACHHANG = h.MAKHACHHANG "
            "LEFT JOIN CHITIETHOADON cth ON cth.MAHOADON = h.MAHOADON "
            "WHERE h.LOAIHOADON = N'NẠP TIỀN' "
            "AND h.TRANGTHAI = N'ĐÃ THANH TOÁN' "
            "AND h.NGAYLAP >= ? AND h.NGAYLAP < ? "
            "GROUP BY h.MAKHACHHANG "
            "ORDER BY TOTAL_AMOUNT DESC, h.MAKHACHHANG ASC"
        )
        rows = await _fetch_rows(
            self._db,
            sql,
            (
                capped_limit,
                _to_datetime(frm),
                _to_datetime(to, end=True),
            ),
        )

        return [
            DepositStat(
                makhachhang=int(row["MAKHACHHANG"]),
                hoten=str(row.get("HOTEN") or ""),
                total_amount=Decimal(row.get("TOTAL_AMOUNT") or 0),
            )
            for row in rows
            if row.get("MAKHACHHANG") is not None
        ]

    # ------------------------------------------------------------------
    # AI summary
    # ------------------------------------------------------------------

    async def ai_summary(self, snapshot: Mapping[str, Any]) -> Optional[str]:
        """Return a one-paragraph natural-language summary or ``None``.

        ``None`` is returned when:

        * ``ai.summary.enabled`` is false (Req 11.7);
        * ``OPENAI_API_KEY`` is empty (Req 11.8);
        * the optional ``openai`` package cannot be imported;
        * any exception is raised while contacting OpenAI (Req 11.9).
        """

        if not self._config.ai_summary_enabled:
            return None
        api_key = (self._config.openai_api_key or "").strip()
        if not api_key:
            return None
        if snapshot is None:
            return None

        try:
            client = self._build_openai_client(api_key)
        except Exception:  # noqa: BLE001 - per Req 11.9 every failure → None
            logger.exception("Failed to construct OpenAI client; skipping summary")
            return None

        try:
            payload = json.dumps(
                _coerce_json_safe(snapshot),
                ensure_ascii=False,
                sort_keys=True,
                default=str,
            )
        except (TypeError, ValueError):
            logger.exception("snapshot is not JSON serialisable; skipping summary")
            return None

        prompt = (
            "You are an analyst for a gaming cafe. Write exactly one short "
            "paragraph (no bullet points, no headings) summarising the "
            "current dashboard metrics in plain language. Highlight any "
            "anomalies or notable trends. Metrics JSON follows.\n\n"
            f"{payload}"
        )

        try:
            text = await asyncio.wait_for(
                self._call_openai(client, prompt),
                timeout=self._ai_timeout,
            )
        except Exception:  # noqa: BLE001 - per Req 11.9 every failure → None
            logger.exception("OpenAI call failed; falling back to None")
            return None

        if text is None:
            return None
        text = str(text).strip()
        return text or None

    # ------------------------------------------------------------------
    # OpenAI integration helpers (kept private so they can be replaced in
    # tests by injecting ``openai_client_factory``).
    # ------------------------------------------------------------------

    def _build_openai_client(self, api_key: str) -> Any:
        if self._openai_client_factory is not None:
            return self._openai_client_factory(api_key)
        # ImportError raised here is converted to ``None`` by the caller.
        from openai import OpenAI  # type: ignore[import-not-found]

        return OpenAI(api_key=api_key)

    async def _call_openai(self, client: Any, prompt: str) -> Optional[str]:
        """Invoke the OpenAI chat completions endpoint.

        The call is dispatched through ``asyncio.to_thread`` so the engine
        works with the synchronous ``openai`` SDK.  Any client that
        implements ``chat.completions.create`` (sync or async) is
        supported; an async ``create`` is awaited directly.
        """

        def _invoke_sync() -> Any:
            chat = getattr(client, "chat", None)
            completions = getattr(chat, "completions", None) if chat else None
            if completions is None or not hasattr(completions, "create"):
                raise RuntimeError("OpenAI client missing chat.completions.create")
            return completions.create(
                model=self._ai_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=300,
            )

        result = await asyncio.to_thread(_invoke_sync)
        if asyncio.iscoroutine(result):
            result = await result

        # Tolerate both the official SDK shape (objects) and dict-shaped
        # responses returned by stubs/tests.
        choices = _attr(result, "choices") or []
        if not choices:
            return None
        first = choices[0]
        message = _attr(first, "message")
        if message is None:
            text = _attr(first, "text")
            return None if text is None else str(text)
        content = _attr(message, "content")
        return None if content is None else str(content)


# ---------------------------------------------------------------------------
# Free helpers
# ---------------------------------------------------------------------------


def _attr(obj: Any, name: str) -> Any:
    """Return ``obj.name`` for objects or ``obj[name]`` for mappings."""
    if obj is None:
        return None
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def _extract_deposit_amount(raw_noidung: Any) -> Optional[Decimal]:
    """Return ``details.amount`` from a NHATKYHETHONG payload as ``Decimal``.

    Returns ``None`` for malformed payloads so a single bad row cannot
    knock out the whole top-depositors leaderboard.
    """
    if raw_noidung is None:
        return None
    text = str(raw_noidung)
    try:
        payload = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(payload, Mapping):
        return None
    details = payload.get("details")
    if not isinstance(details, Mapping):
        return None
    amount = details.get("amount")
    if amount is None:
        return None
    try:
        return Decimal(str(amount))
    except (TypeError, ValueError, ArithmeticError):
        return None


def _coerce_json_safe(value: Any) -> Any:
    """Best-effort conversion of analytics dataclasses into JSON primitives."""
    if isinstance(value, Mapping):
        return {str(k): _coerce_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_coerce_json_safe(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if hasattr(value, "__dict__") and not isinstance(value, type):
        # Dataclasses have ``__dict__`` populated by the generated init.
        return {
            str(k): _coerce_json_safe(v)
            for k, v in vars(value).items()
            if not k.startswith("_")
        }
    return value


__all__ = [
    "AnalyticsEngine",
    "DepositStat",
    "FORECAST_HORIZON_DAYS",
    "HOUR_BINS",
    "ItemStat",
    "MachineStat",
    "ServiceStat",
    "SMA_WINDOW_DAYS",
]
