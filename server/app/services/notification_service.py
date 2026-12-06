"""Notification service for the game-cafe revamp (task 8.4).

This service is the single fan-out point for two server-pushed events on
the ``/client`` namespace:

* ``notification`` — operator-authored toasts (Req 6.1, 6.2). Emitted via
  :meth:`NotificationService.push` to one or more machines. The service
  *filters by online presence*: a target ``MAMAY`` that is currently
  offline is silently skipped so we do not buffer messages on the broker
  side. Online targets each receive exactly one event in their
  ``machine:<mamay>`` room.
* ``balance_update`` — fan-out of customer balance changes (Req 6.4).
  Emitted via :meth:`NotificationService.push_balance_update` to the
  ``customer:<makhachhang>`` room. Socket.IO room membership guarantees
  that every connected ``Client_App`` where the customer is currently
  logged in receives the event, while clients outside the room do not.

The service intentionally keeps no state of its own; presence and room
membership are owned by :class:`server.app.socket.server.RealtimeServer`.

Validates: Requirements 6.1, 6.2, 6.4.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Iterable, Literal, Optional, Protocol, Set

Severity = Literal["info", "warning", "error"]

# Allowed severity values; ``push`` defaults to ``"info"`` per task 8.4.
_ALLOWED_SEVERITIES: Set[str] = {"info", "warning", "error"}


class _RealtimeServer(Protocol):
    """Minimal protocol satisfied by ``RealtimeServer`` (or a test fake)."""

    def is_online(self, mamay: int) -> bool:  # pragma: no cover - protocol
        ...

    async def emit_to_machine(  # pragma: no cover - protocol
        self, mamay: int, event: str, data: dict
    ) -> None:
        ...

    async def emit_to_customer(  # pragma: no cover - protocol
        self, makhachhang: int, event: str, data: dict
    ) -> None:
        ...


def _utc_now_iso() -> str:
    """Return the current UTC time as an ISO-8601 string with seconds precision."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _coerce_sodu(new_sodu: Any) -> str:
    """Render ``new_sodu`` as a JSON-friendly string.

    ``Decimal`` is the canonical balance type (Req 13.x — no float drift), so
    we serialise it as a string to preserve precision across the wire. Other
    numeric types are coerced through ``Decimal`` first to normalise format.
    """
    if isinstance(new_sodu, Decimal):
        return format(new_sodu, "f")
    if isinstance(new_sodu, (int,)):
        return format(Decimal(new_sodu), "f")
    if isinstance(new_sodu, float):
        # Avoid binary-float surprises; round-trip through Decimal/str.
        return format(Decimal(str(new_sodu)), "f")
    # Strings (and anything else) pass through after a Decimal validation.
    return format(Decimal(str(new_sodu)), "f")


class NotificationService:
    """Fan out ``notification`` and ``balance_update`` events to clients.

    Parameters
    ----------
    realtime_server:
        Object exposing ``is_online``, ``emit_to_machine`` and
        ``emit_to_customer``. In production this is the running
        ``RealtimeServer`` instance; tests inject a fake implementing the
        same surface.
    """

    NOTIFICATION_EVENT: str = "notification"
    BALANCE_UPDATE_EVENT: str = "balance_update"

    def __init__(self, realtime_server: _RealtimeServer) -> None:
        if realtime_server is None:
            raise ValueError("realtime_server is required")
        self._realtime = realtime_server

    # ------------------------------------------------------------------
    # notification (Req 6.1, 6.2)
    # ------------------------------------------------------------------
    async def push(
        self,
        machines: Iterable[int],
        title: str,
        body: str,
        severity: Severity = "info",
    ) -> None:
        """Emit one ``notification`` event per online machine in ``machines``.

        Targets that are not currently online (per
        ``RealtimeServer.is_online``) are skipped so the operator does not
        rely on broker-side buffering. Each online target receives exactly
        one event, addressed to its ``machine:<mamay>`` room.

        ``machines`` may be any iterable of machine ids; duplicates are
        de-duplicated to preserve the "one notification per online machine"
        contract from Property 8.
        """
        if severity not in _ALLOWED_SEVERITIES:
            raise ValueError(
                f"severity must be one of {_ALLOWED_SEVERITIES!r}, got {severity!r}"
            )

        payload: dict = {
            "title": str(title),
            "body": str(body),
            "severity": severity,
            "ts": _utc_now_iso(),
        }

        seen: Set[int] = set()
        for raw in machines or ():
            if raw is None:
                continue
            try:
                mamay = int(raw)
            except (TypeError, ValueError):
                # Skip unparseable ids rather than aborting the whole batch;
                # operator-side validation lives in the calling controller.
                continue
            if mamay in seen:
                continue
            seen.add(mamay)
            if not self._realtime.is_online(mamay):
                continue
            await self._realtime.emit_to_machine(
                mamay, self.NOTIFICATION_EVENT, dict(payload)
            )

    # ------------------------------------------------------------------
    # balance_update (Req 6.4)
    # ------------------------------------------------------------------
    async def push_balance_update(
        self,
        makhachhang: int,
        new_sodu: Any,
        *,
        delta: Optional[Any] = None,
        cause: Optional[str] = None,
    ) -> None:
        """Emit exactly one ``balance_update`` per call into the customer room.

        The Socket.IO room ``customer:<makhachhang>`` contains every client
        where the customer is currently logged in (joined on login by
        :class:`RealtimeServer.bind_customer`). One ``emit_to_customer`` is
        therefore one event per change, fanned out to every logged-in
        Client_App and to none where the customer is not logged in
        (Property 9).

        ``delta`` and ``cause`` mirror the realtime message catalogue in
        ``design.md`` (deposit / deduction / refund). They are optional so
        callers without that context (e.g. an admin manual edit) still
        produce a well-formed event.
        """
        if makhachhang is None:
            raise ValueError("makhachhang is required")
        try:
            customer_id = int(makhachhang)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid makhachhang: {makhachhang!r}") from exc

        payload: dict = {
            "makhachhang": customer_id,
            "new_sodu": _coerce_sodu(new_sodu),
            "ts": _utc_now_iso(),
        }
        if delta is not None:
            payload["delta"] = _coerce_sodu(delta)
        if cause is not None:
            payload["cause"] = str(cause)

        await self._realtime.emit_to_customer(
            customer_id, self.BALANCE_UPDATE_EVENT, payload
        )


__all__ = ["NotificationService", "Severity"]
