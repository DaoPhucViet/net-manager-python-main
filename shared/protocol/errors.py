"""Realtime protocol error types.

Defines :class:`ProtocolError`, raised by the protocol codec
(``shared.protocol.codec``) whenever a payload deviates from the
documented JSON Schema for its declared ``type``: missing ``type``,
unknown ``type``, schema violation, malformed envelope, or
unparseable timestamp.

Inheriting from :class:`ValueError` keeps backwards compatibility with
callers that broadly catch ``ValueError`` while still allowing the
dispatcher to recognise protocol-level failures specifically.
"""

from __future__ import annotations


class ProtocolError(ValueError):
    """Raised when a realtime message fails protocol validation.

    The exception message must be descriptive enough for the caller to
    record a meaningful ``INVALID_MESSAGE`` entry in
    ``NHATKYHETHONG`` (Req 14.3, 4.4). Callers SHOULD include the
    declared message ``type`` (when known) and the validator's reason.
    """

    __slots__ = ()
