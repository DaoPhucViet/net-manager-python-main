"""Property test for the server-driven Client_App display.

Covers task 10.3 of the ``game-cafe-system-revamp`` spec.

**Property 13: Client display is server-driven**

For any sequence of inbound socket messages
(:py:meth:`ClientState.apply_playtime_update` and
:py:meth:`ClientState.apply_balance_update`), the rendered values in
:class:`client.app.models.client_state.ClientState` equal the most recent
values pushed by the server.  Equivalently, during any time interval in
which no inbound message arrives, ``elapsed_minutes`` and
``remaining_balance`` do not change.

This property protects Requirements 7.5 and 9.3: the client never derives
session figures locally - all of them flow exclusively from inbound
realtime messages emitted by ``Billing_Engine`` /
``Notification_Service``.

**Validates: Requirements 7.5, 9.3**
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Mapping, Tuple, Union

import pytest
from hypothesis import given, strategies as st

from client.app.models.client_state import ClientState, CustomerInfo


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# ``elapsed_minutes`` is a non-negative integer in the wire schema; values
# coming from the server are bounded by the realistic 24h cafe shift but we
# explore a wider range to guard against accidental coercion bugs.
_ELAPSED_MINUTES = st.integers(min_value=0, max_value=10_000)

# Negative ``elapsed_minutes`` are clamped to zero by the implementation
# (defensive coercion).  Hypothesis exercises that branch via the broader
# strategy below so the property still holds: the rendered value equals
# the *clamped* server value, which is the most recent state pushed.
_ELAPSED_MINUTES_INCL_NEG = st.integers(min_value=-1_000, max_value=10_000)

# ``remaining_balance`` arrives as a JSON number.  We generate it through
# the same coercion paths the production codec uses (str, int, Decimal,
# float) so the property covers every wire shape Socket.IO may surface.
_BALANCE_DECIMAL = st.decimals(
    min_value=Decimal("0"),
    max_value=Decimal("10000000"),
    allow_nan=False,
    allow_infinity=False,
    places=2,
)


def _balance_payloads() -> st.SearchStrategy[Union[Decimal, int, str, float]]:
    """Strategy for the wire-level shape of a balance value."""
    return st.one_of(
        _BALANCE_DECIMAL,
        st.integers(min_value=0, max_value=10_000_000),
        _BALANCE_DECIMAL.map(str),
        st.floats(
            min_value=0.0,
            max_value=10_000_000.0,
            allow_nan=False,
            allow_infinity=False,
            width=32,
        ),
    )


# An update event is a tagged tuple describing one inbound socket message.
# The property test applies the events to a fresh ``ClientState`` and
# checks that the resulting figures match the *last* event of each kind.
@dataclass(frozen=True)
class _PlaytimeEvent:
    elapsed_minutes: int
    remaining_balance: Union[Decimal, int, str, float]


@dataclass(frozen=True)
class _BalanceEvent:
    new_sodu: Union[Decimal, int, str, float]


_Event = Union[_PlaytimeEvent, _BalanceEvent]


_PLAYTIME_EVENT = st.builds(
    _PlaytimeEvent,
    elapsed_minutes=_ELAPSED_MINUTES_INCL_NEG,
    remaining_balance=_balance_payloads(),
)

_BALANCE_EVENT = st.builds(
    _BalanceEvent,
    new_sodu=_balance_payloads(),
)

_EVENT = st.one_of(_PLAYTIME_EVENT, _BALANCE_EVENT)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _expected_balance(value: Union[Decimal, int, str, float]) -> Decimal:
    """Mirror the coercion ``ClientState`` performs on balance payloads."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):  # pragma: no cover - bool excluded above
        return Decimal("0")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, str):
        try:
            return Decimal(value)
        except Exception:  # pragma: no cover - defensive parity
            return Decimal("0")
    return Decimal("0")


def _expected_elapsed(value: int) -> int:
    """Mirror the ``max(0, int(value))`` clamp in ``apply_playtime_update``."""
    return max(0, int(value))


