"""Unit tests for ``server.app.socket.client_namespace.ClientNamespace`` (task 5.7).

Covers:

* Token verification on ``connect`` - rejects connections with no/invalid
  token and writes a ``CONNECTION_REJECTED`` log row (Req 4.7, 10.3).
* Successful ``connect`` resolves the source IP, falls back to
  ``upsert_pending`` when the IP is unknown, calls ``vpn.bind`` and
  ``presence.on_connect`` (Req 8.1, 8.2, 8.3).
* ``disconnect`` clears bookkeeping and notifies :class:`PresenceTracker`.
* ``heartbeat`` updates the per-sid last-heartbeat timestamp; stale
  connections are evicted by :meth:`check_stale` after the configured
  timeout (Req 4.5).
* Operator-only events (``lock``, ``unlock``, ``force_logout``,
  ``force_fullscreen``, ``notification``) arriving on ``/client`` are
  rejected and produce one ``UNAUTHORIZED_COMMAND`` log entry each
  (Req 13.4).
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional, Tuple

import pytest

from server.app.socket.client_namespace import (
    OPERATOR_ONLY_EVENTS,
    ClientNamespace,
)


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class FakeAuthService:
    """Records ``verify_machine_token`` calls and returns canned mappings."""

    def __init__(self, mapping: Optional[Dict[str, int]] = None) -> None:
        self.mapping: Dict[str, int] = dict(mapping or {})
        self.calls: List[Optional[str]] = []

    async def verify_machine_token(self, token: Optional[str]) -> Optional[int]:
        self.calls.append(token)
        if token is None:
            return None
        return self.mapping.get(token)


class FakeVPNDetector:
    """In-memory stand-in for :class:`VPNDetector`."""

    def __init__(
        self,
        ip_to_mamay: Optional[Dict[str, int]] = None,
    ) -> None:
        self._ip_to_mamay: Dict[str, int] = dict(ip_to_mamay or {})
        self.bind_calls: List[Tuple[str, str, int]] = []
        self.resolve_calls: List[str] = []
        self.upsert_calls: List[Tuple[str, str]] = []

    async def bind(self, sid: str, ip: str, mamay: int) -> None:
        self.bind_calls.append((sid, ip, int(mamay)))

    async def resolve_ip(self, ip: str) -> Optional[int]:
        self.resolve_calls.append(ip)
        if not ip:
            return None
        return self._ip_to_mamay.get(ip)

    async def upsert_pending(self, ip: str, default_name: str) -> Optional[int]:
        self.upsert_calls.append((ip, default_name))
        return 999  # synthetic pending mamay


class FakePresenceTracker:
    """Captures ``on_connect`` / ``on_disconnect`` invocations."""

    def __init__(self) -> None:
        self.connect_calls: List[int] = []
        self.disconnect_calls: List[int] = []

    async def on_connect(self, mamay: int) -> None:
        self.connect_calls.append(int(mamay))

    async def on_disconnect(self, mamay: int) -> None:
        self.disconnect_calls.append(int(mamay))


class FakeLogService:
    """Captures ``append`` calls for assertion."""

    def __init__(self) -> None:
        self.entries: List[Dict[str, Any]] = []

    async def append(
        self,
        action: str,
        target_type: Optional[str],
        target_id: Optional[int],
        actor: Dict[str, Any],
        details: Optional[Dict[str, Any]] = None,
    ) -> Optional[int]:
        self.entries.append(
            {
                "action": action,
                "target_type": target_type,
                "target_id": target_id,
                "actor": dict(actor),
                "details": dict(details or {}),
            }
        )
        return len(self.entries)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _run(coro):
    """Drive an async coroutine on a fresh event loop."""
    return asyncio.run(coro)


class _Clock:
    """Manually advanced monotonic clock for the watchdog tests."""

    def __init__(self, initial: float = 0.0) -> None:
        self.now = float(initial)

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += float(seconds)


@pytest.fixture
def auth() -> FakeAuthService:
    return FakeAuthService(mapping={"good-token": 42})


@pytest.fixture
def vpn() -> FakeVPNDetector:
    return FakeVPNDetector(ip_to_mamay={"26.1.2.3": 42})


@pytest.fixture
def presence() -> FakePresenceTracker:
    return FakePresenceTracker()


@pytest.fixture
def log() -> FakeLogService:
    return FakeLogService()


@pytest.fixture
def clock() -> _Clock:
    return _Clock(initial=1000.0)


@pytest.fixture
def namespace(
    auth: FakeAuthService,
    vpn: FakeVPNDetector,
    presence: FakePresenceTracker,
    log: FakeLogService,
    clock: _Clock,
) -> ClientNamespace:
    return ClientNamespace(
        auth_service=auth,
        vpn_detector=vpn,
        presence_tracker=presence,
        log_service=log,
        time_func=clock,
    )


# ---------------------------------------------------------------------------
# on_connect
# ---------------------------------------------------------------------------
class TestOnConnect:
    def test_rejects_missing_auth(
        self, namespace: ClientNamespace, log: FakeLogService
    ) -> None:
        ok = _run(
            namespace.on_connect(
                "sid-1", {"REMOTE_ADDR": "26.1.2.3"}, auth=None
            )
        )
        assert ok is False
        assert namespace.session_for("sid-1") is None
        assert len(log.entries) == 1
        entry = log.entries[0]
        assert entry["action"] == "CONNECTION_REJECTED"
        assert entry["target_type"] == "REALTIME_CHANNEL"
        assert entry["details"]["ip"] == "26.1.2.3"
        assert entry["details"]["reason"] == "missing_machine_token"

    def test_rejects_missing_token_field(
        self, namespace: ClientNamespace, log: FakeLogService
    ) -> None:
        ok = _run(
            namespace.on_connect(
                "sid-1", {"REMOTE_ADDR": "26.1.2.3"}, auth={}
            )
        )
        assert ok is False
        assert log.entries[0]["details"]["reason"] == "missing_machine_token"

    def test_rejects_invalid_token(
        self,
        namespace: ClientNamespace,
        log: FakeLogService,
        presence: FakePresenceTracker,
    ) -> None:
        ok = _run(
            namespace.on_connect(
                "sid-1",
                {"REMOTE_ADDR": "26.1.2.3"},
                auth={"machine_token": "bogus"},
            )
        )
        assert ok is False
        assert presence.connect_calls == []
        assert log.entries[0]["action"] == "CONNECTION_REJECTED"
        assert log.entries[0]["details"]["reason"] == "invalid_machine_token"

    def test_accepts_valid_token_and_known_ip(
        self,
        namespace: ClientNamespace,
        vpn: FakeVPNDetector,
        presence: FakePresenceTracker,
        log: FakeLogService,
    ) -> None:
        ok = _run(
            namespace.on_connect(
                "sid-1",
                {"REMOTE_ADDR": "26.1.2.3"},
                auth={"machine_token": "good-token"},
            )
        )
        assert ok is True
        # No rejection log was written.
        assert log.entries == []
        # IP was resolved (not pending) and bind was called with mamay=42.
        assert vpn.resolve_calls == ["26.1.2.3"]
        assert vpn.upsert_calls == []
        assert vpn.bind_calls == [("sid-1", "26.1.2.3", 42)]
        # Presence tracker was notified.
        assert presence.connect_calls == [42]
        # Session bookkeeping is in place.
        sess = namespace.session_for("sid-1")
        assert sess is not None
        assert sess["mamay"] == 42
        assert sess["ip"] == "26.1.2.3"

    def test_unknown_ip_triggers_pending_registration(
        self,
        auth: FakeAuthService,
        presence: FakePresenceTracker,
        log: FakeLogService,
        clock: _Clock,
    ) -> None:
        # IP is not in the resolver map -> upsert_pending must be called.
        vpn = FakeVPNDetector(ip_to_mamay={})
        ns = ClientNamespace(
            auth_service=auth,
            vpn_detector=vpn,
            presence_tracker=presence,
            log_service=log,
            time_func=clock,
        )
        ok = _run(
            ns.on_connect(
                "sid-1",
                {"REMOTE_ADDR": "26.9.9.9"},
                auth={"machine_token": "good-token"},
            )
        )
        assert ok is True
        assert vpn.upsert_calls == [("26.9.9.9", "PENDING-26.9.9.9")]
        # Bind still uses the MAMAY returned by verify_machine_token,
        # not the pending row id.
        assert vpn.bind_calls == [("sid-1", "26.9.9.9", 42)]

    def test_strips_whitespace_from_token(
        self,
        namespace: ClientNamespace,
        auth: FakeAuthService,
    ) -> None:
        ok = _run(
            namespace.on_connect(
                "sid-1",
                {"REMOTE_ADDR": "26.1.2.3"},
                auth={"machine_token": "   good-token   "},
            )
        )
        assert ok is True
        # Whitespace was stripped before being passed to the auth service.
        assert auth.calls[-1] == "good-token"


# ---------------------------------------------------------------------------
# on_disconnect
# ---------------------------------------------------------------------------
class TestOnDisconnect:
    def test_disconnect_notifies_presence_and_clears_session(
        self,
        namespace: ClientNamespace,
        presence: FakePresenceTracker,
    ) -> None:
        _run(
            namespace.on_connect(
                "sid-1",
                {"REMOTE_ADDR": "26.1.2.3"},
                auth={"machine_token": "good-token"},
            )
        )
        _run(namespace.on_disconnect("sid-1"))
        assert presence.disconnect_calls == [42]
        assert namespace.session_for("sid-1") is None

    def test_disconnect_for_unknown_sid_is_safe(
        self,
        namespace: ClientNamespace,
        presence: FakePresenceTracker,
    ) -> None:
        _run(namespace.on_disconnect("ghost"))
        assert presence.disconnect_calls == []


# ---------------------------------------------------------------------------
# Heartbeat / watchdog
# ---------------------------------------------------------------------------
class TestHeartbeat:
    def test_heartbeat_refreshes_timestamp(
        self,
        namespace: ClientNamespace,
        clock: _Clock,
    ) -> None:
        _run(
            namespace.on_connect(
                "sid-1",
                {"REMOTE_ADDR": "26.1.2.3"},
                auth={"machine_token": "good-token"},
            )
        )
        initial = namespace.session_for("sid-1")["last_heartbeat"]
        clock.advance(20)
        _run(namespace.on_heartbeat("sid-1"))
        refreshed = namespace.session_for("sid-1")["last_heartbeat"]
        assert refreshed == initial + 20

    def test_heartbeat_for_unknown_sid_is_noop(
        self, namespace: ClientNamespace
    ) -> None:
        _run(namespace.on_heartbeat("ghost"))  # must not raise

    def test_check_stale_evicts_silent_connections(
        self,
        namespace: ClientNamespace,
        presence: FakePresenceTracker,
        clock: _Clock,
    ) -> None:
        _run(
            namespace.on_connect(
                "sid-1",
                {"REMOTE_ADDR": "26.1.2.3"},
                auth={"machine_token": "good-token"},
            )
        )
        # 30 s of silence is below the 45 s threshold -> still alive.
        clock.advance(30)
        evicted = _run(namespace.check_stale())
        assert evicted == ()
        assert presence.disconnect_calls == []

        # Cross the 45 s threshold -> must evict and notify presence.
        clock.advance(20)  # total silence: 50 s
        evicted = _run(namespace.check_stale())
        assert evicted == ("sid-1",)
        assert presence.disconnect_calls == [42]
        assert namespace.session_for("sid-1") is None

    def test_check_stale_only_evicts_idle_sids(
        self,
        namespace: ClientNamespace,
        presence: FakePresenceTracker,
        auth: FakeAuthService,
        clock: _Clock,
    ) -> None:
        # Two connections, both authenticated for MAMAY=42.
        _run(
            namespace.on_connect(
                "sid-a",
                {"REMOTE_ADDR": "26.1.2.3"},
                auth={"machine_token": "good-token"},
            )
        )
        _run(
            namespace.on_connect(
                "sid-b",
                {"REMOTE_ADDR": "26.1.2.3"},
                auth={"machine_token": "good-token"},
            )
        )
        # Refresh sid-b after 40 s so only sid-a goes stale.
        clock.advance(40)
        _run(namespace.on_heartbeat("sid-b"))
        clock.advance(10)  # sid-a: 50 s silent; sid-b: 10 s silent
        evicted = _run(namespace.check_stale())
        assert evicted == ("sid-a",)
        assert presence.disconnect_calls == [42]
        assert namespace.session_for("sid-a") is None
        assert namespace.session_for("sid-b") is not None


# ---------------------------------------------------------------------------
# Operator-only command guards (Req 13.4)
# ---------------------------------------------------------------------------
class TestOperatorOnlyGuards:
    @pytest.mark.parametrize("event", OPERATOR_ONLY_EVENTS)
    def test_event_logs_unauthorized_command(
        self,
        namespace: ClientNamespace,
        log: FakeLogService,
        event: str,
    ) -> None:
        # Establish a valid session so the log row carries the resolved MAMAY.
        _run(
            namespace.on_connect(
                "sid-1",
                {"REMOTE_ADDR": "26.1.2.3"},
                auth={"machine_token": "good-token"},
            )
        )
        log.entries.clear()  # drop bookkeeping from connect

        handler = getattr(namespace, f"on_{event}")
        _run(handler("sid-1", {"command_id": "x"}))

        assert len(log.entries) == 1
        row = log.entries[0]
        assert row["action"] == "UNAUTHORIZED_COMMAND"
        assert row["target_type"] == "REALTIME_CHANNEL"
        assert row["target_id"] == 42
        assert row["details"]["event"] == event
        assert row["details"]["sid"] == "sid-1"
        assert row["details"]["namespace"] == "/client"

    def test_unauthorized_command_does_not_kick_session(
        self,
        namespace: ClientNamespace,
        presence: FakePresenceTracker,
    ) -> None:
        _run(
            namespace.on_connect(
                "sid-1",
                {"REMOTE_ADDR": "26.1.2.3"},
                auth={"machine_token": "good-token"},
            )
        )
        _run(namespace.on_lock("sid-1", {"reason": "x"}))
        # Session should still be tracked - rejection only drops the message.
        assert namespace.session_for("sid-1") is not None
        # Presence tracker must not have been told to disconnect.
        assert presence.disconnect_calls == []

    def test_namespace_exposes_operator_only_event_list(self) -> None:
        # Sanity check: the catalogue mirrors Req 13.4.
        assert set(OPERATOR_ONLY_EVENTS) == {
            "lock",
            "unlock",
            "force_logout",
            "force_fullscreen",
            "notification",
        }


# ---------------------------------------------------------------------------
# Token / IP extraction helpers (regression tests)
# ---------------------------------------------------------------------------
class TestExtractionHelpers:
    @pytest.mark.parametrize(
        "auth,expected",
        [
            (None, None),
            ({}, None),
            ({"machine_token": ""}, None),
            ({"machine_token": "   "}, None),
            ({"machine_token": 12345}, None),
            ({"machine_token": "abc"}, "abc"),
            ({"machine_token": "  abc  "}, "abc"),
        ],
    )
    def test_extract_token(self, auth: Any, expected: Optional[str]) -> None:
        assert ClientNamespace._extract_token(auth) == expected

    @pytest.mark.parametrize(
        "environ,expected",
        [
            (None, ""),
            ({}, ""),
            ({"REMOTE_ADDR": "26.1.2.3"}, "26.1.2.3"),
            ({"REMOTE_ADDR": ""}, ""),
        ],
    )
    def test_extract_ip(self, environ: Any, expected: str) -> None:
        assert ClientNamespace._extract_ip(environ) == expected
