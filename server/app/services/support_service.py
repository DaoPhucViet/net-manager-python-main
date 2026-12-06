"""Customer support ticket service (task 8.7).

The schema does not include a dedicated support-ticket table; the
revamp's design.md instead funnels support events through
``NHATKYHETHONG`` so the operator can review them on the Activity
History page. This service is therefore a thin wrapper around
:class:`LogService` that:

* writes a ``SUPPORT_REQUEST`` row when a customer submits a ticket, and
  uses the new log row's ``MANHATKY`` as the ``ticket_id``;
* writes a ``SUPPORT_RESOLVED`` row referencing the original
  ``ticket_id`` when an operator resolves it.

Requirements
------------
* 7.7 - the ``Customer`` may submit a free-text support request and
  receive a ticket identifier in the acknowledgement; the operator
  resolves the ticket from the dashboard.
"""
from __future__ import annotations

import logging
from typing import Optional

from .log_service import LogService


# ``NHATKYHETHONG.NOIDUNG`` accepts JSON of arbitrary length but the
# column is sized to fit a typical ticket. We cap the body conservatively
# to keep the JSON payload below 8 KB.
_MAX_BODY_LENGTH = 4000


class SupportService:
    """Persist customer support tickets as activity-log entries."""

    def __init__(
        self,
        log_service: LogService,
        *,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self._log = log_service
        self._logger = logger or logging.getLogger(__name__)

    async def submit(
        self, makhachhang: int, mamay: Optional[int], body: str
    ) -> int:
        """Record a new support ticket and return its identifier.

        Args:
            makhachhang: Identifier of the customer raising the ticket.
            mamay: Identifier of the machine the customer is using.
                May be ``None`` when the request is filed from a machine
                whose registration is still pending.
            body: Free-text body of the request.

        Returns:
            The ``MANHATKY`` of the newly inserted ``NHATKYHETHONG``
            row, used as the ticket identifier in the ``support_ack``
            response.

        Raises:
            ValueError: when ``makhachhang`` is missing/invalid or
                ``body`` is empty / blank / too long.
        """
        if not isinstance(makhachhang, int) or makhachhang <= 0:
            raise ValueError("makhachhang must be a positive integer")
        if not isinstance(body, str) or not body.strip():
            raise ValueError("body must be a non-empty string")
        if len(body) > _MAX_BODY_LENGTH:
            raise ValueError(
                f"body must be at most {_MAX_BODY_LENGTH} characters"
            )
        if mamay is not None and (not isinstance(mamay, int) or mamay <= 0):
            raise ValueError("mamay must be a positive integer when provided")

        ticket_id = await self._log.append(
            action="SUPPORT_REQUEST",
            target_type="MAYTRAM" if mamay is not None else None,
            target_id=mamay,
            actor={
                "type": "CUSTOMER",
                "id": int(makhachhang),
                "name": f"customer:{makhachhang}",
            },
            details={
                "mamay": mamay,
                "body": body.strip(),
            },
        )
        if ticket_id is None:
            # The repository contract guarantees a non-null id on success;
            # if it ever returns ``None`` we surface a clean error so the
            # client doesn't receive an ambiguous ``support_ack``.
            raise RuntimeError(
                "LogService.append did not return a ticket id for SUPPORT_REQUEST"
            )
        return int(ticket_id)

    async def resolve(self, ticket_id: int, operator_id: int) -> None:
        """Record that ``operator_id`` resolved ``ticket_id``.

        Args:
            ticket_id: Identifier returned from :meth:`submit`.
            operator_id: Identifier of the operator who handled the
                ticket.

        Raises:
            ValueError: when either argument is missing or non-positive.
        """
        if not isinstance(ticket_id, int) or ticket_id <= 0:
            raise ValueError("ticket_id must be a positive integer")
        if not isinstance(operator_id, int) or operator_id <= 0:
            raise ValueError("operator_id must be a positive integer")

        await self._log.append(
            action="SUPPORT_RESOLVED",
            target_type="NHATKYHETHONG",
            target_id=int(ticket_id),
            actor={
                "type": "OPERATOR",
                "id": int(operator_id),
                "name": f"operator:{operator_id}",
            },
            details={"ticket_id": int(ticket_id)},
        )


__all__ = ["SupportService"]
