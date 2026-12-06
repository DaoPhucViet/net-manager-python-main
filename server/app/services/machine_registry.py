"""Machine registry service (task 5.2).

Operator-facing helpers for managing the ``MAYTRAM`` table beyond the
generic CRUD already exposed by :class:`MaytramRepo`. The registry is the
authoritative entry point for:

* confirming a pending registration created by :class:`VPNDetector`
  (operator approves the IP-to-machine mapping),
* updating a machine's VPN IP after a Radmin reassignment,
* listing every registered machine for the dashboard.

Requirements
------------
* 8.4 - operator confirmation persists the IP-to-machine mapping.
"""
from __future__ import annotations

from typing import List, Optional

from ..repositories.maytram_repo import Maytram, MaytramRepo


class MachineRegistry:
    """Operator-facing service for the ``MAYTRAM`` table."""

    def __init__(
        self,
        maytram_repo: MaytramRepo,
        *,
        vpn_detector: Optional["VPNDetector"] = None,  # noqa: F821 - forward ref
    ) -> None:
        self._repo = maytram_repo
        self._vpn = vpn_detector

    async def confirm_pending(
        self, mamay: int, ipmay: str, tenmay: str
    ) -> int:
        """Flip the pending row for ``mamay`` to an active ``TRỐNG`` machine.

        Args:
            mamay: Identifier of the pending row created by
                :meth:`VPNDetector.upsert_pending`.
            ipmay: VPN IP the operator confirmed for the machine.
            tenmay: Operator-chosen final machine name.

        Returns:
            ``cursor.rowcount`` reported by the underlying ``UPDATE``.
        """
        if mamay is None:
            raise ValueError("mamay is required")
        if not ipmay:
            raise ValueError("ipmay must be a non-empty string")
        if not tenmay:
            raise ValueError("tenmay must be a non-empty string")

        rowcount = await self._repo.confirm_pending(
            mamay=int(mamay),
            tenmay=tenmay,
            ipmay=ipmay,
            trangthai="TRỐNG",
        )

        # Allow the next appearance of this IP (after, e.g. a drop and
        # re-add cycle) to trigger a fresh pending_registration event.
        if self._vpn is not None:
            self._vpn.forget_pending(ipmay)

        return rowcount

    async def update_ip(self, mamay: int, ipmay: str) -> int:
        """Persist a new VPN IP for an existing machine row."""
        if mamay is None:
            raise ValueError("mamay is required")
        if not ipmay:
            raise ValueError("ipmay must be a non-empty string")
        return await self._repo.update_ip(int(mamay), ipmay)

    async def list(self) -> List[Maytram]:
        """Return every registered machine ordered by ``MAMAY`` ascending."""
        return await self._repo.list()


__all__ = ["MachineRegistry"]
