"""Unit tests for :class:`server.app.services.support_service.SupportService`.

The service is a thin wrapper around :class:`LogService`, so the tests
focus on:

* ``submit`` writes a ``SUPPORT_REQUEST`` log entry with the customer
  actor and returns the inserted ``MANHATKY`` as the ticket id.
* ``resolve`` writes a ``SUPPORT_RESOLVED`` log entry with the operator
  actor referencing the original ticket id.
* Input validation rejects empty bodies, non-positive identifiers and
  oversized payloads.

Requirements: 7.7.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional

import pytest

from server.app.services.support_service import SupportService


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class FakeLogService:
    def __init__(
        self, return_ids: Optional[List[Optional[int]]] = None
    ) -> None:
        self._ids = list(return_ids) if return_ids is not None else None
        self._next_id = 200
        self.calls: List[Dict[str, Any]] = []

    async def append(
        self,
        action: str,
        target_type: Optional[str],
        target_id: Optional[int],
        actor: Dict[str, Any],
        details: Optional[Dict[str, Any]] = None,
    ) -> Optional[int]:
        self.calls.append(
            {
                "action": action,
                "target_type": target_type,
                "target_id": target_id,
                "actor": dict(actor),
                "details": dict(details) if details is not None else None,
            }
        )
        if self._ids is not None:
            return self._ids.pop(0) if self._ids else None
        new_id = self._next_id
        self._next_id += 1
        return new_id


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# submit
# ---------------------------------------------------------------------------
class TestSubmit:
    def test_returns_ticket_id_from_log_append(self) -> None:
        log = FakeLogService(return_ids=[123])
        service = SupportService(log)

        ticket_id = _run(
            service.submit(makhachhang=42, mamay=7, body="Wifi is broken")
        )

        assert ticket_id == 123
        assert len(log.calls) == 1
        call = log.calls[0]
        assert call["action"] == "SUPPORT_REQUEST"
        assert call["target_type"] == "MAYTRAM"
        assert call["target_id"] == 7
        assert call["actor"] == {
            "type": "CUSTOMER",
            "id": 42,
            "name": "customer:42",
        }
        assert call["details"]["mamay"] == 7
        assert call["details"]["body"] == "Wifi is broken"

    def test_strips_body_whitespace(self) -> None:
        log = FakeLogService()
        service = SupportService(log)
        _run(service.submit(makhachhang=1, mamay=2, body="  hello\n"))
        assert log.calls[0]["details"]["body"] == "hello"

    def test_mamay_none_omits_target(self) -> None:
        log = FakeLogService()
        service = SupportService(log)
        _run(service.submit(makhachhang=1, mamay=None, body="help"))
        call = log.calls[0]
        assert call["target_type"] is None
        assert call["target_id"] is None
        assert call["details"]["mamay"] is None

    def test_raises_when_log_returns_none(self) -> None:
        log = FakeLogService(return_ids=[None])
        service = SupportService(log)
        with pytest.raises(RuntimeError, match="ticket id"):
            _run(service.submit(makhachhang=1, mamay=2, body="x"))

    @pytest.mark.parametrize("bad", ["", "   ", "\n\t"])
    def test_empty_body_rejected(self, bad: str) -> None:
        service = SupportService(FakeLogService())
        with pytest.raises(ValueError, match="body"):
            _run(service.submit(makhachhang=1, mamay=2, body=bad))

    def test_oversized_body_rejected(self) -> None:
        service = SupportService(FakeLogService())
        with pytest.raises(ValueError, match="body"):
            _run(
                service.submit(
                    makhachhang=1,
                    mamay=2,
                    body="x" * 5000,
                )
            )

    @pytest.mark.parametrize("bad", [0, -1, None])
    def test_invalid_makhachhang_rejected(self, bad) -> None:
        service = SupportService(FakeLogService())
        with pytest.raises(ValueError, match="makhachhang"):
            _run(service.submit(makhachhang=bad, mamay=2, body="x"))  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad", [0, -5])
    def test_invalid_mamay_rejected(self, bad: int) -> None:
        service = SupportService(FakeLogService())
        with pytest.raises(ValueError, match="mamay"):
            _run(service.submit(makhachhang=1, mamay=bad, body="x"))


# ---------------------------------------------------------------------------
# resolve
# ---------------------------------------------------------------------------
class TestResolve:
    def test_writes_support_resolved_with_operator_actor(self) -> None:
        log = FakeLogService()
        service = SupportService(log)

        _run(service.resolve(ticket_id=123, operator_id=5))

        assert len(log.calls) == 1
        call = log.calls[0]
        assert call["action"] == "SUPPORT_RESOLVED"
        assert call["target_type"] == "NHATKYHETHONG"
        assert call["target_id"] == 123
        assert call["actor"] == {
            "type": "OPERATOR",
            "id": 5,
            "name": "operator:5",
        }
        assert call["details"] == {"ticket_id": 123}

    @pytest.mark.parametrize(
        "ticket_id,operator_id,match",
        [
            (0, 1, "ticket_id"),
            (-1, 1, "ticket_id"),
            (1, 0, "operator_id"),
            (1, -1, "operator_id"),
        ],
    )
    def test_invalid_arguments_rejected(
        self, ticket_id: int, operator_id: int, match: str
    ) -> None:
        service = SupportService(FakeLogService())
        with pytest.raises(ValueError, match=match):
            _run(service.resolve(ticket_id=ticket_id, operator_id=operator_id))


# ---------------------------------------------------------------------------
# End-to-end: submit then resolve uses returned ticket id
# ---------------------------------------------------------------------------
class TestSubmitResolveRoundTrip:
    def test_resolve_references_submit_ticket_id(self) -> None:
        log = FakeLogService(return_ids=[777])
        service = SupportService(log)

        ticket_id = _run(service.submit(makhachhang=1, mamay=2, body="help"))
        _run(service.resolve(ticket_id=ticket_id, operator_id=9))

        assert ticket_id == 777
        actions = [call["action"] for call in log.calls]
        assert actions == ["SUPPORT_REQUEST", "SUPPORT_RESOLVED"]
        assert log.calls[1]["target_id"] == 777
        assert log.calls[1]["details"]["ticket_id"] == 777
