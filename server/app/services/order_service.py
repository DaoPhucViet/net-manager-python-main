"""Service order service (task 8.7).

Persists food/drink orders submitted by ``Client_App`` over the
``/client`` namespace. The service is deliberately kept thin: it
validates input, looks up the unit price for each ``DICHVU`` row, and
inserts exactly one ``DONDICHVU`` row plus one ``CHITIETDONDICHVU`` row
per input tuple. Higher-level concerns (Socket.IO dispatch, deposit
checks, stock tracking) live in the namespace handlers and the existing
:class:`ServiceOrderService` helper.

Requirements
------------
* 7.6 - the ``Customer`` may submit a list of ``(MADICHVU, SOLUONG)``
  tuples; the service persists ``DONDICHVU`` plus ``CHITIETDONDICHVU``
  rows and returns the ``madondichvu``.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Iterable, List, Literal, Mapping, Optional, Sequence

from ..repositories.chitietdondichvu_repo import ChitietdondichvuRepo
from ..repositories.dichvu_repo import Dichvu, DichvuRepo
from ..repositories.dondichvu_repo import DondichvuRepo
from ..repositories.phienchoi_repo import PhienchoiRepo
from .log_service import LogService


# Allowed ``DONDICHVU.TRANGTHAI`` values per the existing schema and the
# Vietnamese workflow used by the legacy ``ServiceOrderService``.
OrderStatus = Literal["ĐÃ GỌI", "ĐÃ GIAO", "ĐÃ THANH TOÁN", "ĐÃ HỦY"]
_ALLOWED_STATUSES: frozenset[str] = frozenset(
    {"ĐÃ GỌI", "ĐÃ GIAO", "ĐÃ THANH TOÁN", "ĐÃ HỦY"}
)


@dataclass(frozen=True)
class OrderItem:
    """One ``(MADICHVU, SOLUONG)`` tuple from an ``order_request`` payload."""

    madichvu: int
    soluong: int


@dataclass(frozen=True)
class OrderLineResult:
    """Persisted detail row, returned for echo back to the client."""

    madichvu: int
    soluong: int
    dongia: Decimal
    thanhtien: Decimal


@dataclass(frozen=True)
class OrderCreateResult:
    """Result of :meth:`OrderService.create`."""

    madondichvu: int
    total: Decimal
    status: str
    items: tuple[OrderLineResult, ...]


class OrderService:
    """Persist ``DONDICHVU`` headers and ``CHITIETDONDICHVU`` lines."""

    def __init__(
        self,
        dondichvu_repo: DondichvuRepo,
        chitietdondichvu_repo: ChitietdondichvuRepo,
        dichvu_repo: DichvuRepo,
        phienchoi_repo: PhienchoiRepo,
        log_service: LogService,
        *,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self._dondichvu_repo = dondichvu_repo
        self._chitietdondichvu_repo = chitietdondichvu_repo
        self._dichvu_repo = dichvu_repo
        self._phienchoi_repo = phienchoi_repo
        self._log_service = log_service
        self._logger = logger or logging.getLogger(__name__)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    async def create(
        self,
        makhachhang: int,
        maphien: Optional[int],
        items: Sequence[OrderItem | Mapping[str, object]],
    ) -> OrderCreateResult:
        """Persist a new ``DONDICHVU`` plus one ``CHITIETDONDICHVU`` per item.

        Args:
            makhachhang: Identifier of the customer placing the order.
            maphien: Identifier of the active session (used to resolve
                ``MAMAY`` for ``DONDICHVU``). May be ``None`` for orders
                placed outside of a session - in that case ``MAMAY`` is
                left ``None`` on the header row.
            items: Non-empty sequence of ``OrderItem`` instances or
                ``{"madichvu": int, "soluong": int}`` mappings.

        Returns:
            :class:`OrderCreateResult` with the new ``MADONDICHVU``,
            computed total, persisted status (``"ĐÃ GỌI"``) and the list
            of persisted lines.

        Raises:
            ValueError: when ``makhachhang`` is missing/invalid, ``items``
                is empty, an item lacks ``madichvu`` or ``soluong``, the
                quantity is not positive, or a referenced ``DICHVU`` row
                does not exist.
        """
        if not isinstance(makhachhang, int) or makhachhang <= 0:
            raise ValueError("makhachhang must be a positive integer")

        normalised = self._normalise_items(items)
        if not normalised:
            raise ValueError("items must be a non-empty sequence")

        # Resolve MAMAY from the session header if available. The schema
        # allows DONDICHVU.MAMAY to be NULL (orders outside a session) so
        # we tolerate a missing/inactive session by leaving it unset.
        mamay: Optional[int] = None
        if maphien is not None:
            session = await self._phienchoi_repo.get(int(maphien))
            if session is not None:
                mamay = int(session.mamay)

        # Look up each DICHVU exactly once (a single order may repeat a
        # MADICHVU; we still want one DB read per distinct service).
        unique_ids = {item.madichvu for item in normalised}
        catalogue = await self._load_dichvu(unique_ids)

        # Pre-compute every line so we can roll back cleanly if any
        # validation fails *before* the header insert.
        lines: List[OrderLineResult] = []
        total = Decimal("0")
        for item in normalised:
            dichvu = catalogue.get(item.madichvu)
            if dichvu is None:
                raise ValueError(
                    f"madichvu={item.madichvu} does not exist in DICHVU"
                )
            dongia = Decimal(dichvu.dongia)
            thanhtien = (dongia * Decimal(item.soluong)).quantize(Decimal("0.01"))
            lines.append(
                OrderLineResult(
                    madichvu=item.madichvu,
                    soluong=item.soluong,
                    dongia=dongia,
                    thanhtien=thanhtien,
                )
            )
            total += thanhtien

        # Insert the header row (status defaults to 'ĐÃ GỌI').
        now = datetime.now(timezone.utc)
        madondichvu = await self._dondichvu_repo.insert(
            makhachhang=int(makhachhang),
            maphien=int(maphien) if maphien is not None else None,
            mamay=mamay,
            thoigiangoi=now,
            tongtien=total,
            trangthai="ĐÃ GỌI",
        )
        if madondichvu is None:
            # The repository returns None only when the driver doesn't
            # surface an inserted id. We surface a clean error so the
            # caller doesn't try to write detail rows against a phantom
            # header.
            raise RuntimeError("DondichvuRepo.insert did not return a MADONDICHVU")

        # Insert one CHITIETDONDICHVU row per (MADICHVU, SOLUONG) input.
        for line in lines:
            await self._chitietdondichvu_repo.insert(
                madondichvu=int(madondichvu),
                madichvu=line.madichvu,
                soluong=line.soluong,
                dongia=line.dongia,
                thanhtien=line.thanhtien,
            )

        # Audit log (Req 10.1: order events).
        await self._log_service.append(
            action="ORDER_CREATE",
            target_type="DONDICHVU",
            target_id=int(madondichvu),
            actor={
                "type": "CUSTOMER",
                "id": int(makhachhang),
                "name": f"customer:{makhachhang}",
            },
            details={
                "maphien": int(maphien) if maphien is not None else None,
                "mamay": mamay,
                "total": str(total),
                "items": [
                    {"madichvu": line.madichvu, "soluong": line.soluong}
                    for line in lines
                ],
            },
        )

        return OrderCreateResult(
            madondichvu=int(madondichvu),
            total=total,
            status="ĐÃ GỌI",
            items=tuple(lines),
        )

    async def update_status(
        self,
        madondichvu: int,
        status: str,
        *,
        actor: Optional[Mapping[str, object]] = None,
    ) -> int:
        """Update ``DONDICHVU.TRANGTHAI`` for ``madondichvu``.

        Args:
            madondichvu: Identifier of the order header row.
            status: New status. Must be one of the documented values:
                ``ĐÃ GỌI``, ``ĐÃ GIAO``, ``ĐÃ THANH TOÁN``, ``ĐÃ HỦY``.
            actor: Optional actor payload (used in the audit log entry).
                Defaults to a ``SYSTEM`` actor.

        Returns:
            ``cursor.rowcount`` reported by the underlying ``UPDATE``.

        Raises:
            ValueError: when ``madondichvu`` is missing or ``status`` is
                not one of the allowed values.
        """
        if not isinstance(madondichvu, int) or madondichvu <= 0:
            raise ValueError("madondichvu must be a positive integer")
        if status not in _ALLOWED_STATUSES:
            raise ValueError(
                f"status must be one of {sorted(_ALLOWED_STATUSES)}, got {status!r}"
            )

        rowcount = await self._dondichvu_repo.update_status(
            int(madondichvu), status
        )

        log_actor: Mapping[str, object] = actor or {
            "type": "SYSTEM",
            "id": None,
            "name": "order-service",
        }
        await self._log_service.append(
            action="ORDER_STATUS_CHANGE",
            target_type="DONDICHVU",
            target_id=int(madondichvu),
            actor=log_actor,
            details={"status": status},
        )

        return rowcount

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _normalise_items(
        items: Sequence[OrderItem | Mapping[str, object]],
    ) -> List[OrderItem]:
        """Coerce dict-shaped inputs to :class:`OrderItem` and validate."""
        if items is None:
            raise ValueError("items must be a non-empty sequence")
        # Reject string/bytes which technically pass the Sequence check but
        # are never a valid order payload.
        if isinstance(items, (str, bytes)):
            raise ValueError("items must be a non-empty sequence")

        normalised: List[OrderItem] = []
        for idx, raw in enumerate(items):
            if isinstance(raw, OrderItem):
                item = raw
            elif isinstance(raw, Mapping):
                if "madichvu" not in raw or "soluong" not in raw:
                    raise ValueError(
                        f"items[{idx}] must contain 'madichvu' and 'soluong'"
                    )
                item = OrderItem(
                    madichvu=int(raw["madichvu"]),  # type: ignore[arg-type]
                    soluong=int(raw["soluong"]),  # type: ignore[arg-type]
                )
            else:
                raise ValueError(
                    f"items[{idx}] must be an OrderItem or mapping, got "
                    f"{type(raw).__name__}"
                )
            if item.madichvu <= 0:
                raise ValueError(
                    f"items[{idx}].madichvu must be a positive integer"
                )
            if item.soluong <= 0:
                raise ValueError(
                    f"items[{idx}].soluong must be a positive integer"
                )
            normalised.append(item)
        return normalised

    async def _load_dichvu(
        self, ids: Iterable[int]
    ) -> dict[int, Dichvu]:
        """Fetch every ``DICHVU`` row referenced by ``ids`` keyed by id."""
        catalogue: dict[int, Dichvu] = {}
        for madichvu in ids:
            row = await self._dichvu_repo.get(int(madichvu))
            if row is not None:
                catalogue[int(madichvu)] = row
        return catalogue


__all__ = [
    "OrderService",
    "OrderItem",
    "OrderLineResult",
    "OrderCreateResult",
    "OrderStatus",
]
