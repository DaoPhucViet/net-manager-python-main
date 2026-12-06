"""Property test for the realtime protocol error path.

Implements **Property 2: Realtime protocol error path** from the
``game-cafe-system-revamp`` design document (task 2.4).

For any malformed payload, ``decode(payload)`` must raise
:class:`shared.protocol.errors.ProtocolError`. The malformed payload
families covered here mirror the design exactly:

1. Random bytes that are not valid UTF-8 / not valid JSON / not a JSON
   object envelope.
2. A JSON object missing the required ``type`` field.
3. A JSON object whose ``type`` is not a known message type.
4. A JSON object whose ``data`` violates the per-type JSON Schema.
5. A JSON object whose ``timestamp`` cannot be parsed as ISO-8601.

Validates: Requirements 4.4, 14.3
"""
from __future__ import annotations

import json
from typing import Any

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from shared.constants.message_types import MESSAGE_TYPES, MESSAGE_TYPES_SET
from shared.protocol.codec import decode, encode
from shared.protocol.errors import ProtocolError
from shared.protocol.messages import Message


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# A timestamp the codec accepts, used as a known-good baseline whenever the
# test wants to mutate exactly one envelope field at a time.
_VALID_TIMESTAMP = "2026-01-31T12:34:56.789Z"


# ---------------------------------------------------------------------------
# Family 1: random bytes / random JSON-ish blobs
# ---------------------------------------------------------------------------

# Hypothesis can generate raw bytes that are almost certainly not valid
# JSON; we additionally filter out the (vanishingly rare) cases that
# happen to parse as a valid envelope.
def _is_definitely_malformed_bytes(payload: bytes) -> bool:
    """Return True iff ``payload`` cannot possibly decode into a valid Message."""
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        return True
    try:
        obj = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return True
    # A parseable JSON value is malformed for our purposes unless it is a
    # mapping with a known ``type`` and a string ``timestamp``.
    if not isinstance(obj, dict):
        return True
    if obj.get("type") not in MESSAGE_TYPES_SET:
        return True
    return False


@pytest.mark.property
@given(payload=st.binary(min_size=0, max_size=128).filter(_is_definitely_malformed_bytes))
@settings(max_examples=100, deadline=None)
def test_random_bytes_raise_protocol_error(payload: bytes) -> None:
    """Validates: Requirements 4.4, 14.3

    Arbitrary byte blobs that are not a valid envelope must raise
    ``ProtocolError`` from ``decode``.
    """
    with pytest.raises(ProtocolError):
        decode(payload)


@pytest.mark.property
@given(text=st.text(min_size=0, max_size=128).filter(
    # Reject the rare case where Hypothesis stumbled on a valid envelope.
    lambda s: _is_definitely_malformed_bytes(s.encode("utf-8", errors="replace"))
))
@settings(max_examples=100, deadline=None)
def test_random_strings_raise_protocol_error(text: str) -> None:
    """Validates: Requirements 4.4, 14.3

    String payloads that aren't valid JSON envelopes must raise
    ``ProtocolError``.
    """
    with pytest.raises(ProtocolError):
        decode(text)


# ---------------------------------------------------------------------------
# Family 2: JSON object missing the ``type`` field
# ---------------------------------------------------------------------------

# Generate dicts that intentionally omit the ``type`` key. The codec also
# rejects unexpected envelope keys, so we limit the keys to the legitimate
# envelope fields minus ``type`` to make the missing-type signal clean.
_envelope_without_type = st.fixed_dictionaries(
    {},
    optional={
        "data": st.dictionaries(st.text(min_size=1, max_size=8), st.integers(), max_size=4),
        "timestamp": st.just(_VALID_TIMESTAMP),
    },
)


@pytest.mark.property
@given(envelope=_envelope_without_type)
@settings(max_examples=50, deadline=None)
def test_missing_type_raises_protocol_error(envelope: dict[str, Any]) -> None:
    """Validates: Requirements 4.4, 14.3

    A JSON object without a ``type`` field must raise ``ProtocolError``.
    """
    assert "type" not in envelope  # sanity check on the strategy
    with pytest.raises(ProtocolError):
        decode(json.dumps(envelope))
    # Also verify the dict-input branch of decode covers the same case.
    with pytest.raises(ProtocolError):
        decode(envelope)


# ---------------------------------------------------------------------------
# Family 3: unknown message ``type``
# ---------------------------------------------------------------------------

_unknown_type_strategy = st.text(
    alphabet=st.characters(blacklist_categories=("Cs", "Cc")),
    min_size=1,
    max_size=32,
).filter(lambda s: s not in MESSAGE_TYPES_SET)


@pytest.mark.property
@given(unknown_type=_unknown_type_strategy)
@settings(max_examples=75, deadline=None)
def test_unknown_type_raises_protocol_error(unknown_type: str) -> None:
    """Validates: Requirements 4.4, 14.3

    An envelope whose ``type`` is not in the catalogue must raise.
    """
    envelope = {
        "type": unknown_type,
        "data": {},
        "timestamp": _VALID_TIMESTAMP,
    }
    with pytest.raises(ProtocolError):
        decode(json.dumps(envelope))


@pytest.mark.property
@given(non_string_type=st.one_of(
    st.integers(),
    st.floats(allow_nan=False, allow_infinity=False),
    st.booleans(),
    st.none(),
    st.lists(st.integers(), max_size=3),
))
@settings(max_examples=30, deadline=None)
def test_non_string_type_raises_protocol_error(non_string_type: Any) -> None:
    """Validates: Requirements 4.4, 14.3

    A non-string ``type`` value still violates the protocol.
    """
    envelope = {
        "type": non_string_type,
        "data": {},
        "timestamp": _VALID_TIMESTAMP,
    }
    with pytest.raises(ProtocolError):
        decode(json.dumps(envelope))


