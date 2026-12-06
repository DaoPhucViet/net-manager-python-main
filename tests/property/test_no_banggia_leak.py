"""Property-based tests for the no-BANGGIA-leak guard.

Implements **Property 29: No BANGGIA fields leak to client** from the
``game-cafe-system-revamp`` design document.

Validates: Requirements 13.3

The property states that for any payload sent via
:meth:`RealtimeServer.emit_to_machine` or
:meth:`RealtimeServer.emit_to_customer`, no ``BANGGIA`` column may
appear in ``data`` outside its allowed event. The only two
price-shaped values the client is ever allowed to observe are:

* ``dongiagio`` inside ``login_response`` (the rate frozen for the
  session at start time), and
* ``remaining_balance`` inside ``playtime_update`` (the derived value
  emitted by :class:`BillingTimer`).

Hypothesis generates arbitrary nested payloads with random keys,
including ``BANGGIA`` columns at arbitrary depths and under arbitrary
parents, then asserts that
:func:`server.app.socket.leak_filter.assert_no_leak` enforces the
allowlist for every realtime message type.
"""
from __future__ import annotations

from typing import Any, Dict, List

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.socket.leak_filter import (
    ALLOWED_BANGGIA_FIELDS_PER_EVENT,
    BANGGIA_COLUMNS,
    PRICE_SHAPED_FIELDS,
    LeakError,
    assert_no_leak,
)
from shared.constants.message_types import MESSAGE_TYPES


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Arbitrary "innocent" key names that must never trigger the guard. We
# exclude every price-shaped field name so the generator cannot
# accidentally produce an allowlisted key when the test is asserting the
# negative (no leak) branch.
_SAFE_KEY_ALPHABET = "abcdefghijklmnopqrstuvwxyz_0123456789"
_safe_keys = st.text(
    alphabet=_SAFE_KEY_ALPHABET, min_size=1, max_size=12
).filter(lambda k: k.lower() not in PRICE_SHAPED_FIELDS)

# Any of the eight ``BANGGIA`` column names, in either lower- or
# upper-case to confirm the case-insensitive matching contract.
_banggia_keys = st.sampled_from(sorted(BANGGIA_COLUMNS)).flatmap(
    lambda k: st.sampled_from((k, k.upper(), k.capitalize()))
)

# Scalars that may appear as values inside a generated payload. Decimals
# and datetimes are not strictly necessary because the guard only walks
# keys, but a wider value space ensures that the recursion never trips
# on an unexpected leaf type.
_scalars = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-10_000, max_value=10_000),
    st.floats(allow_nan=False, allow_infinity=False, width=32),
    st.text(max_size=16),
)


def _payload_with_no_banggia() -> st.SearchStrategy[Any]:
    """Recursively generate a JSON-shaped value containing no BANGGIA keys."""
    return st.recursive(
        _scalars,
        lambda children: st.one_of(
            st.lists(children, max_size=4),
            st.dictionaries(_safe_keys, children, max_size=4),
        ),
        max_leaves=8,
    )


def _payload_with_at_least_one_banggia() -> st.SearchStrategy[Dict[str, Any]]:
    """Generate a mapping that is guaranteed to contain a BANGGIA key.

    The forbidden key may sit at the top level or be nested inside a
    sub-dict / list-of-dicts. The recursive walk in
    :func:`assert_no_leak` must catch it in every position.
    """
    return st.fixed_dictionaries(
        {"_banggia_key": _banggia_keys, "_banggia_value": _scalars}
    ).flatmap(_inject_banggia)


def _inject_banggia(seed: Dict[str, Any]) -> st.SearchStrategy[Dict[str, Any]]:
    """Build a payload that buries ``seed['_banggia_key']`` somewhere inside."""
    key: str = seed["_banggia_key"]
    value: Any = seed["_banggia_value"]

    inner_dict = st.dictionaries(_safe_keys, _scalars, max_size=3).map(
        lambda d: {**d, key: value}
    )

    # Three placement variants: top-level, nested in a sub-dict, nested
    # in a list of sub-dicts. Hypothesis chooses one per example.
    top_level = st.dictionaries(_safe_keys, _scalars, max_size=3).map(
        lambda d: {**d, key: value}
    )
    nested_dict = st.tuples(_safe_keys, inner_dict).map(
        lambda kv: {kv[0]: kv[1]}
    )
    nested_list = st.tuples(_safe_keys, st.lists(inner_dict, min_size=1, max_size=3)).map(
        lambda kv: {kv[0]: kv[1]}
    )
    return st.one_of(top_level, nested_dict, nested_list)


