"""Property-based tests for operator command isolation.

Implements **Property 30: Operator command isolation** from the
``game-cafe-system-revamp`` design document.

Validates: Requirements 13.4

The property states that for any operator-only event in
``{lock, unlock, force_logout, force_fullscreen, notification}`` arriving
on the ``/client`` namespace, the :class:`ClientNamespace` handler:

* Records exactly one ``UNAUTHORIZED_COMMAND`` row in NHATKYHETHONG with
  ``target_type='REALTIME_CHANNEL'`` and the resolved ``MAMAY`` of the
  rejecting session in ``target_id`` (or ``None`` when the sid is
  unknown).
* Does **not** dispatch the message to any service: the session
  bookkeeping is untouched, no ``presence.on_disconnect`` is fired, and
  no other log row is appended.

Hypothesis generates the event name and an arbitrary JSON-like payload
for each example. The tests reuse the in-memory fakes from
``tests/unit/test_client_namespace`` so the property exercises the real
:class:`ClientNamespace` without spinning up a Socket.IO runtime.
"""
from __future__ import annotations

import asyncio
from typing import Any, List

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.socket.client_namespace import (
    OPERATOR_ONLY_EVENTS,
    ClientNamespace,
)
from tests.unit.test_client_namespace import (
    FakeAuthService,
    FakeLogService,
    FakePresenceTracker,
    FakeVPNDetector,
    _Clock,
)


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run(coro):
    """Synchronously drive an async coroutine inside a Hypothesis example."""
    return asyncio.run(coro)


def _fresh_namespace() -> tuple[
    ClientNamespace,
    FakeAuthService,
    FakeVPNDetector,
    FakePresenceTracker,
    FakeLogService,
    _Clock,
]:
    auth = FakeAuthService(mapping={"good-token": 42})
    vpn = FakeVPNDetector(ip_to_mamay={"26.1.2.3": 42})
    presence = FakePresenceTracker()
    log = FakeLogService()
    clock = _Clock(initial=1000.0)
    namespace = ClientNamespace(
        auth_service=auth,
        vpn_detector=vpn,
        presence_tracker=presence,
        log_service=log,
        time_func=clock,
    )
    return namespace, auth, vpn, presence, log, clock


def _connect(namespace: ClientNamespace, sid: str = "sid-1") -> None:
    ok = _run(
        namespace.on_connect(
            sid,
            {"REMOTE_ADDR": "26.1.2.3"},
            auth={"machine_token": "good-token"},
        )
    )
    assert ok is True


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Sample one of the five operator-only events for each example.
_event = st.sampled_from(OPERATOR_ONLY_EVENTS)


def _json_scalar() -> st.SearchStrategy[Any]:
    return st.one_of(
        st.none(),
        st.booleans(),
        st.integers(min_value=-(10**6), max_value=10**6),
        st.floats(allow_nan=False, allow_infinity=False, width=32),
        st.text(max_size=64),
    )


# Arbitrary JSON-like payloads attached to the rejected message. The handler
# must remain robust regardless of the concrete shape Hypothesis explores.
_payload = st.recursive(
    _json_scalar(),
    lambda children: st.one_of(
        st.lists(children, max_size=5),
        st.dictionaries(st.text(max_size=16), children, max_size=5),
    ),
    max_leaves=10,
)