# ---------------------------------------------------------------------------
# Family 4: schema-violating ``data``
# ---------------------------------------------------------------------------

# Every realtime message type in the catalogue defines an
# ``additionalProperties: false`` schema, so injecting an unknown field
# (or omitting required fields entirely) reliably triggers a schema
# violation. We exhaustively enumerate the message types via
# ``st.sampled_from`` so every type contributes to the property.

_BOGUS_FIELD_NAME = "__definitely_not_in_any_schema__"


@pytest.mark.property
@given(
    msg_type=st.sampled_from(MESSAGE_TYPES),
    extra_value=st.one_of(
        st.integers(), st.text(max_size=8), st.lists(st.integers(), max_size=3)
    ),
)
@settings(
    max_examples=75,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_schema_violation_raises_protocol_error(
    msg_type: str, extra_value: Any
) -> None:
    """Validates: Requirements 4.4, 14.3

    For every catalogued message type, injecting a field that is not in
    the type's schema (which sets ``additionalProperties: false``) must
    cause ``decode`` to raise ``ProtocolError``.
    """
    envelope = {
        "type": msg_type,
        "data": {_BOGUS_FIELD_NAME: extra_value},
        "timestamp": _VALID_TIMESTAMP,
    }
    with pytest.raises(ProtocolError):
        decode(json.dumps(envelope))


@pytest.mark.property
@given(
    msg_type=st.sampled_from(MESSAGE_TYPES),
    bogus_data=st.one_of(
        st.integers(),
        st.text(max_size=16),
        st.booleans(),
        st.lists(st.integers(), max_size=3),
    ),
)
@settings(max_examples=50, deadline=None)
def test_non_object_data_raises_protocol_error(
    msg_type: str, bogus_data: Any
) -> None:
    """Validates: Requirements 4.4, 14.3

    The ``data`` field must be a JSON object. Any non-object value
    (string, integer, list, boolean) violates the schema and must raise.
    """
    envelope = {
        "type": msg_type,
        "data": bogus_data,
        "timestamp": _VALID_TIMESTAMP,
    }
    with pytest.raises(ProtocolError):
        decode(json.dumps(envelope))


# ---------------------------------------------------------------------------
# Family 5: unparseable ``timestamp``
# ---------------------------------------------------------------------------

# Strings that ``datetime.fromisoformat`` cannot parse. We deliberately
# exclude anything that even resembles ISO-8601 by filtering out strings
# that happen to roundtrip through ``datetime.fromisoformat`` after the
# codec's ``Z`` -> ``+00:00`` substitution.
def _is_unparseable_timestamp(s: str) -> bool:
    from datetime import datetime

    candidate = s[:-1] + "+00:00" if s.endswith("Z") else s
    try:
        datetime.fromisoformat(candidate)
    except ValueError:
        return True
    return False


_unparseable_ts_strategy = st.text(
    alphabet=st.characters(blacklist_categories=("Cs", "Cc")),
    min_size=0,
    max_size=32,
).filter(_is_unparseable_timestamp)


@pytest.mark.property
@given(
    msg_type=st.sampled_from(("heartbeat", "unlock", "force_fullscreen", "logout_request")),
    bad_timestamp=_unparseable_ts_strategy,
)
@settings(max_examples=75, deadline=None)
def test_unparseable_timestamp_raises_protocol_error(
    msg_type: str, bad_timestamp: str
) -> None:
    """Validates: Requirements 4.4, 14.3

    For message types whose ``data`` schema accepts ``{}``, an envelope
    with an unparseable ``timestamp`` must raise ``ProtocolError`` even
    though every other field is well-formed.
    """
    envelope = {
        "type": msg_type,
        "data": {},
        "timestamp": bad_timestamp,
    }
    with pytest.raises(ProtocolError):
        decode(json.dumps(envelope))


@pytest.mark.property
@given(non_string_ts=st.one_of(
    st.integers(),
    st.floats(allow_nan=False, allow_infinity=False),
    st.booleans(),
    st.none(),
    st.lists(st.integers(), max_size=3),
))
@settings(max_examples=30, deadline=None)
def test_non_string_timestamp_raises_protocol_error(non_string_ts: Any) -> None:
    """Validates: Requirements 4.4, 14.3

    The codec requires ``timestamp`` to be a string; any non-string
    value (including ``null``) must raise.
    """
    envelope = {
        "type": "heartbeat",
        "data": {},
        "timestamp": non_string_ts,
    }
    with pytest.raises(ProtocolError):
        decode(json.dumps(envelope))


# ---------------------------------------------------------------------------
# Sanity: a well-formed envelope still decodes successfully
# ---------------------------------------------------------------------------
# Acts as a regression guard: if a future change broke ``decode`` for
# valid input the malformed-payload tests above would still pass, so we
# pin a positive-path example here to make the intent unambiguous.


def test_valid_envelope_decodes_successfully() -> None:
    """A canonical heartbeat envelope must still round-trip without error."""
    payload = encode(Message(type="heartbeat", data={}, timestamp=_VALID_TIMESTAMP))
    msg = decode(payload)
    assert msg.type == "heartbeat"
    assert dict(msg.data) == {}
    assert msg.timestamp == _VALID_TIMESTAMP
