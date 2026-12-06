"""Unit tests for ``server.app.socket.operator_namespace.OperatorNamespace``
(task 9.2).

Covers:

* Each of the five operator commands (``lock``, ``unlock``,
  ``force_logout``, ``force_fullscreen``, ``notification``) reaches the
  matching service method with the expected arguments and replies with a
  ``command_response`` envelope (Req 5.1, 5.3, 5.4, 5.6, 6.1).
* Missing / malformed required fields produce an error reply and never
  call into the underlying service (Req 13.4 - we never act on a
  half-formed command).
* Service-side failures are logged via ``LogService`` and surfaced to the
  caller as an ``internal_error`` reply.
* ``notification`` validates the severity field and the machines list.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional, Tuple

import pytest

from server.app.socket.operator_namespace import (
    COMMAND_RESPONSE_EVENT,
    OPERATOR_COMMAND_EVENTS,
    OperatorNamespace,
)


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class _Result:
    """Stand-in for :class:`server.app.services.lock_controller.CommandResult`."""

    def __init__(self, status: str = "ok", command_id: str = "cmd-id") -> None:
        self.status = status
        self.command_id = command_id


class FakeLockController:
    """Records the four lock-controller coroutine invocations."""

    def __init__(self) -> None:
        self.lock_calls: List[Tuple[Any, ...]] = []
        self.unlock_calls: List[int] = []
        self.force_logout_calls: List[Tuple[Any, ...]] = []
        self.force_fullscreen_calls: List[int] = []
        # When set, the next call to the matching method raises this exception
        # instead of returning a ``_Result``.
        self.raise_on: Optional[str] = None

    def _maybe_raise(self, event: str) -> None:
        if self.raise_on == event:
            self.raise_on = None
            raise RuntimeError(f"boom-{event}")

    async def lock(
        self, mamay: int, reason: str = "manual", message: str = ""
    ) -> _Result:
        self._maybe_raise("lock")
        self.lock_calls.append((mamay, reason, message))
        return _Result(status="ok", command_id="lock-id")

    async def unlock(self, mamay: int) -> _Result:
        self._maybe_raise("unlock")
        self.unlock_calls.append(mamay)
        return _Result(status="ok", command_id="unlock-id")

    async def force_logout(
        self, mamay: int, reason: str = "operator"
    ) -> _Result:
        self._maybe_raise("force_logout")
        self.force_logout_calls.append((mamay, reason))
        return _Result(status="ok", command_id="logout-id")

    async def force_fullscreen(self, mamay: int) -> _Result:
        self._maybe_raise("force_fullscreen")
        self.force_fullscreen_calls.append(mamay)
        return _Result(status="ok", command_id="full-id")


class FakeNotificationService:
    """Captures ``push`` calls."""

    def __init__(self) -> None:
        self.push_calls: List[Dict[str, Any]] = []
        self.raise_next: bool = False

    async def push(
        self,
        machines: Tuple[int, ...],
        title: str,
        body: str,
        severity: str = "info",
    ) -> None:
        if self.raise_next:
            self.raise_next = False
            raise RuntimeError("notification failed")
        self.push_calls.append(
            {
                "machines": tuple(machines),
                "title": title,
                "body": body,
                "severity": severity,
            }
        )


class FakeMachineRegistry:
    """Inert placeholder; the namespace does not invoke it directly."""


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


class FakeNamespace(OperatorNamespace):
    """Override :meth:`emit` so we can assert on outgoing replies."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.emitted: List[Dict[str, Any]] = []

    async def emit(  # type: ignore[override]
        self,
        event: str,
        data: Any = None,
        to: Optional[str] = None,
        room: Optional[str] = None,
        namespace: Optional[str] = None,
        **_: Any,
    ) -> None:
        self.emitted.append(
            {
                "event": event,
                "data": dict(data or {}),
                "to": to or room,
                "namespace": namespace,
            }
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _run(coro):
    """Drive an async coroutine on a fresh event loop."""
    return asyncio.run(coro)


@pytest.fixture
def lock_ctrl() -> FakeLockController:
    return FakeLockController()


@pytest.fixture
def notify() -> FakeNotificationService:
    return FakeNotificationService()


@pytest.fixture
def registry() -> FakeMachineRegistry:
    return FakeMachineRegistry()


@pytest.fixture
def log() -> FakeLogService:
    return FakeLogService()


@pytest.fixture
def namespace(
    lock_ctrl: FakeLockController,
    notify: FakeNotificationService,
    registry: FakeMachineRegistry,
    log: FakeLogService,
) -> FakeNamespace:
    return FakeNamespace(
        lock_controller=lock_ctrl,
        notification_service=notify,
        machine_registry=registry,
        log_service=log,
    )


# ---------------------------------------------------------------------------
# Constructor validation
# ---------------------------------------------------------------------------
class TestConstructor:
    def test_rejects_missing_lock_controller(
        self,
        notify: FakeNotificationService,
        registry: FakeMachineRegistry,
        log: FakeLogService,
    ) -> None:
        with pytest.raises(ValueError):
            OperatorNamespace(
                lock_controller=None,
                notification_service=notify,
                machine_registry=registry,
                log_service=log,
            )

    def test_rejects_missing_notification_service(
        self,
        lock_ctrl: FakeLockController,
        registry: FakeMachineRegistry,
        log: FakeLogService,
    ) -> None:
        with pytest.raises(ValueError):
            OperatorNamespace(
                lock_controller=lock_ctrl,
                notification_service=None,
                machine_registry=registry,
                log_service=log,
            )

    def test_rejects_missing_log_service(
        self,
        lock_ctrl: FakeLockController,
        notify: FakeNotificationService,
        registry: FakeMachineRegistry,
    ) -> None:
        with pytest.raises(ValueError):
            OperatorNamespace(
                lock_controller=lock_ctrl,
                notification_service=notify,
                machine_registry=registry,
                log_service=None,
            )

    def test_default_namespace(
        self, namespace: FakeNamespace
    ) -> None:
        assert namespace.namespace == "/operator"


# ---------------------------------------------------------------------------
# lock / unlock / force_logout / force_fullscreen
# ---------------------------------------------------------------------------
class TestLockHandlers:
    def test_lock_dispatches_with_defaults(
        self,
        namespace: FakeNamespace,
        lock_ctrl: FakeLockController,
    ) -> None:
        _run(namespace.on_lock("op-1", {"mamay": 7}))
        assert lock_ctrl.lock_calls == [(7, "manual", "")]
        assert len(namespace.emitted) == 1
        reply = namespace.emitted[0]
        assert reply["event"] == COMMAND_RESPONSE_EVENT
        assert reply["data"]["event"] == "lock"
        assert reply["data"]["ok"] is True
        assert reply["data"]["status"] == "ok"
        assert reply["data"]["command_id"] == "lock-id"
        assert reply["data"]["mamay"] == 7
        assert reply["to"] == "op-1"
        assert reply["namespace"] == "/operator"

    def test_lock_passes_reason_and_message(
        self,
        namespace: FakeNamespace,
        lock_ctrl: FakeLockController,
    ) -> None:
        _run(
            namespace.on_lock(
                "op-1",
                {"mamay": "12", "reason": "shift", "message": "Hello"},
            )
        )
        assert lock_ctrl.lock_calls == [(12, "shift", "Hello")]

    def test_lock_rejects_missing_mamay(
        self,
        namespace: FakeNamespace,
        lock_ctrl: FakeLockController,
        log: FakeLogService,
    ) -> None:
        _run(namespace.on_lock("op-1", {}))
        assert lock_ctrl.lock_calls == []
        # No log entry for caller-side validation; only the reply.
        assert log.entries == []
        reply = namespace.emitted[0]
        assert reply["data"] == {
            "event": "lock",
            "ok": False,
            "error": "mamay is required",
        }

    @pytest.mark.parametrize("bad", [None, "abc", -1, 0, True, False, [1]])
    def test_lock_rejects_invalid_mamay(
        self,
        namespace: FakeNamespace,
        lock_ctrl: FakeLockController,
        bad: Any,
    ) -> None:
        _run(namespace.on_lock("op-1", {"mamay": bad}))
        assert lock_ctrl.lock_calls == []
        assert namespace.emitted[-1]["data"]["ok"] is False

    def test_lock_handles_non_dict_payload(
        self,
        namespace: FakeNamespace,
        lock_ctrl: FakeLockController,
    ) -> None:
        _run(namespace.on_lock("op-1", "not-a-dict"))
        assert lock_ctrl.lock_calls == []
        assert namespace.emitted[-1]["data"]["error"] == "mamay is required"

    def test_lock_logs_and_replies_on_service_failure(
        self,
        namespace: FakeNamespace,
        lock_ctrl: FakeLockController,
        log: FakeLogService,
    ) -> None:
        lock_ctrl.raise_on = "lock"
        _run(namespace.on_lock("op-1", {"mamay": 7}))
        assert len(log.entries) == 1
        entry = log.entries[0]
        assert entry["action"] == "OPERATOR_COMMAND_FAILED"
        assert entry["target_type"] == "MAYTRAM"
        assert entry["target_id"] == 7
        assert entry["details"]["event"] == "lock"
        assert entry["details"]["error_type"] == "RuntimeError"
        reply = namespace.emitted[-1]
        assert reply["data"] == {
            "event": "lock",
            "ok": False,
            "error": "internal_error",
        }

    def test_unlock_dispatches(
        self,
        namespace: FakeNamespace,
        lock_ctrl: FakeLockController,
    ) -> None:
        _run(namespace.on_unlock("op-1", {"mamay": 3}))
        assert lock_ctrl.unlock_calls == [3]
        reply = namespace.emitted[-1]["data"]
        assert reply["event"] == "unlock"
        assert reply["ok"] is True
        assert reply["mamay"] == 3
        assert reply["command_id"] == "unlock-id"

    def test_unlock_rejects_missing_mamay(
        self,
        namespace: FakeNamespace,
        lock_ctrl: FakeLockController,
    ) -> None:
        _run(namespace.on_unlock("op-1", {}))
        assert lock_ctrl.unlock_calls == []
        assert namespace.emitted[-1]["data"]["ok"] is False

    def test_force_logout_dispatches_with_defaults(
        self,
        namespace: FakeNamespace,
        lock_ctrl: FakeLockController,
    ) -> None:
        _run(namespace.on_force_logout("op-1", {"mamay": 9}))
        assert lock_ctrl.force_logout_calls == [(9, "operator")]
        reply = namespace.emitted[-1]["data"]
        assert reply["event"] == "force_logout"
        assert reply["status"] == "ok"

    def test_force_logout_passes_reason(
        self,
        namespace: FakeNamespace,
        lock_ctrl: FakeLockController,
    ) -> None:
        _run(
            namespace.on_force_logout(
                "op-1", {"mamay": 9, "reason": "out_of_balance"}
            )
        )
        assert lock_ctrl.force_logout_calls == [(9, "out_of_balance")]

    def test_force_fullscreen_dispatches(
        self,
        namespace: FakeNamespace,
        lock_ctrl: FakeLockController,
    ) -> None:
        _run(namespace.on_force_fullscreen("op-1", {"mamay": 4}))
        assert lock_ctrl.force_fullscreen_calls == [4]
        reply = namespace.emitted[-1]["data"]
        assert reply["event"] == "force_fullscreen"
        assert reply["ok"] is True


# ---------------------------------------------------------------------------
# notification
# ---------------------------------------------------------------------------
class TestNotificationHandler:
    def test_pushes_to_machines_with_default_severity(
        self,
        namespace: FakeNamespace,
        notify: FakeNotificationService,
    ) -> None:
        _run(
            namespace.on_notification(
                "op-1",
                {
                    "machines": [1, 2, 3],
                    "title": "Heads up",
                    "body": "Closing soon",
                },
            )
        )
        assert len(notify.push_calls) == 1
        call = notify.push_calls[0]
        assert call["machines"] == (1, 2, 3)
        assert call["title"] == "Heads up"
        assert call["body"] == "Closing soon"
        assert call["severity"] == "info"
        reply = namespace.emitted[-1]["data"]
        assert reply["event"] == "notification"
        assert reply["ok"] is True
        assert reply["machines"] == [1, 2, 3]
        assert reply["delivered"] == 3

    def test_dedup_machines_preserve_order(
        self,
        namespace: FakeNamespace,
        notify: FakeNotificationService,
    ) -> None:
        _run(
            namespace.on_notification(
                "op-1",
                {
                    "machines": [2, 1, 2, 3, "1"],
                    "title": "Hi",
                    "body": "There",
                    "severity": "warning",
                },
            )
        )
        assert notify.push_calls[0]["machines"] == (2, 1, 3)

    def test_skips_invalid_machine_entries(
        self,
        namespace: FakeNamespace,
        notify: FakeNotificationService,
    ) -> None:
        _run(
            namespace.on_notification(
                "op-1",
                {
                    "machines": [1, "abc", None, -3, 0, True, 4],
                    "title": "Hi",
                    "body": "There",
                },
            )
        )
        assert notify.push_calls[0]["machines"] == (1, 4)

    def test_rejects_empty_machines_list(
        self,
        namespace: FakeNamespace,
        notify: FakeNotificationService,
    ) -> None:
        _run(
            namespace.on_notification(
                "op-1",
                {"machines": [], "title": "Hi", "body": "There"},
            )
        )
        assert notify.push_calls == []
        reply = namespace.emitted[-1]["data"]
        assert reply == {
            "event": "notification",
            "ok": False,
            "error": "machines must be a non-empty list of ids",
        }

    def test_rejects_non_list_machines(
        self,
        namespace: FakeNamespace,
        notify: FakeNotificationService,
    ) -> None:
        _run(
            namespace.on_notification(
                "op-1",
                {"machines": "1,2,3", "title": "Hi", "body": "There"},
            )
        )
        assert notify.push_calls == []
        assert namespace.emitted[-1]["data"]["ok"] is False

    def test_rejects_missing_title_or_body(
        self,
        namespace: FakeNamespace,
        notify: FakeNotificationService,
    ) -> None:
        _run(
            namespace.on_notification(
                "op-1", {"machines": [1], "title": "", "body": "x"}
            )
        )
        _run(
            namespace.on_notification(
                "op-1", {"machines": [1], "title": "x", "body": ""}
            )
        )
        assert notify.push_calls == []
        for ev in namespace.emitted:
            data = ev["data"]
            assert data["ok"] is False
            assert data["error"] == "title and body are required"

    def test_rejects_invalid_severity(
        self,
        namespace: FakeNamespace,
        notify: FakeNotificationService,
    ) -> None:
        _run(
            namespace.on_notification(
                "op-1",
                {
                    "machines": [1],
                    "title": "Hi",
                    "body": "There",
                    "severity": "critical",
                },
            )
        )
        assert notify.push_calls == []
        assert namespace.emitted[-1]["data"]["ok"] is False
        assert "severity" in namespace.emitted[-1]["data"]["error"]

    def test_logs_and_replies_on_push_failure(
        self,
        namespace: FakeNamespace,
        notify: FakeNotificationService,
        log: FakeLogService,
    ) -> None:
        notify.raise_next = True
        _run(
            namespace.on_notification(
                "op-1",
                {"machines": [1], "title": "Hi", "body": "There"},
            )
        )
        assert log.entries[0]["action"] == "OPERATOR_COMMAND_FAILED"
        assert log.entries[0]["details"]["event"] == "notification"
        reply = namespace.emitted[-1]["data"]
        assert reply == {
            "event": "notification",
            "ok": False,
            "error": "internal_error",
        }


# ---------------------------------------------------------------------------
# Catalogue / lifecycle
# ---------------------------------------------------------------------------
class TestSurface:
    def test_command_catalogue_matches_spec(self) -> None:
        assert set(OPERATOR_COMMAND_EVENTS) == {
            "lock",
            "unlock",
            "force_logout",
            "force_fullscreen",
            "notification",
        }

    def test_connect_accepts_unconditionally(
        self, namespace: FakeNamespace
    ) -> None:
        ok = _run(namespace.on_connect("op-1", {}, auth=None))
        assert ok is True

    def test_disconnect_is_a_noop(
        self, namespace: FakeNamespace
    ) -> None:
        result = _run(namespace.on_disconnect("op-1"))
        assert result is None
