"""Realtime protocol envelope dataclass.

This module defines the wire-format envelope used for every realtime
message exchanged between the client and the server (Req 4.3, 14.1,
14.4). The set of valid ``type`` strings is enumerated in
``shared.constants.message_types``; the per-type ``data`` payload is
validated against the JSON Schemas under ``shared/protocol/schemas/``
by the protocol codec.

The envelope is intentionally minimal: ``type``, ``data``,
``timestamp``. The dataclass is frozen so that messages produced by
``decode`` are safe to share across coroutines without defensive
copies.

Note
----
There is also a legacy ``shared.protocol.message`` (singular) module
that defines a different, mutable ``Message`` plus a ``MessageBuilder``
used by the old client/server. That module is preserved for
backwards compatibility while callers are migrated to this new
realtime envelope.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class Message:
    """Realtime protocol envelope (Req 4.3, 14.1, 14.4).

    Attributes
    ----------
    type:
        One of the message type strings in
        ``shared.constants.message_types.MESSAGE_TYPES``. Validation of
        the value is performed by the codec.
    data:
        Type-specific payload. Validated against the JSON Schema for
        ``type`` by the codec. Must be a mapping (typically a ``dict``);
        an empty mapping is valid for message types whose schema
        declares no required fields.
    timestamp:
        ISO-8601 UTC timestamp produced by the sender, e.g.
        ``"2026-01-31T12:34:56.789Z"``. The codec is responsible for
        format validation.
    """

    type: str
    data: Mapping[str, Any]
    timestamp: str

    def __post_init__(self) -> None:
        # Defensive: ensure ``data`` is a mapping even when the caller
        # passes a plain ``dict``. We do not deep-copy because the
        # dataclass is frozen and the public contract is read-only
        # access to ``data`` from this side; senders are expected not
        # to mutate the dict after construction.
        if not isinstance(self.type, str):
            raise TypeError("Message.type must be a string")
        if not isinstance(self.timestamp, str):
            raise TypeError("Message.timestamp must be a string")
        if not isinstance(self.data, Mapping):
            raise TypeError("Message.data must be a mapping")
        # Wrap in ``MappingProxyType`` so downstream code cannot mutate
        # the payload through the ``Message`` reference.
        if not isinstance(self.data, MappingProxyType):
            object.__setattr__(self, "data", MappingProxyType(dict(self.data)))


__all__ = ["Message"]
