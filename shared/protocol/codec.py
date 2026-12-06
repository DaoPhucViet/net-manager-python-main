"""Realtime protocol codec (encode/decode).

Single source of truth for the realtime message wire format
(Req 4.3, 4.4, 14.1, 14.2, 14.3, 14.4).

The codec is responsible for:

* Serialising a :class:`shared.protocol.messages.Message` (or a plain
  ``dict`` shaped like one) to a UTF-8 JSON string with sorted keys
  and an ISO-8601 UTC timestamp.
* Parsing a JSON string, ``bytes`` payload, or ``dict`` (Socket.IO
  already parses JSON before handing the value to the dispatcher) and
  validating the ``data`` payload against the JSON Schema for the
  declared ``type``.
* Raising :class:`shared.protocol.errors.ProtocolError` on every
  deviation: missing ``type``, unknown ``type``, missing or
  unparseable ``timestamp``, malformed envelope, unparseable JSON, or
  any JSON-Schema validation failure.

Schemas live in ``shared/protocol/schemas/<type>.json`` and are
loaded lazily on first use; their compiled
:class:`jsonschema.Draft202012Validator` instances are cached in a
module-level dict so the hot path stays cheap.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from importlib import resources
from typing import Any, Mapping, Union

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError

from shared.constants.message_types import MESSAGE_TYPES_SET
from shared.protocol.errors import ProtocolError
from shared.protocol.messages import Message

# Module-level cache of compiled validators, keyed by message type.
# Populated lazily on first ``encode`` / ``decode`` call for a given
# type. Re-using the validator avoids re-parsing the schema document
# and re-walking jsonschema's internal reference graph on every call.
_VALIDATOR_CACHE: dict[str, Draft202012Validator] = {}

# Top-level fields permitted on the wire envelope (Req 4.3).
_ENVELOPE_FIELDS: frozenset[str] = frozenset({"type", "data", "timestamp"})

__all__ = ["encode", "decode", "validate_data"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _utc_now_iso() -> str:
    """Return the current UTC time as an ISO-8601 string ending in ``Z``.

    Python's :meth:`datetime.isoformat` emits ``+00:00`` for a
    ``timezone.utc`` instance; the wire format used by the dashboard
    expects the shorter ``Z`` suffix so the two are reconciled here.
    """

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _validate_timestamp(ts: Any) -> None:
    """Raise :class:`ProtocolError` if ``ts`` is not parseable ISO-8601."""

    if not isinstance(ts, str):
        raise ProtocolError(
            f"timestamp must be a string, got {type(ts).__name__}"
        )
    # ``datetime.fromisoformat`` handles ``Z`` natively from Python
    # 3.11 onwards, but we strip it for parity with older interpreters
    # that may run the same client code.
    parsed = ts[:-1] + "+00:00" if ts.endswith("Z") else ts
    try:
        datetime.fromisoformat(parsed)
    except ValueError as exc:
        raise ProtocolError(f"unparseable timestamp: {ts!r}") from exc


def _load_validator(msg_type: str) -> Draft202012Validator:
    """Return the cached :class:`Draft202012Validator` for ``msg_type``.

    The schema document is read from ``shared/protocol/schemas`` via
    :mod:`importlib.resources` so the package keeps working when
    installed as a zipped wheel.
    """

    cached = _VALIDATOR_CACHE.get(msg_type)
    if cached is not None:
        return cached

    if msg_type not in MESSAGE_TYPES_SET:
        raise ProtocolError(f"unknown message type: {msg_type!r}")

    try:
        schema_text = (
            resources.files("shared.protocol.schemas")
            .joinpath(f"{msg_type}.json")
            .read_text(encoding="utf-8")
        )
    except FileNotFoundError as exc:  # pragma: no cover - defensive
        raise ProtocolError(
            f"no schema document found for message type {msg_type!r}"
        ) from exc

    try:
        schema = json.loads(schema_text)
    except json.JSONDecodeError as exc:  # pragma: no cover - defensive
        raise ProtocolError(
            f"schema document for {msg_type!r} is not valid JSON: {exc.msg}"
        ) from exc

    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:  # pragma: no cover - defensive
        raise ProtocolError(
            f"schema for {msg_type!r} is not a valid Draft 2020-12 document: "
            f"{exc.message}"
        ) from exc

    validator = Draft202012Validator(schema)
    _VALIDATOR_CACHE[msg_type] = validator
    return validator


def _coerce_data(data: Any, msg_type: str) -> dict[str, Any]:
    """Return a plain ``dict`` copy of ``data`` for schema validation."""

    if data is None:
        return {}
    if isinstance(data, Mapping):
        return dict(data)
    raise ProtocolError(
        f"data must be a JSON object for {msg_type!r}, "
        f"got {type(data).__name__}"
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def encode(msg: Union[Message, Mapping[str, Any]]) -> str:
    """Serialise ``msg`` to a canonical UTF-8 JSON string.

    Parameters
    ----------
    msg:
        Either a :class:`Message` envelope or a mapping with the same
        shape (``type``, ``data``, optional ``timestamp``). When the
        timestamp is missing on a mapping input, the current UTC time
        is used.

    Returns
    -------
    str
        A JSON string with sorted keys and exactly the top-level
        fields ``{type, data, timestamp}``.

    Raises
    ------
    ProtocolError
        On unknown ``type``, missing ``type``, schema violation, or
        unparseable timestamp.
    """

    if isinstance(msg, Message):
        msg_type = msg.type
        data = dict(msg.data)
        ts = msg.timestamp
    elif isinstance(msg, Mapping):
        if "type" not in msg:
            raise ProtocolError("missing message type")
        msg_type = msg["type"]
        data = _coerce_data(msg.get("data"), str(msg.get("type")))
        ts_raw = msg.get("timestamp")
        ts = ts_raw if isinstance(ts_raw, str) and ts_raw else _utc_now_iso()
    else:
        raise ProtocolError(
            f"cannot encode object of type {type(msg).__name__}"
        )

    if not isinstance(msg_type, str) or msg_type not in MESSAGE_TYPES_SET:
        raise ProtocolError(f"unknown message type: {msg_type!r}")

    _validate_timestamp(ts)

    validator = _load_validator(msg_type)
    try:
        validator.validate(data)
    except ValidationError as exc:
        raise ProtocolError(
            f"schema violation for {msg_type!r}: {exc.message}"
        ) from exc

    envelope: dict[str, Any] = {"type": msg_type, "data": data, "timestamp": ts}
    return json.dumps(
        envelope,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )


def decode(
    payload: Union[str, bytes, bytearray, Mapping[str, Any]],
) -> Message:
    """Parse and validate ``payload`` and return a :class:`Message`.

    Parameters
    ----------
    payload:
        Either a JSON string, a UTF-8 ``bytes`` / ``bytearray`` blob,
        or an already-parsed mapping (Socket.IO often hands the
        dispatcher a Python ``dict`` directly).

    Returns
    -------
    Message
        A frozen envelope whose ``data`` payload has been validated
        against the JSON Schema for its ``type``.

    Raises
    ------
    ProtocolError
        On unparseable JSON, missing ``type``, unknown ``type``,
        missing or unparseable ``timestamp``, or any schema violation.
    """

    if isinstance(payload, (bytes, bytearray)):
        try:
            payload = bytes(payload).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ProtocolError("payload is not valid UTF-8") from exc

    if isinstance(payload, str):
        try:
            obj = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise ProtocolError(
                f"payload is not valid JSON: {exc.msg}"
            ) from exc
    elif isinstance(payload, Mapping):
        obj = dict(payload)
    else:
        raise ProtocolError(
            f"cannot decode object of type {type(payload).__name__}"
        )

    if not isinstance(obj, Mapping):
        raise ProtocolError(
            f"decoded payload must be a JSON object, got {type(obj).__name__}"
        )

    extra = set(obj.keys()) - _ENVELOPE_FIELDS
    if extra:
        raise ProtocolError(
            f"unexpected envelope fields: {sorted(extra)!r}"
        )

    if "type" not in obj:
        raise ProtocolError("missing message type")

    msg_type = obj["type"]
    if not isinstance(msg_type, str) or msg_type not in MESSAGE_TYPES_SET:
        raise ProtocolError(f"unknown message type: {msg_type!r}")

    if "timestamp" not in obj:
        raise ProtocolError(f"missing timestamp for {msg_type!r}")
    ts = obj["timestamp"]
    _validate_timestamp(ts)

    data = _coerce_data(obj.get("data"), msg_type)

    validator = _load_validator(msg_type)
    try:
        validator.validate(data)
    except ValidationError as exc:
        raise ProtocolError(
            f"schema violation for {msg_type!r}: {exc.message}"
        ) from exc

    return Message(type=msg_type, data=data, timestamp=ts)


def validate_data(msg_type: str, data: Any) -> dict[str, Any]:
    """Validate ``data`` against the JSON Schema for ``msg_type``.

    Used by Socket.IO namespace handlers (which receive an
    already-parsed ``data`` payload, no envelope) to enforce the
    protocol contract on inbound messages.

    Parameters
    ----------
    msg_type:
        One of :data:`shared.constants.message_types.MESSAGE_TYPES`.
    data:
        Mapping (or ``None``) carrying the message-specific payload.

    Returns
    -------
    dict
        A plain ``dict`` copy of the validated payload (suitable for
        further mutation by the caller).

    Raises
    ------
    ProtocolError
        On unknown ``msg_type`` or any JSON-Schema validation failure.
    """

    if not isinstance(msg_type, str) or msg_type not in MESSAGE_TYPES_SET:
        raise ProtocolError(f"unknown message type: {msg_type!r}")

    payload = _coerce_data(data, msg_type)
    validator = _load_validator(msg_type)
    try:
        validator.validate(payload)
    except ValidationError as exc:
        raise ProtocolError(
            f"schema violation for {msg_type!r}: {exc.message}"
        ) from exc
    return payload