def _apply(state: ClientState, event: _Event) -> None:
    if isinstance(event, _PlaytimeEvent):
        state.apply_playtime_update(
            {
                "elapsed_minutes": event.elapsed_minutes,
                "remaining_balance": event.remaining_balance,
            }
        )
        return
    if isinstance(event, _BalanceEvent):
        state.apply_balance_update({"new_sodu": event.new_sodu})
        return
    raise AssertionError(f"unhandled event type: {type(event)!r}")  # pragma: no cover


def _last_of_each_kind(
    events: list[_Event],
) -> Tuple[_PlaytimeEvent | None, _BalanceEvent | None]:
    last_playtime: _PlaytimeEvent | None = None
    last_balance: _BalanceEvent | None = None
    for event in events:
        if isinstance(event, _PlaytimeEvent):
            last_playtime = event
        else:
            last_balance = event
    return last_playtime, last_balance


def _fresh_logged_in_state() -> ClientState:
    """Build a ``ClientState`` representing an active session.

    The property is about session figures, so we begin from a state where
    a customer is bound and the panel is active.  Starting from the
    constructor default would be equivalent for the figures themselves
    but masks the (intentional) fact that ``apply_balance_update`` does
    not touch ``elapsed_minutes`` and vice versa.
    """
    state = ClientState()
    state.customer = CustomerInfo(makhachhang=1, hoten="Tester")
    state.elapsed_minutes = 0
    state.remaining_balance = Decimal("0")
    state.view = "PANEL"
    return state


# ---------------------------------------------------------------------------
# Properties
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(events=st.lists(_EVENT, min_size=0, max_size=40))
def test_displayed_values_equal_last_pushed(events: list[_Event]) -> None:
    """Rendered values equal the most recent server-pushed values.

    For any sequence of inbound ``playtime_update`` / ``balance_update``
    messages, after replaying them onto a fresh ``ClientState``:

    * ``elapsed_minutes`` equals the clamped value from the most recent
      ``playtime_update`` (or ``0`` if no such message arrived).
    * ``remaining_balance`` equals the coerced ``Decimal`` value from the
      most recent message of *either* kind, because both messages own
      that field per the design's realtime catalogue.
    """
    state = _fresh_logged_in_state()
    initial_elapsed = state.elapsed_minutes
    initial_balance = state.remaining_balance

    for event in events:
        _apply(state, event)

    last_playtime, last_balance = _last_of_each_kind(events)

    # ``elapsed_minutes`` is owned exclusively by ``playtime_update``.
    if last_playtime is None:
        assert state.elapsed_minutes == initial_elapsed
    else:
        assert state.elapsed_minutes == _expected_elapsed(last_playtime.elapsed_minutes)

    # ``remaining_balance`` is updated by *both* message kinds; whichever
    # arrived last wins.  Walk the sequence in reverse to find the most
    # recent message that carried a balance value.
    last_balance_event: _Event | None = None
    for event in reversed(events):
        if isinstance(event, (_PlaytimeEvent, _BalanceEvent)):
            last_balance_event = event
            break

    if last_balance_event is None:
        assert state.remaining_balance == initial_balance
    elif isinstance(last_balance_event, _PlaytimeEvent):
        assert state.remaining_balance == _expected_balance(
            last_balance_event.remaining_balance
        )
    else:
        assert state.remaining_balance == _expected_balance(
            last_balance_event.new_sodu
        )


@pytest.mark.property
@given(
    initial_elapsed=_ELAPSED_MINUTES,
    initial_balance=_BALANCE_DECIMAL,
)
def test_no_messages_means_no_change(
    initial_elapsed: int, initial_balance: Decimal
) -> None:
    """Without inbound messages, the displayed figures do not change.

    This is the time-invariance half of Property 13: any time interval in
    which the client receives no realtime message must leave
    ``elapsed_minutes`` and ``remaining_balance`` untouched.  We model
    "the passage of time without messages" as "constructing the state
    and not invoking any ``apply_*`` method".
    """
    state = _fresh_logged_in_state()
    state.elapsed_minutes = initial_elapsed
    state.remaining_balance = initial_balance

    # No ``apply_playtime_update`` / ``apply_balance_update`` calls here.
    # The mere existence of the state object - including reads through
    # ``snapshot`` and ``is_logged_in`` - must not advance the figures.
    snap_before = state.snapshot()
    _ = state.is_logged_in()
    snap_after = state.snapshot()

    assert snap_before.elapsed_minutes == initial_elapsed
    assert snap_before.remaining_balance == initial_balance
    assert snap_after.elapsed_minutes == initial_elapsed
    assert snap_after.remaining_balance == initial_balance
    assert state.elapsed_minutes == initial_elapsed
    assert state.remaining_balance == initial_balance


