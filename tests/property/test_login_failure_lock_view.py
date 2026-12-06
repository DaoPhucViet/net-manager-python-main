"""Property test: login failure keeps the Client_App on the lock screen.

Covers task 10.9 of the ``game-cafe-system-revamp`` spec.

**Property 12: Login failure remains on lock screen**

For any failure reason returned by :class:`AuthService`, after applying a
``login_response`` with ``ok=False`` to a fresh :class:`ClientState`:

* ``state.view`` remains ``"LOCK"``;
* ``state.customer`` remains ``None``;
* the server-driven session figures (``elapsed_minutes`` and
  ``remaining_balance``) are unchanged from their pre-call values.

The mutation under test lives in
:meth:`client.app.models.client_state.ClientState.apply_login_response`.
The test exercises the model directly (not the Qt view) because Property 13
already proves that views render only what the model holds.

**Validates: Requirements 7.2**
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Mapping

import pytest
from hypothesis import given, strategies as st

from client.app.models.client_state import ClientState


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# ``Auth_Service`` returns a free-form ``reason`` string for every failure
# (see ``CustomerAuthResult.reason`` in design.md and the ``login_response``
# entry in the realtime message catalogue).  Generate arbitrary unicode,
# including the empty string and ``None``, to cover every shape the wire
# protocol allows.
_reasons = st.one_of(
    st.none(),
    st.text(min_size=0, max_size=80),
)

# Build extra fields that a buggy or future server might tack onto a failure
# response.  ``apply_login_response`` must ignore them when ``ok=False``;
# generating them at random is what turns this into a true property.
_extra_keys = st.sampled_from(
    ["maphien", "makhachhang", "hoten", "sodu", "dongiagio", "server_time"]
)
_extra_values = st.one_of(
    st.none(),
    st.integers(min_value=-10_000, max_value=10_000),
    st.text(min_size=0, max_size=20),
    st.decimals(allow_nan=False, allow_infinity=False, places=2,
                min_value=Decimal("-1000"), max_value=Decimal("1000"))
    .map(str),
)


@st.composite
def _failure_login_response(draw: st.DrawFn) -> Mapping[str, Any]:
    """Generate a ``login_response`` payload with ``ok=False``."""
    payload: dict[str, Any] = {"ok": False}
    reason = draw(_reasons)
    if reason is not None:
        payload["reason"] = reason
    # Sprinkle in 0..3 unrelated keys to ensure the failure branch ignores
    # them; the server is not supposed to send these alongside ``ok=False``
    # but the client must not be fooled if it ever does.
    extras = draw(st.dictionaries(_extra_keys, _extra_values, max_size=3))
    payload.update(extras)
    return payload


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------


@given(payload=_failure_login_response())
def test_failed_login_keeps_lock_view_and_no_customer(
    payload: Mapping[str, Any],
) -> None:
    """For any failure ``login_response``, the lock screen stays active."""
    state = ClientState()
    # Pre-conditions: a fresh ``ClientState`` boots into ``LOCK`` with no
    # customer (Requirement 2.1).  Capture the session figures so we can
    # assert the failure path leaves them untouched.
    assert state.view == "LOCK"
    assert state.customer is None
    elapsed_before = state.elapsed_minutes
    balance_before = state.remaining_balance

    state.apply_login_response(payload)

    assert state.view == "LOCK"
    assert state.customer is None
    assert state.is_logged_in() is False
    # The failure branch must not silently advance the session counters.
    assert state.elapsed_minutes == elapsed_before
    assert state.remaining_balance == balance_before