# ---------------------------------------------------------------------------
# Property 30 — every operator-only event on /client logs UNAUTHORIZED_COMMAND
# and does not dispatch.
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(event=_event, payload=_payload)
@settings(
    max_examples=80,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_operator_only_event_on_client_is_rejected_and_logged(
    event: str, payload: Any
) -> None:
    """Validates: Requirements 13.4

    For every authenticated session, dispatching any operator-only event
    on ``/client`` must produce exactly one ``UNAUTHORIZED_COMMAND`` log
    row scoped to the rejecting session and must not perturb the session
    bookkeeping nor the presence tracker.
    """
    namespace, _auth, _vpn, presence, log, _clock = _fresh_namespace()
    _connect(namespace, "sid-1")
    log.entries.clear()  # drop the bookkeeping appended during connect

    handler = getattr(namespace, f"on_{event}")
    _run(handler("sid-1", payload))

    # Exactly one log row, with the documented shape (Req 13.4, 10.1).
    assert len(log.entries) == 1
    row = log.entries[0]
    assert row["action"] == "UNAUTHORIZED_COMMAND"
    assert row["target_type"] == "REALTIME_CHANNEL"
    assert row["target_id"] == 42
    assert row["details"]["event"] == event
    assert row["details"]["sid"] == "sid-1"
    assert row["details"]["namespace"] == "/client"

    # The message was dropped: session bookkeeping is preserved and no
    # downstream side effect (presence disconnect) was triggered.
    sess = namespace.session_for("sid-1")
    assert sess is not None
    assert sess["mamay"] == 42
    assert presence.disconnect_calls == []


# ---------------------------------------------------------------------------
# Property 30 — repeated operator-only events accumulate one log row each
# without ever dispatching.
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(
    events=st.lists(_event, min_size=1, max_size=8),
    payload=_payload,
)
@settings(
    max_examples=40,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_repeated_operator_only_events_log_once_each(
    events: List[str], payload: Any
) -> None:
    """Validates: Requirements 13.4

    Sending ``n`` operator-only events on ``/client`` produces exactly
    ``n`` ``UNAUTHORIZED_COMMAND`` rows in order, each tagged with the
    originating event name. Bookkeeping and presence remain untouched.
    """
    namespace, _auth, _vpn, presence, log, _clock = _fresh_namespace()
    _connect(namespace, "sid-1")
    log.entries.clear()

    for event in events:
        handler = getattr(namespace, f"on_{event}")
        _run(handler("sid-1", payload))

    assert len(log.entries) == len(events)
    for row, event in zip(log.entries, events):
        assert row["action"] == "UNAUTHORIZED_COMMAND"
        assert row["target_type"] == "REALTIME_CHANNEL"
        assert row["target_id"] == 42
        assert row["details"]["event"] == event
        assert row["details"]["sid"] == "sid-1"
        assert row["details"]["namespace"] == "/client"

    # Session is still alive and presence tracker untouched.
    assert namespace.session_for("sid-1") is not None
    assert presence.disconnect_calls == []


# ---------------------------------------------------------------------------
# Property 30 — operator-only events from an unknown sid still log a
# rejection (with ``target_id=None``) and never dispatch.
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(event=_event, payload=_payload, sid=st.text(min_size=1, max_size=24))
@settings(
    max_examples=40,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_operator_only_event_from_unknown_sid_is_logged_without_dispatch(
    event: str, payload: Any, sid: str
) -> None:
    """Validates: Requirements 13.4

    An operator-only event arriving on ``/client`` from a sid that is not
    currently authenticated still produces exactly one
    ``UNAUTHORIZED_COMMAND`` row (with ``target_id=None``) and must not
    create or mutate any session bookkeeping.
    """
    namespace, _auth, _vpn, presence, log, _clock = _fresh_namespace()
    # Intentionally do NOT call ``on_connect``: the sid is unknown.

    handler = getattr(namespace, f"on_{event}")
    _run(handler(sid, payload))

    assert len(log.entries) == 1
    row = log.entries[0]
    assert row["action"] == "UNAUTHORIZED_COMMAND"
    assert row["target_type"] == "REALTIME_CHANNEL"
    assert row["target_id"] is None
    assert row["details"]["event"] == event
    assert row["details"]["sid"] == sid
    assert row["details"]["namespace"] == "/client"

    # No session was created and presence was not notified.
    assert namespace.session_for(sid) is None
    assert namespace.active_sids == ()
    assert presence.connect_calls == []
    assert presence.disconnect_calls == []
