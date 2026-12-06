"""Unit tests for :class:`server.app.services.lock_controller.LockController`.

Covers:

* Each command (``lock``, ``unlock``, ``force_logout``, ``force_fullscreen``)
  emits to ``room machine:<mamay>`` with a unique ``command_id`` embedded
  in the payload (Req 5.1, 5.3, 5.4, 5.6).
* The controller awaits ``command_ack`` and resolves the matching future
  via :meth:`LockController.resolve_ack` (Req 5.2).
* On timeout the controller writes a single ``COMMAND_TIMEOUT`` row
  through :class:`LogService` and returns ``status='timeout'`` (Req 5.7).
* ``force_logout`` calls :meth:`SessionManager.force_end_for_machine`
  *before* the message is emitted so billing is finalised first
  (Req 5.4, 5.5, 6.6).
* Late acks for already-cleared command ids are no-ops.
"""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional, Tuple

import pytest

from server.app.services.lock_controller import (
    CommandResult,
    LockController,
)


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Test doubles
# ---------------------------------------------------------------------------
class FakeRealtimeServer:
    """Records every ``emit_to_machine`` call for assertion."""

    def __init__(self) -> None:
        self.emits: List[Tuple[int, str, Dict[str, Any]]] = []
        self._on_emit = None  # type: ignore[assignment]

    def on_emit(self, callback) -> None:
        """Register a callback invoked synchronously after every emit.

        Used to drive the ack dispatcher: the namespace handler in
        production calls ``LockController.resolve_ack`` from the same
        event loop, and the simplest way to model that in unit tests is
        to schedule the resolution as a side-effect of the emit.
        """
        self._on_emit = callback

    async def emit_to_machine(self, mamay: int, event: str, data: dict) -> None:
        self.emits.append((int(mamay), event, dict(data)))
        if self._on_emit is not None:
            self._on_emit(int(mamay), event, dict(data))


class FakeLogService:
    """Captures :meth:`LogService.append` invocations."""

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


class FakeSessionManager:
    """Captures :meth:`force_end_for_machine` calls in order."""

    def __init__(self) -> None:
        self.calls: List[Tuple[int, str]] = []
        self.fail_with: Optional[BaseException] = None

    async def force_end_for_machine(
        self, mamay: int, reason: str
    ) -> Optional[Dict[str, Any]]:
        if self.fail_with is not None:
            raise self.fail_with
        self.calls.append((int(mamay), str(reason)))
        return None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _build(
    *,
    rt: Optional[FakeRealtimeServer] = None,
    log: Optional[FakeLogService] = None,
    sess: Optional[FakeSessionManager] = None,
    timeout: float = 5.0,
) -> Tuple[LockController, FakeRealtimeServer, FakeLogService, FakeSessionManager]:
    rt = rt or FakeRealtimeServer()
    log = log or FakeLogService()
    sess = sess or FakeSessionManager()
    ctrl = LockController(
        realtime_server=rt,
        log_service=log,
        session_manager=sess,
        ack_timeout_seconds=timeout,
    )
    return ctrl, rt, log, sess


def _run(coro):
    return asyncio.run(coro)


def _ack_after_emit(
    ctrl: LockController,
    rt: FakeRealtimeServer,
    *,
    status: str = "ok",
) -> None:
    """Wire the fake server to ack the command synchronously after emit."""

    def _cb(mamay: int, event: str, data: Dict[str, Any]) -> None:
        ctrl.resolve_ack(data["command_id"], status)

    rt.on_emit(_cb)


