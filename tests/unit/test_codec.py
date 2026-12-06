"""Unit tests for ``shared.protocol.codec``.

Covers the example-level surface of the codec: round-trip,
missing/unknown ``type``, schema violation, malformed timestamp,
and ``bytes`` input. Property-level coverage of the round-trip and
error-path universes lives in tasks 2.3 / 2.4.
"""

from __future__ import annotations

import json

import pytest

from shared.protocol.codec import decode, encode
from shared.protocol.errors import ProtocolError
from shared.protocol.messages import Message


pytestmark = pytest.mark.unit


# A fixed timestamp so tests do not depend on wall-clock time.
TS = "2026-01-31T12:34:56.789Z"


def _login_request() -> Message:
    return Message(
        type="login_request",
        data={"username": "alice", "password": "hunter2"},
        timestamp=TS,
    )


# ---------------------------------------------------------------------------
# Round-trip
# ---------------------------------------------------------------------------


def test_encode_decode_round_trip_preserves_message():
    msg = _login_request()
    wire = encode(msg)
    restored = decode(wire)
    assert restored.type == msg.type
    assert dict(restored.data) == dict(msg.data)
    assert restored.timestamp == msg.timestamp


def test_encode_returns_sorted_top_level_keys():
    wire = encode(_login_request())
    parsed = json.loads(wire)
    assert list(parsed.keys()) == ["data", "timestamp", "type"]


def test_encode_dict_input_fills_timestamp_when_missing():
    wire = encode(
        {
            "type": "heartbeat",
            "data": {},
        }
    )
    parsed = json.loads(wire)
    # ISO-8601 UTC with the trailing ``Z`` suffix.
    assert parsed["timestamp"].endswith("Z")
    assert parsed["type"] == "heartbeat"
    assert parsed["data"] == {}


def test_decode_accepts_dict_payload():
    parsed = json.loads(encode(_login_request()))
    restored = decode(parsed)
    assert restored.type == "login_request"
    assert dict(restored.data) == {"username": "alice", "password": "hunter2"}


def test_decode_accepts_bytes_payload():
    wire = encode(_login_request()).encode("utf-8")
    restored = decode(wire)
    assert restored.type == "login_request"
    assert restored.timestamp == TS


# ---------------------------------------------------------------------------
# Error paths
# ---------------------------------------------------------------------------


def test_decode_missing_type_raises():
    payload = json.dumps({"data": {}, "timestamp": TS})
    with pytest.raises(ProtocolError, match="missing message type"):
        decode(payload)


def test_decode_unknown_type_raises():
    payload = json.dumps(
        {"type": "definitely_not_real", "data": {}, "timestamp": TS}
    )
    with pytest.raises(ProtocolError, match="unknown message type"):
        decode(payload)


def test_decode_schema_violation_raises():
    # ``login_request`` requires both ``username`` and ``password``.
    payload = json.dumps(
        {
            "type": "login_request",
            "data": {"username": "alice"},
            "timestamp": TS,
        }
    )
    with pytest.raises(ProtocolError, match="schema violation"):
        decode(payload)


def test_decode_unparseable_timestamp_raises():
    payload = json.dumps(
        {
            "type": "heartbeat",
            "data": {},
            "timestamp": "not-a-real-time",
        }
    )
    with pytest.raises(ProtocolError, match="unparseable timestamp"):
        decode(payload)


def test_decode_missing_timestamp_raises():
    payload = json.dumps({"type": "heartbeat", "data": {}})
    with pytest.raises(ProtocolError, match="missing timestamp"):
        decode(payload)


def test_decode_invalid_json_raises():
    with pytest.raises(ProtocolError, match="not valid JSON"):
        decode("{not json")


def test_decode_extra_envelope_field_raises():
    payload = json.dumps(
        {
            "type": "heartbeat",
            "data": {},
            "timestamp": TS,
            "stowaway": True,
        }
    )
    with pytest.raises(ProtocolError, match="unexpected envelope fields"):
        decode(payload)


def test_encode_unknown_type_raises():
    with pytest.raises(ProtocolError, match="unknown message type"):
        encode({"type": "nope", "data": {}, "timestamp": TS})


def test_encode_schema_violation_raises():
    with pytest.raises(ProtocolError, match="schema violation"):
        encode(
            {
                "type": "login_request",
                "data": {"username": "alice"},  # missing password
                "timestamp": TS,
            }
        )


def test_encode_missing_type_raises():
    with pytest.raises(ProtocolError, match="missing message type"):
        encode({"data": {}, "timestamp": TS})
