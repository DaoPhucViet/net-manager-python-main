"""No-leak filter for outbound ``/client`` Socket.IO messages (task 8.9).

Requirement 13.3 forbids the server from leaking raw ``BANGGIA`` rows or
any price-shaped value to ``Client_App`` instances. The only two
price-derived values the client is ever allowed to see are:

* ``dongiagio`` inside ``login_response`` (the rate frozen for the session).
* ``remaining_balance`` inside ``playtime_update`` (a derived value, not a
  ``BANGGIA`` column, but treated as price-shaped because it carries the
  result of applying that rate to ``KHACHHANG.SODU``).

Property 29 states this guarantee universally. We enforce it at the
single choke point through which every outbound ``/client`` payload
passes: :meth:`RealtimeServer.emit_to_machine` and
:meth:`RealtimeServer.emit_to_customer`. Every other emit path
(``emit_to_operators``) is allowed to see ``BANGGIA`` fields because
those are precisely what Operators manage on the dashboard.

Design notes
------------
* The check is structural (key names) rather than value-based — it is
  cheap (O(N) over the keys), deterministic, and impossible to bypass
  with crafted floats.
* The check walks nested ``dict`` and list-of-dict payloads as well, so
  a service cannot smuggle ``{"price": {"dongiagio": ...}}`` past the
  guard by burying the field under another key.
* Key matching is case-insensitive. Both ``DONGIAGIO`` and ``dongiagio``
  are treated as the same logical field. This matches the JSON schema
  layer which normalises keys to lower-case before validation.
* Raising :class:`LeakError` (a ``ValueError`` subclass) makes the bug
  show up immediately as an unhandled exception in the calling service
  rather than silently shipping data to a customer.
"""
from __future__ import annotations

from typing import Any, Dict, FrozenSet, Mapping, Set


# ---------------------------------------------------------------------------
# Public errors
# ---------------------------------------------------------------------------
class LeakError(ValueError):
    """Raised when a ``/client`` payload would leak a forbidden field.

    The exception message identifies the event, the offending field name
    and the path inside the payload where it was found. We deliberately
    inherit from ``ValueError`` (not ``RuntimeError``) so callers can
    treat it the same way as any other malformed-input error.
    """


# ---------------------------------------------------------------------------
# Field catalogue
# ---------------------------------------------------------------------------
# Every column name that appears on the ``BANGGIA`` table, normalised to
# lower-case. Any of these keys appearing in an outbound ``/client``
# payload is suspicious unless explicitly allowlisted for that event.
BANGGIA_COLUMNS: FrozenSet[str] = frozenset(
    {
        "mabanggia",
        "tenbanggia",
        "loaimay",
        "loaingay",
        "giobatdau",
        "gioketthuc",
        "dongiagio",
        "trangthai",
    }
)

# ``remaining_balance`` is a derived value, not a ``BANGGIA`` column, but
# it is treated as price-shaped because it is the only other price-related
# value the client is allowed to observe. Folding it into the same guard
# keeps the rule expressible as "no price-shaped value outside its
# allowed event".
PRICE_SHAPED_FIELDS: FrozenSet[str] = BANGGIA_COLUMNS | frozenset(
    {"remaining_balance"}
)


# Mapping of ``event_type`` -> set of price-shaped field names that may
# legitimately appear in that event's ``data`` payload. Any field in
# :data:`PRICE_SHAPED_FIELDS` that is NOT listed here for the given event
# triggers :class:`LeakError`.
#
# This is the canonical allowlist the task description mandates:
#
#   ALLOWED_BANGGIA_FIELDS_PER_EVENT = {
#       'login_response': {'dongiagio'},
#       'playtime_update': {'remaining_balance'},
#       ...
#   }
ALLOWED_BANGGIA_FIELDS_PER_EVENT: Mapping[str, FrozenSet[str]] = {
    "login_response": frozenset({"dongiagio"}),
    "playtime_update": frozenset({"remaining_balance"}),
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def assert_no_leak(event_type: str, data: Any) -> None:
    """Raise :class:`LeakError` if ``data`` would leak a forbidden field.

    Parameters
    ----------
    event_type:
        The Socket.IO event name about to be emitted (e.g.
        ``"login_response"``, ``"notification"``).
    data:
        The payload that would be emitted as the event's ``data``
        argument. May be ``None``, a ``Mapping`` or a list of mappings.
        Any other shape passes through untouched — only structured
        objects can carry a forbidden key.

    Behaviour
    ---------
    * ``None`` payloads pass.
    * Non-mapping, non-list payloads pass (a bare string cannot leak
      ``BANGGIA`` rows by definition).
    * Mappings and lists are walked recursively; the first forbidden
      key encountered raises :class:`LeakError`.
    """
    if data is None:
        return
    allowed = ALLOWED_BANGGIA_FIELDS_PER_EVENT.get(event_type, frozenset())
    _walk(event_type, data, allowed, path="data")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
def _walk(
    event_type: str,
    node: Any,
    allowed: FrozenSet[str],
    *,
    path: str,
) -> None:
    """Depth-first walk that flags any disallowed price-shaped key."""
    if isinstance(node, Mapping):
        for raw_key, value in node.items():
            key_lower = str(raw_key).lower()
            if key_lower in PRICE_SHAPED_FIELDS and key_lower not in allowed:
                raise LeakError(
                    f"Event {event_type!r} would leak field "
                    f"{raw_key!r} at {path}.{raw_key}: this field is "
                    f"either a BANGGIA column or a price-shaped value "
                    f"and is not allow-listed for this event."
                )
            _walk(event_type, value, allowed, path=f"{path}.{raw_key}")
    elif isinstance(node, list):
        for index, item in enumerate(node):
            _walk(event_type, item, allowed, path=f"{path}[{index}]")
    # Scalars (str, int, float, bool, None, Decimal, datetime, ...) cannot
    # carry a forbidden *key* by themselves and so are accepted as-is.


__all__ = [
    "LeakError",
    "BANGGIA_COLUMNS",
    "PRICE_SHAPED_FIELDS",
    "ALLOWED_BANGGIA_FIELDS_PER_EVENT",
    "assert_no_leak",
]