# ---------------------------------------------------------------------------
# Happy path - each command emits and resolves
# ---------------------------------------------------------------------------
class TestCommandsEmitAndAck:
    def test_lock_emits_with_command_id_and_returns_ok(self) -> None:
        ctrl, rt, log, _ = _build()
        _ack_after_emit(ctrl, rt)

        result = _run(ctrl.lock(42, reason="manual", message="locked"))

        assert isinstance(result, CommandResult)
        assert result.status == "ok"
        assert len(rt.emits) == 1
        mamay, event, payload = rt.emits[0]
        assert mamay == 42
        assert event == "lock"
        assert payload["reason"] == "manual"
        assert payload["message"] == "locked"
        assert isinstance(payload["command_id"], str)
        assert payload["command_id"] == result.command_id
        assert len(payload["command_id"]) == 16  # secrets.token_hex(8)
        # No timeout log entry on success.
        assert log.entries == []

    def test_unlock_emits_empty_payload_with_command_id(self) -> None:
        ctrl, rt, _, _ = _build()
        _ack_after_emit(ctrl, rt)

        result = _run(ctrl.unlock(7))

        assert result.status == "ok"
        mamay, event, payload = rt.emits[0]
        assert mamay == 7
        assert event == "unlock"
        assert set(payload.keys()) == {"command_id"}

    def test_force_fullscreen_emits_with_command_id(self) -> None:
        ctrl, rt, _, _ = _build()
        _ack_after_emit(ctrl, rt)

        result = _run(ctrl.force_fullscreen(11))

        assert result.status == "ok"
        mamay, event, payload = rt.emits[0]
        assert mamay == 11
        assert event == "force_fullscreen"
        assert set(payload.keys()) == {"command_id"}

    def test_each_command_uses_a_unique_command_id(self) -> None:
        ctrl, rt, _, _ = _build()
        _ack_after_emit(ctrl, rt)

        a = _run(ctrl.lock(1))
        b = _run(ctrl.lock(1))
        c = _run(ctrl.unlock(1))
        d = _run(ctrl.force_fullscreen(1))

        ids = {a.command_id, b.command_id, c.command_id, d.command_id}
        assert len(ids) == 4

    def test_resolve_ack_carries_status_through(self) -> None:
        ctrl, rt, _, _ = _build()
        _ack_after_emit(ctrl, rt, status="error")

        result = _run(ctrl.lock(42))

        assert result.status == "error"


# ---------------------------------------------------------------------------
# Timeout path - Req 5.7
# ---------------------------------------------------------------------------
class TestTimeout:
    def test_timeout_writes_command_timeout_log_and_returns_timeout(self) -> None:
        # No ack callback is wired, so the future never resolves.
        ctrl, rt, log, _ = _build(timeout=0.05)

        result = _run(ctrl.lock(99, reason="manual", message=""))

        assert result.status == "timeout"
        assert len(log.entries) == 1
        entry = log.entries[0]
        assert entry["action"] == "COMMAND_TIMEOUT"
        assert entry["target_type"] == "MAYTRAM"
        assert entry["target_id"] == 99
        assert entry["actor"]["type"] == "SYSTEM"
        assert entry["details"]["event"] == "lock"
        assert entry["details"]["command_id"] == result.command_id
        assert entry["details"]["timeout_seconds"] == pytest.approx(0.05)

    def test_timeout_clears_pending_entry(self) -> None:
        ctrl, _, _, _ = _build(timeout=0.05)

        _run(ctrl.lock(1))

        assert ctrl.pending_command_ids == ()

    def test_timeout_logs_per_command(self) -> None:
        ctrl, _, log, _ = _build(timeout=0.02)

        _run(ctrl.lock(1))
        _run(ctrl.unlock(1))
        _run(ctrl.force_fullscreen(1))

        actions = [e["action"] for e in log.entries]
        events = [e["details"]["event"] for e in log.entries]
        assert actions == ["COMMAND_TIMEOUT"] * 3
        assert events == ["lock", "unlock", "force_fullscreen"]


