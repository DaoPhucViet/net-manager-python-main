"""Property-based tests for LockController command timeout.

Implements **Property 7: Command timeout** from the
``game-cafe-system-revamp`` design document.

Validates: Requirements 5.7

The property states that for any
:class:`server.app.services.lock_controller.LockController` command in
``{lock, unlock, force_logout, force_fullscreen}``, when no
``command_ack`` arrives within the configured timeout the controller:

* writes exactly one ``COMMAND_TIMEOUT`` row through ``LogService`` with
  ``target_type='MAYTRAM'``, the dispatched ``MAMAY`` in ``target_id``,
  the originating event name and the resolved ``command_id`` in
  ``details``, and the configured ``timeout_seconds`` value;
* returns a :class:`CommandResult` with ``status='timeout'`` and the
  same ``command_id`` that was emitted;
* clears its in-flight bookkeeping so a late ack is a no-op.

Hypothesis varies the command name, the target ``MAMAY`` and the timeout
value across each example. The fakes used here are the same
``FakeRealtimeServer``/``FakeLogService``/``FakeSessionManager`` that
back the unit tests, intentionally re-imported so the property exercises
the real :class:`LockController` without spinning up a Socket.IO runtime.
"""
from __future__ import annotations

import asyncio

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.lock_controller import (
    CommandResult,
    LockController,
)
from tests.unit.test_lock_controller import (
    FakeLogService,
    FakeRealtimeServer,
    FakeSessionManager,
)


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _run(coro):
    """Synchronously drive an async coroutine inside a Hypothesis example."""
    return asyncio.run(coro)


async def _invoke(ctrl: LockController, command: str, mamay: int) -> CommandResult:
    """Dispatch ``command`` against ``ctrl`` and return the result.

    Each command receives the keyword arguments documented in the design
    so the emitted payload matches what the namespace handler would
    produce in production.
    """
    if command == "lock":
        return await ctrl.lock(mamay, reason="manual", message="")
    if command == "unlock":
        return await ctrl.unlock(mamay)
    if command == "force_logout":
        return await ctrl.force_logout(mamay, reason="operator")
    if command == "force_fullscreen":
        return await ctrl.force_fullscreen(mamay)
    raise AssertionError(f"unknown command: {command}")  # pragma: no cover


def _build(timeout: float) -> tuple[
    LockController, FakeRealtimeServer, FakeLogService, FakeSessionManager
]:
    """Construct a fresh controller wired to in-memory fakes.

    The fakes intentionally do not schedule any ``command_ack``: the
    awaited future therefore never resolves and the controller must hit
    its :class:`asyncio.TimeoutError` branch.
    """
    rt = FakeRealtimeServer()
    log = FakeLogService()
    sess = FakeSessionManager()
    ctrl = LockController(
        realtime_server=rt,
        log_service=log,
        session_manager=sess,
        ack_timeout_seconds=timeout,
    )
    return ctrl, rt, log, sess


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------
_command = st.sampled_from(("lock", "unlock", "force_logout", "force_fullscreen"))
_mamay = st.integers(min_value=1, max_value=10**6)
# Keep timeouts small enough that the property suite stays fast, but
# non-zero so ``asyncio.wait_for`` actually exercises the timeout path.
_timeout = st.floats(
    min_value=0.001,
    max_value=0.05,
    allow_nan=False,
    allow_infinity=False,
)