@pytest.mark.property
@given(
    prefix=st.lists(_EVENT, min_size=0, max_size=20),
    suffix=st.lists(_EVENT, min_size=0, max_size=20),
)
def test_only_messages_can_change_displayed_values(
    prefix: list[_Event], suffix: list[_Event]
) -> None:
    """Replaying the same prefix produces the same rendered figures.

    A pure server-driven model is deterministic in the message sequence:
    given two ``ClientState`` instances both fed the same ``prefix`` of
    messages, their ``elapsed_minutes`` / ``remaining_balance`` must be
    equal.  Adding a ``suffix`` to one of them must change those figures
    *only* when the suffix contains at least one of the two relevant
    message kinds.
    """
    state_a = _fresh_logged_in_state()
    state_b = _fresh_logged_in_state()

    for event in prefix:
        _apply(state_a, event)
        _apply(state_b, event)

    # Two replays of the same prefix yield identical session figures.
    assert state_a.elapsed_minutes == state_b.elapsed_minutes
    assert state_a.remaining_balance == state_b.remaining_balance

    figures_before: Tuple[int, Decimal] = (
        state_b.elapsed_minutes,
        state_b.remaining_balance,
    )

    for event in suffix:
        _apply(state_b, event)

    figures_after: Tuple[int, Decimal] = (
        state_b.elapsed_minutes,
        state_b.remaining_balance,
    )

    if not suffix:
        # No inbound message -> figures must be unchanged.
        assert figures_after == figures_before
    # When the suffix contains messages, the figures may legitimately
    # differ; the first property already pins down what the new values
    # must equal, so we only need the no-message direction here.


@pytest.mark.property
@given(
    events=st.lists(_EVENT, min_size=1, max_size=20),
    extra=st.lists(_EVENT, min_size=0, max_size=20),
)
def test_idempotent_replay_of_last_message(
    events: list[_Event], extra: list[_Event]
) -> None:
    """Re-applying the most recent message is a no-op on the figures.

    If the server re-sends the same ``playtime_update`` /
    ``balance_update`` message (e.g. after a Socket.IO retry), the client
    must converge to the same rendered values.  Equivalently, idempotent
    replay of the last received message preserves both figures.
    """
    state = _fresh_logged_in_state()
    for event in events + extra:
        _apply(state, event)

    if not (events or extra):
        return  # nothing to replay

    last_event = (extra or events)[-1]

    elapsed_before = state.elapsed_minutes
    balance_before = state.remaining_balance

    _apply(state, last_event)

    assert state.elapsed_minutes == elapsed_before
    assert state.remaining_balance == balance_before


# ---------------------------------------------------------------------------
# Sanity unit anchor (executes a hand-picked counter-example shape)
# ---------------------------------------------------------------------------


@pytest.mark.property
def test_balance_update_does_not_touch_elapsed_minutes() -> None:
    """A canonical example test that exercises the cross-field invariant.

    ``apply_balance_update`` (deposit / refund) must leave
    ``elapsed_minutes`` untouched, otherwise a deposit would silently
    rewind the elapsed-time counter on the panel.  The hypothesis-driven
    properties cover this in aggregate; this anchor keeps the failure
    mode obvious if the implementation regresses.
    """
    state = _fresh_logged_in_state()
    state.apply_playtime_update({"elapsed_minutes": 17, "remaining_balance": "10"})
    assert state.elapsed_minutes == 17

    state.apply_balance_update({"new_sodu": "5000"})

    assert state.elapsed_minutes == 17
    assert state.remaining_balance == Decimal("5000")
