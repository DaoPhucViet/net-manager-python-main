"""VPN-aware connection detector (task 5.2).

Resolves the source IP of a Realtime_Channel connection to a ``MAYTRAM``
record, joins the connection to the per-machine Socket.IO room and, when
the IP is unknown, creates a pending registration row and notifies the
operator namespace exactly once per unknown IP.

Requirements
------------
* 8.1 - read source IP and store it in the connection context.
* 8.2 - bind the connection to the matching ``MAYTRAM`` row.
* 8.3 - on no match, create a pending registration entry and notify the
  Server_Dashboard.
* 8.4 - operator confirmation persists the IP-to-machine mapping (handled
  by :class:`MachineRegistry`).
"""
from __future__ import annotations

import logging
from typing import Optional, Protocol

from ..repositories.maytram_repo import MaytramRepo


# Sentinel ``TRANGTHAI`` value used for auto-created rows that an operator
# has not yet approved. We pick ``BẢO TRÌ`` because it is one of the
# documented machine statuses (design.md - "Folder layout / status tokens")
# and signals that the machine is not ready for customer sessions.
PENDING_TRANGTHAI: str = "BẢO TRÌ"
PENDING_LOAIMAY: str = "THƯỜNG"


class _RealtimeLike(Protocol):
    """Subset of :class:`server.app.socket.server.RealtimeServer` we depend on."""

    async def bind_machine(self, mamay: int, sid: str) -> None: ...
    async def emit_to_operators(self, event: str, data: dict) -> None: ...


class VPNDetector:
    """Resolve VPN IPs to ``MAYTRAM`` records and surface unknown IPs.

    The class deliberately keeps a tiny amount of in-memory state - the set
    of IPs for which a ``pending_registration`` event has already been
    emitted. Tracking this state is required to satisfy the "exactly one
    ``pending_registration`` per unknown IP" contract from task 5.2.
    The state is cleared when the operator confirms (or drops) the row via
    :meth:`forget_pending`.
    """

    def __init__(
        self,
        maytram_repo: MaytramRepo,
        realtime_server: _RealtimeLike,
        *,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self._repo = maytram_repo
        self._rt = realtime_server
        self._pending_emitted: set[str] = set()
        self._logger = logger or logging.getLogger(__name__)

    # ------------------------------------------------------------------
    # Connection binding
    # ------------------------------------------------------------------
    async def bind(self, sid: str, ip: str, mamay: int) -> None:
        """Join the connection ``sid`` to ``room machine:<mamay>``.

        Delegates to ``RealtimeServer.bind_machine`` which both updates the
        in-memory presence set and joins the Socket.IO room. ``ip`` is
        accepted for symmetry with the design's signature even though the
        actual room key is the resolved ``MAMAY``.
        """
        if sid is None or mamay is None:
            return
        await self._rt.bind_machine(int(mamay), sid)

    # ------------------------------------------------------------------
    # IP resolution
    # ------------------------------------------------------------------
    async def resolve_ip(self, ip: str) -> Optional[int]:
        """Return the unique ``MAMAY`` whose ``IPMAY = ip`` or ``None``.

        Uniqueness is enforced by the repository / database (a single IP
        maps to at most one machine row). When the IP is empty or not yet
        registered, ``None`` is returned and the caller should fall back to
        :meth:`upsert_pending`.
        """
        if not ip:
            return None
        machine = await self._repo.find_by_ip(ip)
        return None if machine is None else int(machine.mamay)

    # ------------------------------------------------------------------
    # Pending registration
    # ------------------------------------------------------------------
    async def upsert_pending(self, ip: str, default_name: str) -> Optional[int]:
        """Create a pending ``MAYTRAM`` row for an unknown IP if needed.

        Emits exactly one ``pending_registration`` event to the operator
        namespace per unknown IP. Subsequent calls for an IP that has
        already been emitted (and not yet confirmed) short-circuit, and
        an IP that has been confirmed (``TRANGTHAI != PENDING_TRANGTHAI``)
        is silently reused without emitting a new event.

        Returns the ``MAMAY`` of the pending row, or ``None`` if the
        repository did not surface an inserted id.
        """
        if not ip:
            return None

        # Defensive lookup: if another worker already created the row
        # (race window) or the operator has already confirmed it, reuse
        # it instead of creating a duplicate.
        existing = await self._repo.find_by_ip(ip)
        if existing is not None:
            mamay = int(existing.mamay)
            # Row already exists. Only emit a fresh pending_registration
            # event if the row is still in the pending sentinel state and
            # we have not already emitted for this IP. A confirmed row
            # (any other TRANGTHAI) must never trigger a re-emit because
            # the operator already approved this machine.
            if existing.trangthai != PENDING_TRANGTHAI:
                return mamay
        else:
            mamay = await self._repo.insert(
                tenmay=default_name,
                loaimay=PENDING_LOAIMAY,
                trangthai=PENDING_TRANGTHAI,
                ipmay=ip,
            )

        if ip in self._pending_emitted:
            return mamay

        self._pending_emitted.add(ip)
        try:
            await self._rt.emit_to_operators(
                "pending_registration",
                {
                    "ip": ip,
                    "default_name": default_name,
                    "mamay": mamay,
                },
            )
        except Exception:  # pragma: no cover - emit never aborts caller
            # If the emit fails, drop the suppression flag so the next call
            # has a chance to retry; callers (connect handlers) shouldn't
            # break because the operator dashboard happens to be offline.
            self._pending_emitted.discard(ip)
            self._logger.exception(
                "VPNDetector: failed to emit pending_registration for ip=%s", ip
            )
        return mamay

    def forget_pending(self, ip: str) -> None:
        """Reset the "already emitted" flag for ``ip``.

        Called by :class:`MachineRegistry.confirm_pending` (and any drop
        flow) so a future re-appearance of the same IP can re-trigger a
        fresh ``pending_registration`` event.
        """
        if ip:
            self._pending_emitted.discard(ip)

    @property
    def pending_ips(self) -> frozenset[str]:
        """Return a read-only snapshot of IPs awaiting operator confirmation."""
        return frozenset(self._pending_emitted)


__all__ = ["VPNDetector", "PENDING_TRANGTHAI", "PENDING_LOAIMAY"]