# ---------------------------------------------------------------------------
# Property 7 - any unacked command yields status='timeout' and one log row.
# ---------------------------------------------------------------------------
@given(command=_command, mamay=_mamay, timeout=_timeout)
@settings(
    max_examples=60,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_unacked_command_returns_timeout_and_logs_command_timeout(
    command: str, mamay: int, timeout: float
) -> None:
    """Validates: Requirements 5.7

    Without a ``command_ack`` arriving within ``timeout`` seconds, every
    :class:`LockController` command must:

    * return :class:`CommandResult` with ``status='timeout'`` and the
      same ``command_id`` that was emitted;
    * append exactly one ``COMMAND_TIMEOUT`` audit row whose
      ``details`` reflect the originating event, the resolved command id
      and the configured timeout;
    * clear its pending bookkeeping so a late ack cannot resolve the
      already-completed command.
    """
    ctrl, rt, log, _sess = _build(timeout=timeout)

    result = _run(_invoke(ctrl, command, mamay))

    # The controller signals the timeout outcome to its caller.
    assert isinstance(result, CommandResult)
    assert result.status == "timeout"
    assert isinstance(result.command_id, str) and result.command_id

    # The emit happened exactly once with the matching command id.
    assert len(rt.emits) == 1
    emit_mamay, emit_event, emit_payload = rt.emits[0]
    assert emit_mamay == mamay
    assert emit_event == command
    assert emit_payload["command_id"] == result.command_id

    # Exactly one COMMAND_TIMEOUT row was appended through LogService.
    timeout_entries = [e for e in log.entries if e["action"] == "COMMAND_TIMEOUT"]
    assert len(timeout_entries) == 1
    entry = timeout_entries[0]
    assert entry["target_type"] == "MAYTRAM"
    assert entry["target_id"] == mamay
    assert entry["actor"]["type"] == "SYSTEM"
    assert entry["details"]["event"] == command
    assert entry["details"]["command_id"] == result.command_id
    assert entry["details"]["timeout_seconds"] == pytest.approx(timeout)

    # Pending bookkeeping is cleared; a late ack is a no-op.
    assert ctrl.pending_command_ids == ()
    assert ctrl.resolve_ack(result.command_id, "ok") is False


# ---------------------------------------------------------------------------
# Property 7 - repeated unacked commands accumulate one timeout row per call,
# each tagged with its own event and command id.
# ---------------------------------------------------------------------------
@given(
    commands=st.lists(_command, min_size=1, max_size=4),
    mamay=_mamay,
    timeout=_timeout,
)
@settings(
    max_examples=30,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_repeated_unacked_commands_log_one_timeout_row_each(
    commands: list[str], mamay: int, timeout: float
) -> None:
    """Validates: Requirements 5.7

    Issuing ``n`` commands without any acks must produce ``n``
    :class:`CommandResult` instances all with ``status='timeout'`` and
    ``n`` corresponding ``COMMAND_TIMEOUT`` log rows (one per emit) in
    dispatch order, each carrying its own unique ``command_id``.
    """
    ctrl, rt, log, _sess = _build(timeout=timeout)

    results: list[CommandResult] = []
    for cmd in commands:
        results.append(_run(_invoke(ctrl, cmd, mamay)))

    # Every command timed out and command ids are unique.
    assert all(r.status == "timeout" for r in results)
    assert len({r.command_id for r in results}) == len(results)

    # The emit log mirrors the input order, one entry per command.
    assert len(rt.emits) == len(commands)
    for (emit_mamay, emit_event, emit_payload), cmd, result in zip(
        rt.emits, commands, results
    ):
        assert emit_mamay == mamay
        assert emit_event == cmd
        assert emit_payload["command_id"] == result.command_id

    # Exactly one COMMAND_TIMEOUT row per command, in dispatch order.
    timeout_entries = [e for e in log.entries if e["action"] == "COMMAND_TIMEOUT"]
    assert len(timeout_entries) == len(commands)
    for entry, cmd, result in zip(timeout_entries, commands, results):
        assert entry["target_type"] == "MAYTRAM"
        assert entry["target_id"] == mamay
        assert entry["actor"]["type"] == "SYSTEM"
        assert entry["details"]["event"] == cmd
        assert entry["details"]["command_id"] == result.command_id
        assert entry["details"]["timeout_seconds"] == pytest.approx(timeout)

    # No leftover bookkeeping after the burst of timeouts.
    assert ctrl.pending_command_ids == ()
