"""Property test for realtime protocol round-trip.

Covers task 2.3 of the game-cafe-system-revamp spec.

**Feature: game-cafe-system-revamp, Property 1: Realtime protocol round-trip**

For any valid :class:`shared.protocol.messages.Message` of any registered
type:

* ``decode(encode(m))`` returns a message equal to ``m`` (same ``type``,
  same ``data`` payload, same ``timestamp``);
* the wire JSON contains exactly the top-level fields
  ``{type, data, timestamp}``;
* the wire ``timestamp`` is parseable as ISO-8601 UTC.

Strategies are hand-written per message type so they line up
one-to-one with the JSON schemas under ``shared/protocol/schemas/``.
The set of message types is sourced from
``shared.constants.message_types.MESSAGE_TYPES`` so a new message type
added to the catalogue will fail this test until its strategy is also
added, keeping the test suite honest about coverage.

**Validates: Requirements 4.3, 14.1, 14.2, 14.4**
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from shared.constants.message_types import MESSAGE_TYPES
from shared.protocol.codec import decode, encode
from shared.protocol.messages import Message


# ---------------------------------------------------------------------------
# Atomic strategies shared by message-type specific strategies
# ---------------------------------------------------------------------------

# Exclude lone surrogate code points so every generated string survives a
# round-trip through UTF-8 JSON. ``Cs`` is the unicode "surrogate" category.
_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",)),
    min_size=0,
    max_size=20,
)
_TEXT_MIN1 = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",)),
    min_size=1,
    max_size=20,
)

# Bound integers conservatively. The JSON Schemas declare unbounded
# ``integer`` but real-world primary keys never exceed 32 bits, and
# limiting the range avoids spending Hypothesis's budget on uninteresting
# overflow corner cases.
_INT = st.integers(min_value=-(2**31), max_value=2**31)
_NON_NEG_INT = st.integers(min_value=0, max_value=10**6)
_POS_INT = st.integers(min_value=1, max_value=10**6)

# JSON ``number`` accepts either an integer or a finite float. NaN /
# infinity are excluded because they are not representable in JSON.
_NUMBER: st.SearchStrategy[Any] = st.one_of(
    _INT,
    st.floats(allow_nan=False, allow_infinity=False, width=64),
)


# ---------------------------------------------------------------------------
# Per-type ``data`` strategies (one entry per JSON Schema)
# ---------------------------------------------------------------------------


def _data_strategy_for(type_name: str) -> st.SearchStrategy[dict[str, Any]]:
    """Return a strategy producing a ``data`` dict valid for ``type_name``."""

    if type_name == "register":
        return st.fixed_dictionaries(
            {
                "machine_token": _TEXT_MIN1,
                "client_version": _TEXT_MIN1,
            }
        )

    if type_name == "connected_ack":
        return st.fixed_dictionaries(
            {
                "mamay": _INT,
                "tenmay": _TEXT,
                "pending": st.booleans(),
            }
        )

    if type_name == "heartbeat":
        return st.just({})

    if type_name == "login_request":
        return st.fixed_dictionaries(
            {
                "username": _TEXT_MIN1,
                "password": _TEXT_MIN1,
            }
        )

    if type_name == "login_response":
        # Only ``ok`` is required; every other field is optional and the
        # codec must round-trip arbitrary subsets correctly.
        return st.fixed_dictionaries(
            {"ok": st.booleans()},
            optional={
                "reason": _TEXT_MIN1,
                "maphien": _INT,
                "dongiagio": _NUMBER,
                "sodu": _NUMBER,
                "hoten": _TEXT,
            },
        )

    if type_name == "playtime_update":
        return st.fixed_dictionaries(
            {
                "maphien": _INT,
                "elapsed_minutes": _NON_NEG_INT,
                "remaining_balance": _NUMBER,
            }
        )

    if type_name == "balance_update":
        return st.fixed_dictionaries(
            {
                "makhachhang": _INT,
                "new_sodu": _NUMBER,
                "delta": _NUMBER,
                "cause": _TEXT_MIN1,
            }
        )

    if type_name == "low_time_warning":
        return st.fixed_dictionaries(
            {
                "remaining_minutes": _NON_NEG_INT,
                "remaining_balance": _NUMBER,
            }
        )

    if type_name == "notification":
        return st.fixed_dictionaries(
            {
                "title": _TEXT_MIN1,
                "body": _TEXT,
                "severity": st.sampled_from(("info", "warning", "error")),
            }
        )

    if type_name == "lock":
        return st.fixed_dictionaries(
            {
                "reason": _TEXT_MIN1,
                "message": _TEXT,
            }
        )

    if type_name == "unlock":
        return st.just({})

    if type_name == "force_logout":
        return st.fixed_dictionaries({"reason": _TEXT_MIN1})

    if type_name == "force_fullscreen":
        return st.just({})

    if type_name == "command_ack":
        return st.fixed_dictionaries(
            {
                "command_id": _TEXT_MIN1,
                "status": st.sampled_from(("ok", "error")),
            }
        )

    if type_name == "order_request":
        item = st.fixed_dictionaries(
            {
                "madichvu": _INT,
                "soluong": _POS_INT,
            }
        )
        return st.fixed_dictionaries(
            {"items": st.lists(item, min_size=1, max_size=10)}
        )

    if type_name == "order_response":
        return st.fixed_dictionaries(
            {
                "madondichvu": _INT,
                "total": _NUMBER,
                "status": _TEXT_MIN1,
            }
        )

    if type_name == "support_request":
        return st.fixed_dictionaries({"body": _TEXT_MIN1})

    if type_name == "support_ack":
        return st.fixed_dictionaries({"ticket_id": _TEXT_MIN1})

    if type_name == "logout_request":
        return st.just({})

    if type_name == "logout_response":
        return st.fixed_dictionaries(
            {
                "final_cost": _NUMBER,
                "mahoadon": _INT,
            }
        )

    if type_name == "pending_registration":
        return st.fixed_dictionaries(
            {
                "ip": _TEXT_MIN1,
                "default_name": _TEXT,
            }
        )

    if type_name == "machine_status":
        return st.fixed_dictionaries(
            {
                "mamay": _INT,
                "status": st.sampled_from(
                    (
                        "TRỐNG",
                        "ĐANG SỬ DỤNG",
                        "BẢO TRÌ",
                        "KHÓA",
                        "OFFLINE",
                    )
                ),
            }
        )

    raise AssertionError(  # pragma: no cover - guard against catalogue drift
        f"no data strategy registered for message type: {type_name!r}"
    )


# Eagerly build the per-type registry so a new message type added to
# ``MESSAGE_TYPES`` without an accompanying strategy fails at import.
_DATA_STRATEGIES: dict[str, st.SearchStrategy[dict[str, Any]]] = {
    t: _data_strategy_for(t) for t in MESSAGE_TYPES
}


# ---------------------------------------------------------------------------
# Timestamp + Message strategies
# ---------------------------------------------------------------------------


def _to_iso_utc(dt: datetime) -> str:
    """Format ``dt`` as the ``...Z``-suffixed UTC string the codec emits."""
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


_TIMESTAMP_STRATEGY = st.datetimes(
    min_value=datetime(1970, 1, 1),
    max_value=datetime(2100, 1, 1),
    timezones=st.just(timezone.utc),
).map(_to_iso_utc)


def _message_strategy() -> st.SearchStrategy[Message]:
    """Pick a registered message type then build a valid envelope for it."""

    def _build(msg_type: str) -> st.SearchStrategy[Message]:
        return st.builds(
            lambda data, ts: Message(type=msg_type, data=data, timestamp=ts),
            _DATA_STRATEGIES[msg_type],
            _TIMESTAMP_STRATEGY,
        )

    return st.sampled_from(MESSAGE_TYPES).flatmap(_build)


_MESSAGE_STRATEGY = _message_strategy()


# ---------------------------------------------------------------------------
# Properties
# ---------------------------------------------------------------------------


@pytest.mark.property
@settings(max_examples=200)
@given(message=_MESSAGE_STRATEGY)
def test_decode_encode_round_trip_returns_equal_message(
    message: Message,
) -> None:
    """``decode(encode(m))`` reproduces the original message verbatim."""
    wire = encode(message)
    restored = decode(wire)

    assert restored.type == message.type
    # ``Message.data`` is a ``MappingProxyType``; compare the underlying
    # key/value mappings to keep the assertion type-agnostic.
    assert dict(restored.data) == dict(message.data)
    assert restored.timestamp == message.timestamp


@pytest.mark.property
@settings(max_examples=200)
@given(message=_MESSAGE_STRATEGY)
def test_encoded_envelope_has_exactly_the_three_documented_fields(
    message: Message,
) -> None:
    """The wire JSON must contain exactly ``{type, data, timestamp}``.

    Validates Requirement 4.3, which fixes the realtime envelope shape.
    """
    parsed = json.loads(encode(message))

    assert set(parsed.keys()) == {"type", "data", "timestamp"}


@pytest.mark.property
@settings(max_examples=200)
@given(message=_MESSAGE_STRATEGY)
def test_encoded_timestamp_is_parseable_as_iso_8601_utc(
    message: Message,
) -> None:
    """The encoded ``timestamp`` is parseable by ``datetime.fromisoformat``.

    Validates Requirement 4.3 ("ISO-8601 UTC format") and Requirement
    14.4 (the codec emits a wire format the decoder can reverse).
    """
    raw = json.loads(encode(message))["timestamp"]

    # ``datetime.fromisoformat`` in Python 3.11+ handles the ``Z``
    # suffix natively, but we strip it explicitly to keep the test
    # portable across the interpreter versions used by the client and
    # server processes.
    candidate = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    parsed_dt = datetime.fromisoformat(candidate)

    assert parsed_dt.tzinfo is not None
    assert parsed_dt.utcoffset() == timezone.utc.utcoffset(parsed_dt)


def test_every_registered_message_type_has_a_strategy() -> None:
    """Guard that ``MESSAGE_TYPES`` and the strategy registry stay in sync.

    Without this check, adding a new type to the catalogue without an
    accompanying strategy would silently shrink the round-trip
    coverage.
    """
    assert set(_DATA_STRATEGIES.keys()) == set(MESSAGE_TYPES)
