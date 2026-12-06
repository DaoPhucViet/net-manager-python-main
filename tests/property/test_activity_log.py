"""Property test for the activity log helper on key events.

Covers task 3.4 of the game-cafe-system-revamp spec.

**Property 22: Activity log on key events**

For any key event in
``{operator_login, remote_command, session_start, session_end, deposit,
order_create}``, calling :meth:`LogService.append` results in **exactly one**
``NHATKYHETHONG`` row whose:

* ``HANHDONG`` equals the action passed to ``append``;
* ``NOIDUNG`` is a JSON string whose decoded payload contains an ``actor``
  object with non-null ``type`` (one of ``OPERATOR``/``CUSTOMER``/``SYSTEM``),
  ``id`` (int when ``type`` is ``OPERATOR`` or ``CUSTOMER``) and ``name``
  (non-empty string);
* ``THOIGIAN`` is a timezone-aware ``datetime`` instant captured by the
  service at write time;
* ``DOITUONG`` and ``MADOITUONG`` echo the target type/id passed in.

Hypothesis generates event-shaped data spanning all six key event categories
and the test verifies the row written by ``LogService.append`` against an
in-memory ``FakeNhatkyHethongRepo`` that records every insert call.

**Validates: Requirements 10.1, 10.2**
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, List, Mapping, Optional

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.log_service import LogService


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------


@dataclass
class _Inserted:
    """Snapshot of a single ``NhatkyHethongRepo.insert`` call."""

    hanhdong: str
    doituong: Optional[str]
    madoituong: Optional[int]
    thoigian: datetime
    noidung: Optional[str]


class FakeNhatkyHethongRepo:
    """In-memory stand-in for :class:`NhatkyHethongRepo`.

    Records every ``insert`` call so the test can assert on the exact row
    payload that ``LogService.append`` would have written to the database.
    """

    def __init__(self) -> None:
        self.inserts: List[_Inserted] = []
        self._next_id: int = 1

    async def insert(
        self,
        hanhdong: str,
        doituong: Optional[str],
        madoituong: Optional[int],
        thoigian: datetime,
        noidung: Optional[str],
    ) -> int:
        self.inserts.append(
            _Inserted(
                hanhdong=hanhdong,
                doituong=doituong,
                madoituong=madoituong,
                thoigian=thoigian,
                noidung=noidung,
            )
        )
        new_id = self._next_id
        self._next_id += 1
        return new_id


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------


# The six key event categories called out by Property 22 / Requirement 10.1.
# Each entry maps the canonical action label to the ``DOITUONG`` value the
# service is expected to receive when the event is recorded.
_KEY_EVENTS: list[tuple[str, Optional[str]]] = [
    ("operator_login", "OPERATOR"),
    ("remote_command", "MAYTRAM"),
    ("session_start", "PHIENCHOI"),
    ("session_end", "PHIENCHOI"),
    ("deposit", "KHACHHANG"),
    ("order_create", "DONDICHVU"),
]


_event_strategy = st.sampled_from(_KEY_EVENTS)


# ``actor.id`` may be ``None`` only when ``actor.type`` is ``SYSTEM`` per the
# log service contract.  We model both branches explicitly.
_actor_id_strategy = st.integers(min_value=1, max_value=10_000)
_actor_name_strategy = st.text(min_size=1, max_size=64).filter(lambda s: s.strip() != "")


def _operator_actor() -> st.SearchStrategy[dict[str, Any]]:
    return st.fixed_dictionaries(
        {
            "type": st.just("OPERATOR"),
            "id": _actor_id_strategy,
            "name": _actor_name_strategy,
        }
    )


def _customer_actor() -> st.SearchStrategy[dict[str, Any]]:
    return st.fixed_dictionaries(
        {
            "type": st.just("CUSTOMER"),
            "id": _actor_id_strategy,
            "name": _actor_name_strategy,
        }
    )


def _system_actor() -> st.SearchStrategy[dict[str, Any]]:
    # SYSTEM actors may have a ``None`` id; we exercise both branches.
    return st.fixed_dictionaries(
        {
            "type": st.just("SYSTEM"),
            "id": st.one_of(st.none(), _actor_id_strategy),
            "name": _actor_name_strategy,
        }
    )


_actor_strategy = st.one_of(_operator_actor(), _customer_actor(), _system_actor())


# ``details`` is an open-ended structured payload merged into ``NOIDUNG``.
# Restrict to JSON-serialisable primitives to keep the strategy fast.
_json_scalar = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-10_000, max_value=10_000),
    st.text(max_size=32),
)
_details_strategy = st.dictionaries(
    keys=st.text(min_size=1, max_size=16).filter(lambda s: s.strip() != ""),
    values=_json_scalar,
    max_size=5,
)


_target_id_strategy = st.one_of(st.none(), st.integers(min_value=1, max_value=10_000))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run(coro):
    """Run a coroutine on a fresh event loop so each Hypothesis example is
    isolated from the others."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------


