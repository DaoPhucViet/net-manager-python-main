"""Unit tests for ``server.app.socket.server.RealtimeServer`` (task 5.1).

These tests exercise the presence bookkeeping (``online_machines`` /
``is_online``) and the targeted emit helpers using a fake
``socketio.AsyncServer``. The real Socket.IO + aiohttp stack is NOT started
here — those paths are covered by integration tests in later tasks.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Tuple

import pytest

from server.app.socket.server import RealtimeServer


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class FakeAsyncServer:
    """Minimal async stand-in for ``socketio.AsyncServer``.

    Records every call we care about so tests can assert on emitted events,
    room joins / leaves and namespace registrations. Every method that is
    awaited on the real server is implemented as ``async`` here.
    """

    def __init__(self) -> None:
        self.attached_apps: List[Any] = []
        self.registered_namespaces: List[Any] = []
        self.entered_rooms: List[Tuple[str, str, str]] = []
        self.left_rooms: List[Tuple[str, str, str]] = []
        self.emits: List[Dict[str, Any]] = []

    def attach(self, app: Any) -> None:
        self.attached_apps.append(app)

    def register_namespace(self, namespace: Any) -> None:
        self.registered_namespaces.append(namespace)

    async def enter_room(self, sid: str, room: str, namespace: str) -> None:
        self.entered_rooms.append((sid, room, namespace))

    async def leave_room(self, sid: str, room: str, namespace: str) -> None:
        self.left_rooms.append((sid, room, namespace))

    async def emit(
        self,
        event: str,
        data: Any = None,
        *,
        room: Any = None,
        namespace: str = "/",
    ) -> None:
        self.emits.append(
            {
                "event": event,
                "data": data,
                "room": room,
                "namespace": namespace,
            }
        )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def fake_sio() -> FakeAsyncServer:
    return FakeAsyncServer()


@pytest.fixture
def realtime(fake_sio: FakeAsyncServer) -> RealtimeServer:
    # ``app`` is a sentinel object — the fake never inspects it.
    app_sentinel = object()
    return RealtimeServer(host="0.0.0.0", port=9999, sio=fake_sio, app=app_sentinel)


def _run(coro):
    """Run an async coroutine on a fresh event loop (test helper)."""
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Construction
# ---------------------------------------------------------------------------
class TestConstruction:
    def test_attaches_sio_to_app_on_init(self, fake_sio: FakeAsyncServer) -> None:
        app_sentinel = object()
        RealtimeServer(host="127.0.0.1", port=8000, sio=fake_sio, app=app_sentinel)
        assert fake_sio.attached_apps == [app_sentinel]

    def test_stores_host_and_port_as_typed_values(
        self, fake_sio: FakeAsyncServer
    ) -> None:
        rt = RealtimeServer(host="127.0.0.1", port="8000", sio=fake_sio, app=object())
        assert rt.host == "127.0.0.1"
        assert rt.port == 8000

    def test_register_namespaces_forwards_to_sio(
        self, realtime: RealtimeServer, fake_sio: FakeAsyncServer
    ) -> None:
        client_ns = object()
        operator_ns = object()
        realtime.register_namespaces(client_ns, operator_ns)
        assert fake_sio.registered_namespaces == [client_ns, operator_ns]


# ---------------------------------------------------------------------------
# Presence: online_machines / is_online via bind_machine / unbind_machine
# ---------------------------------------------------------------------------
class TestPresence:
    def test_online_machines_starts_empty(self, realtime: RealtimeServer) -> None:
        assert realtime.online_machines() == set()
        assert realtime.is_online(1) is False

    def test_bind_machine_marks_online_and_joins_room(
        self, realtime: RealtimeServer, fake_sio: FakeAsyncServer
    ) -> None:
        _run(realtime.bind_machine(7, "sid-7"))
        assert realtime.online_machines() == {7}
        assert realtime.is_online(7) is True
        assert ("sid-7", "machine:7", "/client") in fake_sio.entered_rooms

    def test_unbind_machine_removes_from_set(
        self, realtime: RealtimeServer, fake_sio: FakeAsyncServer
    ) -> None:
        _run(realtime.bind_machine(7, "sid-7"))
        _run(realtime.unbind_machine(7, "sid-7"))
        assert realtime.online_machines() == set()
        assert realtime.is_online(7) is False
        assert ("sid-7", "machine:7", "/client") in fake_sio.left_rooms

    def test_machine_stays_online_while_any_sid_remains(
        self, realtime: RealtimeServer
    ) -> None:
        # Two concurrent connections for the same machine (e.g. a brief
        # reconnect overlap). Removing one must not flip presence.
        _run(realtime.bind_machine(3, "sid-a"))
        _run(realtime.bind_machine(3, "sid-b"))
        _run(realtime.unbind_machine(3, "sid-a"))
        assert realtime.is_online(3) is True
        _run(realtime.unbind_machine(3, "sid-b"))
        assert realtime.is_online(3) is False

    def test_online_machines_returns_defensive_copy(
        self, realtime: RealtimeServer
    ) -> None:
        _run(realtime.bind_machine(11, "sid-11"))
        snapshot = realtime.online_machines()
        snapshot.add(999)
        # Mutating the returned set must not corrupt internal state.
        assert realtime.online_machines() == {11}

    def test_unbind_unknown_machine_is_safe(self, realtime: RealtimeServer) -> None:
        _run(realtime.unbind_machine(42, "sid-x"))
        assert realtime.online_machines() == set()

    def test_bind_machine_normalises_int_input(
        self, realtime: RealtimeServer
    ) -> None:
        _run(realtime.bind_machine("5", "sid-5"))
        assert realtime.is_online(5) is True
        assert realtime.is_online("5") is True


# ---------------------------------------------------------------------------
# Targeted emit helpers
# ---------------------------------------------------------------------------
class TestEmitHelpers:
    def test_emit_to_machine_targets_machine_room_on_client_namespace(
        self, realtime: RealtimeServer, fake_sio: FakeAsyncServer
    ) -> None:
        payload = {"command_id": "cmd-1", "reason": "test"}
        _run(realtime.emit_to_machine(12, "lock", payload))
        assert fake_sio.emits == [
            {
                "event": "lock",
                "data": payload,
                "room": "machine:12",
                "namespace": "/client",
            }
        ]

    def test_emit_to_customer_targets_customer_room_on_client_namespace(
        self, realtime: RealtimeServer, fake_sio: FakeAsyncServer
    ) -> None:
        payload = {"new_sodu": 50000}
        _run(realtime.emit_to_customer(99, "balance_update", payload))
        assert fake_sio.emits == [
            {
                "event": "balance_update",
                "data": payload,
                "room": "customer:99",
                "namespace": "/client",
            }
        ]

    def test_emit_to_operators_uses_operator_namespace_without_room(
        self, realtime: RealtimeServer, fake_sio: FakeAsyncServer
    ) -> None:
        payload = {"mamay": 1, "status": "OFFLINE"}
        _run(realtime.emit_to_operators("machine_status", payload))
        assert fake_sio.emits == [
            {
                "event": "machine_status",
                "data": payload,
                "room": None,
                "namespace": "/operator",
            }
        ]

    def test_emit_to_machine_accepts_string_mamay(
        self, realtime: RealtimeServer, fake_sio: FakeAsyncServer
    ) -> None:
        _run(realtime.emit_to_machine("8", "force_fullscreen", {}))
        assert fake_sio.emits[0]["room"] == "machine:8"


# ---------------------------------------------------------------------------
# Customer fan-out helper (used by Notification_Service.push_balance_update)
# ---------------------------------------------------------------------------
class TestCustomerBinding:
    def test_bind_and_unbind_customer_uses_customer_room(
        self, realtime: RealtimeServer, fake_sio: FakeAsyncServer
    ) -> None:
        _run(realtime.bind_customer(7, "sid-7"))
        assert ("sid-7", "customer:7", "/client") in fake_sio.entered_rooms
        _run(realtime.unbind_customer(7, "sid-7"))
        assert ("sid-7", "customer:7", "/client") in fake_sio.left_rooms