# ---------------------------------------------------------------------------
# force_logout - Req 5.4, 5.5, 6.6
# ---------------------------------------------------------------------------
class TestForceLogout:
    def test_force_logout_finalises_session_before_emit(self) -> None:
        ctrl, rt, _, sess = _build()
        order: List[str] = []

        async def _force_end(mamay: int, reason: str) -> None:
            order.append(f"finalise:{mamay}:{reason}")

        # Replace the captured fake with a recording one that also
        # captures relative ordering.
        sess.force_end_for_machine = _force_end  # type: ignore[assignment]

        def _cb(mamay: int, event: str, data: Dict[str, Any]) -> None:
            order.append(f"emit:{event}")
            ctrl.resolve_ack(data["command_id"], "ok")

        rt.on_emit(_cb)

        result = _run(ctrl.force_logout(42, reason="operator"))

        assert result.status == "ok"
        # Finalisation must happen strictly before the emit.
        assert order == ["finalise:42:operator", "emit:force_logout"]

    def test_force_logout_emits_force_logout_event_with_reason(self) -> None:
        ctrl, rt, _, _ = _build()
        _ack_after_emit(ctrl, rt)

        _run(ctrl.force_logout(5, reason="out_of_balance"))

        assert len(rt.emits) == 1
        mamay, event, payload = rt.emits[0]
        assert mamay == 5
        assert event == "force_logout"
        assert payload["reason"] == "out_of_balance"
        assert "command_id" in payload

    def test_force_logout_skips_finalisation_when_no_session_manager(self) -> None:
        rt = FakeRealtimeServer()
        log = FakeLogService()
        ctrl = LockController(
            realtime_server=rt, log_service=log, session_manager=None
        )
        _ack_after_emit(ctrl, rt)

        result = _run(ctrl.force_logout(1, reason="operator"))

        assert result.status == "ok"
        # Only the emit happened.
        assert len(rt.emits) == 1

    def test_force_logout_logs_finalise_failure_but_still_emits(self) -> None:
        ctrl, rt, log, sess = _build()
        sess.fail_with = RuntimeError("DB exploded")
        _ack_after_emit(ctrl, rt)

        result = _run(ctrl.force_logout(8, reason="operator"))

        assert result.status == "ok"
        # Finalise failure was logged...
        actions = [e["action"] for e in log.entries]
        assert "FORCE_LOGOUT_FINALISE_FAILED" in actions
        failure_entry = next(
            e for e in log.entries if e["action"] == "FORCE_LOGOUT_FINALISE_FAILED"
        )
        assert failure_entry["target_id"] == 8
        assert failure_entry["details"]["error"] == "DB exploded"
        assert failure_entry["details"]["error_type"] == "RuntimeError"
        # ...and the lock-screen push still happened.
        events = [e for _, e, _ in rt.emits]
        assert events == ["force_logout"]

    def test_set_session_manager_after_construction(self) -> None:
        rt = FakeRealtimeServer()
        log = FakeLogService()
        sess = FakeSessionManager()
        ctrl = LockController(
            realtime_server=rt, log_service=log, session_manager=None
        )
        ctrl.set_session_manager(sess)
        _ack_after_emit(ctrl, rt)

        _run(ctrl.force_logout(3, reason="operator"))

        assert sess.calls == [(3, "operator")]


# ---------------------------------------------------------------------------
# resolve_ack edge cases
# ---------------------------------------------------------------------------
class TestResolveAck:
    def test_resolve_ack_for_unknown_id_returns_false(self) -> None:
        ctrl, _, _, _ = _build()
        assert ctrl.resolve_ack("nope", "ok") is False

    def test_resolve_ack_with_empty_command_id_returns_false(self) -> None:
        ctrl, _, _, _ = _build()
        assert ctrl.resolve_ack("", "ok") is False

    def test_resolve_ack_after_completion_is_noop(self) -> None:
        ctrl, rt, _, _ = _build()
        _ack_after_emit(ctrl, rt)

        result = _run(ctrl.lock(1))

        # The pending entry has been cleared, so a late ack must not blow up.
        assert ctrl.resolve_ack(result.command_id, "ok") is False

    def test_resolve_ack_coerces_non_string_status(self) -> None:
        # Drive the controller manually so we can inspect the future's value.
        async def _scenario() -> CommandResult:
            ctrl, rt, _, _ = _build(timeout=2.0)
            # Schedule the ack with a non-string status after the emit.
            captured: Dict[str, str] = {}

            def _cb(mamay: int, event: str, data: Dict[str, Any]) -> None:
                captured["cid"] = data["command_id"]
                # type: ignore[arg-type] - exercising defensive coercion.
                ctrl.resolve_ack(captured["cid"], None)  # type: ignore[arg-type]

            rt.on_emit(_cb)
            return await ctrl.lock(1)

        result = asyncio.run(_scenario())
        assert result.status == "error"


# ---------------------------------------------------------------------------
# Constructor / contract checks
# ---------------------------------------------------------------------------
class TestConstructor:
    def test_pending_command_ids_initially_empty(self) -> None:
        ctrl, _, _, _ = _build()
        assert ctrl.pending_command_ids == ()

    def test_dispatch_rejects_none_mamay(self) -> None:
        ctrl, _, _, _ = _build()
        with pytest.raises(ValueError):
            _run(ctrl.lock(None))  # type: ignore[arg-type]