@pytest.mark.property
@settings(
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    event=_event_strategy,
    actor=_actor_strategy,
    target_id=_target_id_strategy,
    details=_details_strategy,
)
def test_log_service_append_writes_one_row_per_key_event(
    event: tuple[str, Optional[str]],
    actor: Mapping[str, Any],
    target_id: Optional[int],
    details: Mapping[str, Any],
) -> None:
    """Property 22: every key event produces exactly one well-formed row.

    Validates: Requirements 10.1, 10.2.
    """
    action, target_type = event
    repo = FakeNhatkyHethongRepo()
    service = LogService(repo)

    before = datetime.now(timezone.utc)
    returned_id = _run(
        service.append(
            action=action,
            target_type=target_type,
            target_id=target_id,
            actor=actor,
            details=details,
        )
    )
    after = datetime.now(timezone.utc)

    # Exactly one row was written for the event.
    assert len(repo.inserts) == 1, "append must write exactly one NHATKYHETHONG row"
    assert returned_id == 1, "append must propagate the inserted MANHATKY"

    row = repo.inserts[0]

    # HANHDONG / DOITUONG / MADOITUONG echo the inputs (Req 10.1).
    assert row.hanhdong == action
    assert row.doituong == target_type
    assert row.madoituong == target_id

    # THOIGIAN is captured at write time and is timezone-aware (Req 10.1).
    assert row.thoigian.tzinfo is not None
    assert before <= row.thoigian <= after

    # NOIDUNG is a JSON string whose payload contains a structured actor
    # object with ``type``, ``id`` and ``name`` (Req 10.2).
    assert row.noidung is not None
    payload = json.loads(row.noidung)
    assert isinstance(payload, dict)
    assert "actor" in payload, "NOIDUNG must contain an 'actor' object"

    actor_payload = payload["actor"]
    assert isinstance(actor_payload, dict)
    assert set(actor_payload.keys()) == {"type", "id", "name"}

    # ``type`` must be one of the documented enum values.
    assert actor_payload["type"] in {"OPERATOR", "CUSTOMER", "SYSTEM"}
    assert actor_payload["type"] == actor["type"]

    # ``name`` must be a non-empty string.
    assert isinstance(actor_payload["name"], str)
    assert actor_payload["name"].strip() != ""
    assert actor_payload["name"] == actor["name"]

    # ``id`` is required for OPERATOR/CUSTOMER and may be ``None`` for SYSTEM.
    if actor_payload["type"] in {"OPERATOR", "CUSTOMER"}:
        assert isinstance(actor_payload["id"], int)
        assert actor_payload["id"] is not None
    assert actor_payload["id"] == actor["id"]

    # ``details`` round-trips through the JSON payload unchanged.
    assert payload.get("details") == dict(details)


@pytest.mark.property
@settings(max_examples=50, deadline=None)
@given(
    event=_event_strategy,
    actor=_actor_strategy,
)
def test_log_service_noidung_is_valid_json_for_every_event(
    event: tuple[str, Optional[str]],
    actor: Mapping[str, Any],
) -> None:
    """``NOIDUNG`` is always a valid JSON document for any key event.

    This sub-property guards against accidental string formatting that would
    yield invalid JSON (Requirement 10.2 mandates a *structured JSON value*).
    """
    action, target_type = event
    repo = FakeNhatkyHethongRepo()
    service = LogService(repo)

    _run(
        service.append(
            action=action,
            target_type=target_type,
            target_id=None,
            actor=actor,
            details=None,
        )
    )

    row = repo.inserts[0]
    # Must be parseable back to a dict with both top-level keys.
    decoded = json.loads(row.noidung or "")
    assert isinstance(decoded, dict)
    assert "actor" in decoded
    assert "details" in decoded