# Every realtime message type is a candidate for a leak check. The
# allowlist for each is read from
# :data:`ALLOWED_BANGGIA_FIELDS_PER_EVENT`.
_event_type = st.sampled_from(MESSAGE_TYPES)


# ---------------------------------------------------------------------------
# Property 29 (positive) — clean payloads always pass.
# ---------------------------------------------------------------------------


@given(event_type=_event_type, data=_payload_with_no_banggia())
@settings(
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
)
def test_clean_payload_never_triggers_leak(
    event_type: str, data: Any
) -> None:
    """Validates: Requirements 13.3

    A payload that contains zero ``BANGGIA`` columns must pass the
    guard for every realtime event type. The recursion must not raise
    on nested dicts, lists, or arbitrary scalar leaves.
    """
    # Should not raise for any event in the catalogue.
    assert_no_leak(event_type, data)


# ---------------------------------------------------------------------------
# Property 29 (negative) — any forbidden key, anywhere, on a non-allow-listed
# event must raise.
# ---------------------------------------------------------------------------


@given(
    event_type=_event_type,
    data=_payload_with_at_least_one_banggia(),
)
@settings(
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
)
def test_banggia_key_anywhere_raises_leak_error(
    event_type: str, data: Dict[str, Any]
) -> None:
    """Validates: Requirements 13.3

    For any payload that contains at least one ``BANGGIA`` column at
    any depth, :func:`assert_no_leak` must raise :class:`LeakError`
    unless that exact field is allowlisted for the chosen event type.
    """
    allowed = ALLOWED_BANGGIA_FIELDS_PER_EVENT.get(event_type, frozenset())

    # Walk the payload to find the lower-cased forbidden keys actually
    # present. If every present key is allowlisted for this event the
    # call is expected to pass; otherwise it must raise.
    present = _collect_price_shaped_keys(data)
    forbidden_present = present - allowed

    if forbidden_present:
        with pytest.raises(LeakError):
            assert_no_leak(event_type, data)
    else:
        # Every present key happens to be allowlisted for this event.
        assert_no_leak(event_type, data)


# ---------------------------------------------------------------------------
# Property 29 (allowlist exactness) — `dongiagio` only inside `login_response`,
# `remaining_balance` only inside `playtime_update`. Every other event
# rejects both fields.
# ---------------------------------------------------------------------------


@given(value=_scalars, other_event=_event_type)
@settings(max_examples=100, deadline=None)
def test_dongiagio_only_allowed_in_login_response(
    value: Any, other_event: str
) -> None:
    """Validates: Requirements 13.3

    ``dongiagio`` must pass on ``login_response`` and must raise on
    every other realtime event type.
    """
    payload = {"dongiagio": value}

    # Always allowed inside ``login_response``.
    assert_no_leak("login_response", payload)

    if other_event != "login_response":
        with pytest.raises(LeakError):
            assert_no_leak(other_event, payload)


@given(value=_scalars, other_event=_event_type)
@settings(max_examples=100, deadline=None)
def test_remaining_balance_only_allowed_in_playtime_update(
    value: Any, other_event: str
) -> None:
    """Validates: Requirements 13.3

    ``remaining_balance`` must pass on ``playtime_update`` and must
    raise on every other realtime event type.
    """
    payload = {"remaining_balance": value}

    assert_no_leak("playtime_update", payload)

    if other_event != "playtime_update":
        with pytest.raises(LeakError):
            assert_no_leak(other_event, payload)


# ---------------------------------------------------------------------------
# Property 29 (cross-allowlist) — even on `login_response`, BANGGIA columns
# *other than* `dongiagio` must still raise.
# ---------------------------------------------------------------------------


@given(
    column=st.sampled_from(
        sorted(BANGGIA_COLUMNS - {"dongiagio"})
    ),
    value=_scalars,
)
@settings(max_examples=80, deadline=None)
def test_other_banggia_columns_still_blocked_on_login_response(
    column: str, value: Any
) -> None:
    """Validates: Requirements 13.3

    The allowlist for ``login_response`` covers exactly ``dongiagio``;
    any other ``BANGGIA`` column smuggled into the same payload must
    still raise.
    """
    with pytest.raises(LeakError):
        assert_no_leak("login_response", {column: value})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _collect_price_shaped_keys(node: Any) -> set[str]:
    """Walk ``node`` and return every price-shaped key (lower-cased)."""
    found: set[str] = set()
    _collect_recurse(node, found)
    return found


def _collect_recurse(node: Any, sink: set[str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            key_lower = str(key).lower()
            if key_lower in PRICE_SHAPED_FIELDS:
                sink.add(key_lower)
            _collect_recurse(value, sink)
    elif isinstance(node, list):
        for item in node:
            _collect_recurse(item, sink)
