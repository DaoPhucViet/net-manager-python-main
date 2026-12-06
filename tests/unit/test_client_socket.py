"""Unit tests for ``client.app.socket.client.SocketClient``.

Focus areas (matching task 10.2 acceptance criteria):

* Reconnect backoff helper :func:`reconnect_delay` follows
  ``clamp(2 * 2**(n-1), 2, 30)``.
* Constructor refuses to start when no token is supplied.
* :meth:`SocketClient.from_token_file` raises
  :class:`MachineTokenMissingError` when the token file is missing.
* :meth:`SocketClient.connect` passes ``auth={"machine_token": ...}``
  on the configured namespace.
* Inbound socket events fan out to the matching Qt signals.
* :meth:`SocketClient.run` honours :func:`reconnect_delay` between
  failed connection attempts.

The tests use a small fake :class:`socketio.AsyncClient` so they run
without a real server and on machines that have neither PyQt5 nor
PyQt6 installed.  The Qt-binding shim inside ``client.app.socket.client``
provides a stub ``QObject`` / ``pyqtSignal`` in that case.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

import pytest

from client.app.socket.client import (
    CONNECTION_CONNECTED,
    CONNECTION_DISCONNECTED,
    CONNECTION_ERROR,
    MachineTokenMissingError,
    SocketClient,
    reconnect_delay,
)


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Fake AsyncClient
# ---------------------------------------------------------------------------


class _FakeAsyncClient:
    """Minimal stand-in for :class:`socketio.AsyncClient`.

    Records every registered handler, every ``connect`` invocation and
    every emitted message so the tests can introspect them.  ``wait()``
    blocks on an internal event so the test can resolve / reject a
    "connection" deterministically.
    """

    def __init__(self) -> None:
        self.handlers: dict[tuple[str, str], Callable[..., Awaitable[Any]]] = {}
        self.connect_calls: list[dict[str, Any]] = []
        self.emit_calls: list[dict[str, Any]] = []
        self.disconnect_calls: int = 0
        self._wait_event: asyncio.Event = asyncio.Event()
        self.connect_should_raise: Optional[Exception] = None
        self.wait_should_raise: Optional[Exception] = None

    # python-socketio API ------------------------------------------------
    def on(
        self,
        event: str,
        handler: Optional[Callable[..., Awaitable[Any]]] = None,
        namespace: str = "/",
    ) -> Any:
        if handler is None:
            def decorator(fn: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
                self.handlers[(event, namespace)] = fn
                return fn
            return decorator
        self.handlers[(event, namespace)] = handler

    async def connect(self, url: str, **kwargs: Any) -> None:
        self.connect_calls.append({"url": url, **kwargs})
        if self.connect_should_raise is not None:
            raise self.connect_should_raise
        # Simulate the server-side ``connect`` ack by invoking the
        # registered handler.
        handler = self.handlers.get(("connect", kwargs.get("namespaces", ["/"])[0]))
        if handler is not None:
            await handler()

    async def disconnect(self) -> None:
        self.disconnect_calls += 1
        self._wait_event.set()
        handler = self.handlers.get(("disconnect", "/client"))
        if handler is not None:
            await handler()

    async def wait(self) -> None:
        await self._wait_event.wait()
        if self.wait_should_raise is not None:
            raise self.wait_should_raise

    async def emit(self, event: str, data: Any = None, namespace: str = "/") -> None:
        self.emit_calls.append({"event": event, "data": data, "namespace": namespace})

    # Test helpers -------------------------------------------------------
    def release_wait(self) -> None:
        self._wait_event.set()

    async def trigger(self, event: str, data: Any = None, namespace: str = "/client") -> None:
        handler = self.handlers[(event, namespace)]
        if data is None:
            await handler()
        else:
            await handler(data)


@pytest.fixture()
def fake_sio() -> _FakeAsyncClient:
    return _FakeAsyncClient()


@pytest.fixture()
def make_client(fake_sio):
    def _make(**overrides: Any) -> SocketClient:
        kwargs: dict[str, Any] = dict(
            host="26.139.136.59",
            port=9999,
            machine_token="abc1234567890def",
            client_factory=lambda: fake_sio,
        )
        kwargs.update(overrides)
        return SocketClient(**kwargs)

    return _make


# ---------------------------------------------------------------------------
# reconnect_delay
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "attempt, expected",
    [
        (0, 2),
        (1, 2),
        (2, 4),
        (3, 8),
        (4, 16),
        (5, 30),  # 2 * 2**4 = 32 -> clamped to 30
        (6, 30),
        (10, 30),
        (-3, 2),
    ],
)
def test_reconnect_delay_matches_spec_formula(attempt: int, expected: int) -> None:
    assert reconnect_delay(attempt) == expected


def test_reconnect_delay_is_monotonic_until_cap() -> None:
    values = [reconnect_delay(n) for n in range(1, 8)]
    # Strictly non-decreasing and saturates at 30.
    assert values == sorted(values)
    assert max(values) == 30


# ---------------------------------------------------------------------------
# Constructor / token validation
# ---------------------------------------------------------------------------


def test_constructor_refuses_empty_token(fake_sio) -> None:
    with pytest.raises(MachineTokenMissingError):
        SocketClient(
            host="h",
            port=1,
            machine_token="",
            client_factory=lambda: fake_sio,
        )


def test_constructor_refuses_whitespace_token(fake_sio) -> None:
    with pytest.raises(MachineTokenMissingError):
        SocketClient(
            host="h",
            port=1,
            machine_token="   \n",
            client_factory=lambda: fake_sio,
        )


def test_from_token_file_raises_when_path_missing(tmp_path: Path, fake_sio) -> None:
    missing = tmp_path / "nope.token"
    with pytest.raises(MachineTokenMissingError):
        SocketClient.from_token_file(
            host="h",
            port=1,
            token_path=missing,
            client_factory=lambda: fake_sio,
        )


def test_from_token_file_raises_when_path_empty_string(fake_sio) -> None:
    with pytest.raises(MachineTokenMissingError):
        SocketClient.from_token_file(
            host="h",
            port=1,
            token_path="",
            client_factory=lambda: fake_sio,
        )


def test_from_token_file_raises_when_file_is_empty(tmp_path: Path, fake_sio) -> None:
    token_file = tmp_path / "token.txt"
    token_file.write_text("   \n", encoding="utf-8")
    with pytest.raises(MachineTokenMissingError):
        SocketClient.from_token_file(
            host="h",
            port=1,
            token_path=token_file,
            client_factory=lambda: fake_sio,
        )


def test_from_token_file_loads_token_when_present(tmp_path: Path, fake_sio) -> None:
    token_file = tmp_path / "token.txt"
    token_file.write_text("deadbeef\n", encoding="utf-8")
    client = SocketClient.from_token_file(
        host="26.0.0.1",
        port=9999,
        token_path=token_file,
        client_factory=lambda: fake_sio,
    )
    assert client.url == "http://26.0.0.1:9999"


def test_constructor_rejects_invalid_port(fake_sio) -> None:
    with pytest.raises(ValueError):
        SocketClient(
            host="h",
            port="not-a-port",
            machine_token="t",
            client_factory=lambda: fake_sio,
        )


# ---------------------------------------------------------------------------
# Connect passes auth and namespace
# ---------------------------------------------------------------------------


def test_connect_passes_machine_token_auth(make_client, fake_sio) -> None:
    client = make_client()

    async def _scenario() -> None:
        await client.connect()

    asyncio.run(_scenario())

    assert len(fake_sio.connect_calls) == 1
    call = fake_sio.connect_calls[0]
    assert call["url"] == "http://26.139.136.59:9999"
    assert call["auth"] == {"machine_token": "abc1234567890def"}
    assert call["namespaces"] == ["/client"]


def test_connect_strips_whitespace_from_token(fake_sio) -> None:
    client = SocketClient(
        host="h",
        port=1,
        machine_token="   tok   ",
        client_factory=lambda: fake_sio,
    )

    asyncio.run(client.connect())

    assert fake_sio.connect_calls[0]["auth"] == {"machine_token": "tok"}


def test_connect_emits_connection_changed_to_connected(make_client, fake_sio) -> None:
    client = make_client()
    statuses: list[str] = []
    client.connection_changed.connect(statuses.append)

    asyncio.run(client.connect())

    # CONNECTING is emitted first, then CONNECTED via the fake "connect" handler.
    assert statuses[0] == "connecting"
    assert statuses[-1] == CONNECTION_CONNECTED


# ---------------------------------------------------------------------------
# Event fan-out to Qt signals
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "event, signal_name, payload",
    [
        ("playtime_update", "playtime_update", {"elapsed_minutes": 1, "remaining_balance": "10"}),
        ("balance_update", "balance_update", {"new_sodu": "100"}),
        ("notification", "notification", {"title": "hi", "body": "msg", "severity": "info"}),
        ("lock", "lock_command", {"reason": "manual", "message": ""}),
        ("unlock", "unlock_command", {}),
        ("force_logout", "force_logout", {"reason": "out_of_balance"}),
        ("force_fullscreen", "force_fullscreen", {}),
    ],
)
def test_inbound_event_emits_matching_signal(
    make_client, fake_sio, event, signal_name, payload
) -> None:
    client = make_client()
    received: list[Any] = []
    getattr(client, signal_name).connect(lambda data: received.append(data))

    async def _scenario() -> None:
        await client.connect()  # registers handlers + emits "connect"
        await fake_sio.trigger(event, payload, namespace="/client")

    asyncio.run(_scenario())

    assert received == [payload]


def test_disconnect_event_updates_connection_status(make_client, fake_sio) -> None:
    client = make_client()
    statuses: list[str] = []
    client.connection_changed.connect(statuses.append)

    async def _scenario() -> None:
        await client.connect()
        await fake_sio.trigger("disconnect", namespace="/client")

    asyncio.run(_scenario())

    assert statuses[-1] == CONNECTION_DISCONNECTED


def test_connect_error_event_marks_connection_error(make_client, fake_sio) -> None:
    client = make_client()
    statuses: list[str] = []
    client.connection_changed.connect(statuses.append)

    async def _scenario() -> None:
        await client.connect()
        await fake_sio.trigger("connect_error", "boom", namespace="/client")

    asyncio.run(_scenario())

    assert CONNECTION_ERROR in statuses


# ---------------------------------------------------------------------------
# Run loop honours reconnect_delay
# ---------------------------------------------------------------------------


def test_run_uses_reconnect_delay_after_failed_connect(make_client, fake_sio) -> None:
    client = make_client()
    fake_sio.connect_should_raise = ConnectionError("nope")

    sleeps: list[float] = []

    async def _fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        # Stop the loop after the first reconnect attempt so the test
        # terminates deterministically.
        client._stopped = True

    client._sleep = _fake_sleep  # type: ignore[assignment]

    asyncio.run(client.run())

    # First failed attempt -> backoff with reconnect_delay(1) == 2.
    assert sleeps == [reconnect_delay(1)]
    assert fake_sio.connect_calls  # we did try to connect


def test_run_resets_attempt_counter_after_successful_session(make_client, fake_sio) -> None:
    client = make_client()
    sleeps: list[float] = []

    async def _fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        client._stopped = True

    client._sleep = _fake_sleep  # type: ignore[assignment]

    async def _scenario() -> None:
        # First connect succeeds; release wait() so the run loop drops out.
        run_task = asyncio.ensure_future(client.run())
        # Give the loop a chance to enter wait().
        for _ in range(5):
            if fake_sio.connect_calls:
                break
            await asyncio.sleep(0)
        fake_sio.release_wait()
        await run_task

    asyncio.run(_scenario())

    # A successful "connect" resets the attempt counter via _on_connect, so
    # after wait() returns the next backoff starts again at the base delay
    # reconnect_delay(1) == 2 -- this matches the spec ("reset on success").
    assert sleeps[-1] == reconnect_delay(1)


# ---------------------------------------------------------------------------
# Outbound emit forwards to namespace
# ---------------------------------------------------------------------------


def test_emit_forwards_event_with_namespace(make_client, fake_sio) -> None:
    client = make_client()

    asyncio.run(client.emit("login_request", {"username": "u", "password": "p"}))

    assert fake_sio.emit_calls == [
        {"event": "login_request", "data": {"username": "u", "password": "p"}, "namespace": "/client"}
    ]
