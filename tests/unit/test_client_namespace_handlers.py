"""Unit tests for ``ClientNamespace`` inbound message dispatch (task 9.1).

Covers the five handlers wired in task 9.1:

* ``on_login_request`` -> :class:`AuthService` -> :class:`SessionManager`
  -> reply ``login_response``. ``DepositRequiredError`` is mapped to
  ``ok=false, reason='deposit_required'`` (Req 7.4); auth failure is
  mapped to ``ok=false, reason=<auth reason>`` (Req 7.2); success
  populates ``maphien``, ``dongiagio``, ``sodu``, ``hoten`` (Req 7.3).
* ``on_order_request`` -> :class:`OrderService.create` -> reply
  ``order_response`` (Req 7.6).
* ``on_support_request`` -> :class:`SupportService.submit` -> reply
  ``support_ack`` (Req 7.7).
* ``on_logout_request`` -> :class:`SessionManager.end` -> reply
  ``logout_response`` with the final cost and invoice id (Req 7.8).
* ``on_command_ack`` -> :meth:`LockController.resolve_ack` (Req 5.2).
* Decode failures write an ``INVALID_MESSAGE`` log row and drop the
  message (Req 4.4).
"""
from __future__ import annotations

import asyncio
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

import pytest

from server.app.socket.client_namespace import ClientNamespace
from server.app.services.session_manager import (
    DepositRequiredError,
    PriceMissingError,
    CustomerNotFoundError,
)


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------
class FakeAuthService:
    def __init__(self, mapping: Optional[Dict[str, int]] = None) -> None:
        self.mapping: Dict[str, int] = dict(mapping or {})
        # Customer credentials map: (username, password) -> result
        self.customers: Dict[Tuple[str, str], SimpleNamespace] = {}

    async def verify_machine_token(self, token: Optional[str]) -> Optional[int]:
        return self.mapping.get(token) if isinstance(token, str) else None

    async def verify_customer(self, username: str, password: str) -> SimpleNamespace:
        result = self.customers.get((username, password))
        if result is not None:
            return result
        return SimpleNamespace(
            ok=False,
            makhachhang=None,
            hoten=None,
            sodu=None,
            reason="invalid_credentials",
        )


class FakeVPNDetector:
    def __init__(self, ip_to_mamay: Optional[Dict[str, int]] = None) -> None:
        self._map = dict(ip_to_mamay or {})

    async def bind(self, sid: str, ip: str, mamay: int) -> None:
        return None

    async def resolve_ip(self, ip: str) -> Optional[int]:
        return self._map.get(ip)

    async def upsert_pending(self, ip: str, default_name: str) -> Optional[int]:
        return None


class FakePresenceTracker:
    async def on_connect(self, mamay: int) -> None:
        return None

    async def on_disconnect(self, mamay: int) -> None:
        return None


class FakeLogService:
    def __init__(self) -> None:
        self.entries: List[Dict[str, Any]] = []

    async def append(
        self,
        action: str,
        target_type: Optional[str],
        target_id: Optional[int],
        actor: Dict[str, Any],
        details: Optional[Dict[str, Any]] = None,
    ) -> int:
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
    """Drives ``start`` / ``end`` outcomes for each test."""

    def __init__(self) -> None:
        self.start_calls: List[Tuple[int, int]] = []
        self.end_calls: List[Tuple[int, str]] = []
        self.start_result: Optional[SimpleNamespace] = None
        self.start_error: Optional[BaseException] = None
        self.end_cost: Decimal = Decimal("0")
        self.end_error: Optional[BaseException] = None
        self.invoice_map: Dict[int, int] = {}

    async def start(self, makhachhang: int, mamay: int) -> SimpleNamespace:
        self.start_calls.append((int(makhachhang), int(mamay)))
        if self.start_error is not None:
            raise self.start_error
        return self.start_result or SimpleNamespace(
            maphien=1001,
            dongiagio=Decimal("12000"),
            sodu=Decimal("50000"),
            server_time=None,
        )

    async def end(self, maphien: int, reason: str) -> Decimal:
        self.end_calls.append((int(maphien), str(reason)))
        if self.end_error is not None:
            raise self.end_error
        return self.end_cost

    def last_invoice_for_session(self, maphien: int) -> Optional[int]:
        return self.invoice_map.get(int(maphien))


class FakeOrderService:
    def __init__(self) -> None:
        self.calls: List[Tuple[int, Optional[int], Any]] = []
        self.result: Optional[SimpleNamespace] = None
        self.error: Optional[BaseException] = None

    async def create(self, makhachhang: int, maphien: Optional[int], items: Any) -> Any:
        self.calls.append((int(makhachhang), maphien, items))
        if self.error is not None:
            raise self.error
        return self.result or SimpleNamespace(
            madondichvu=42, total=Decimal("25000"), status="ĐÃ GỌI"
        )


class FakeSupportService:
    def __init__(self) -> None:
        self.calls: List[Tuple[int, int, str]] = []
        self.ticket_id: Any = 7
        self.error: Optional[BaseException] = None

    async def submit(self, makhachhang: int, mamay: int, body: str) -> Any:
        self.calls.append((int(makhachhang), int(mamay), str(body)))
        if self.error is not None:
            raise self.error
        return self.ticket_id


class FakeLockController:
    def __init__(self) -> None:
        self.calls: List[Tuple[str, str]] = []

    def resolve_ack(self, command_id: str, status: str) -> bool:
        self.calls.append((str(command_id), str(status)))
        return True


class FakeRealtime:
    """Captures emits + bind_customer calls."""

    def __init__(self) -> None:
        self.emits: List[Tuple[int, str, Dict[str, Any]]] = []
        self.bound_customers: List[Tuple[int, str]] = []

    async def emit_to_machine(self, mamay: int, event: str, data: dict) -> None:
        self.emits.append((int(mamay), event, dict(data)))

    async def bind_customer(self, makhachhang: int, sid: str) -> None:
        self.bound_customers.append((int(makhachhang), str(sid)))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _run(coro):
    return asyncio.run(coro)


def _build_namespace(
    *,
    auth: Optional[FakeAuthService] = None,
    vpn: Optional[FakeVPNDetector] = None,
    presence: Optional[FakePresenceTracker] = None,
    log: Optional[FakeLogService] = None,
    sessions_mgr: Optional[FakeSessionManager] = None,
    order: Optional[FakeOrderService] = None,
    support: Optional[FakeSupportService] = None,
    lock: Optional[FakeLockController] = None,
    rt: Optional[FakeRealtime] = None,
) -> Tuple[ClientNamespace, FakeRealtime]:
    auth = auth or FakeAuthService(mapping={"good": 42})
    vpn = vpn or FakeVPNDetector(ip_to_mamay={"26.1.2.3": 42})
    presence = presence or FakePresenceTracker()
    log = log or FakeLogService()
    rt = rt or FakeRealtime()
    ns = ClientNamespace(
        auth_service=auth,
        vpn_detector=vpn,
        presence_tracker=presence,
        log_service=log,
        session_manager=sessions_mgr,
        order_service=order,
        support_service=support,
        lock_controller=lock,
        realtime_server=rt,
    )
    return ns, rt


def _connect(ns: ClientNamespace, sid: str = "sid-1") -> None:
    _run(
        ns.on_connect(
            sid,
            {"REMOTE_ADDR": "26.1.2.3"},
            auth={"machine_token": "good"},
        )
    )


def _login(
    ns: ClientNamespace,
    *,
    sid: str = "sid-1",
    username: str = "alice",
    password: str = "secret",
) -> None:
    _run(
        ns.on_login_request(
            sid, {"username": username, "password": password}
        )
    )


# ---------------------------------------------------------------------------
# on_login_request
# ---------------------------------------------------------------------------
class TestLoginRequest:
    def test_success_starts_session_and_replies(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        auth.customers[("alice", "secret")] = SimpleNamespace(
            ok=True,
            makhachhang=7,
            hoten="Alice",
            sodu=Decimal("100000"),
            reason=None,
        )
        sm = FakeSessionManager()
        sm.start_result = SimpleNamespace(
            maphien=1001,
            dongiagio=Decimal("12000"),
            sodu=Decimal("100000"),
            server_time=None,
        )
        ns, rt = _build_namespace(auth=auth, sessions_mgr=sm)
        _connect(ns)
        _login(ns)

        assert sm.start_calls == [(7, 42)]
        assert rt.bound_customers == [(7, "sid-1")]
        # The reply must be a ``login_response`` to MAMAY=42.
        emits = [e for e in rt.emits if e[1] == "login_response"]
        assert len(emits) == 1
        mamay, event, data = emits[0]
        assert mamay == 42
        assert data["ok"] is True
        assert data["maphien"] == 1001
        assert data["dongiagio"] == pytest.approx(12000.0)
        assert data["sodu"] == pytest.approx(100000.0)
        assert data["hoten"] == "Alice"
        # Per-sid bookkeeping was updated.
        sess = ns.session_for("sid-1")
        assert sess["makhachhang"] == 7
        assert sess["maphien"] == 1001

    def test_invalid_credentials_replies_failure(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        sm = FakeSessionManager()
        ns, rt = _build_namespace(auth=auth, sessions_mgr=sm)
        _connect(ns)
        _login(ns, username="bogus", password="x")

        assert sm.start_calls == []
        emits = [e for e in rt.emits if e[1] == "login_response"]
        assert len(emits) == 1
        _, _, data = emits[0]
        assert data == {"ok": False, "reason": "invalid_credentials"}

    def test_deposit_required_maps_to_reason(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        auth.customers[("alice", "secret")] = SimpleNamespace(
            ok=True, makhachhang=7, hoten="Alice", sodu=Decimal("0"), reason=None,
        )
        sm = FakeSessionManager()
        sm.start_error = DepositRequiredError(7, Decimal("0"))
        ns, rt = _build_namespace(auth=auth, sessions_mgr=sm)
        _connect(ns)
        _login(ns)

        emits = [e for e in rt.emits if e[1] == "login_response"]
        assert len(emits) == 1
        _, _, data = emits[0]
        assert data == {"ok": False, "reason": "deposit_required"}
        # Per-sid bookkeeping was NOT updated since the session never started.
        sess = ns.session_for("sid-1")
        assert sess["makhachhang"] is None
        assert sess["maphien"] is None

    def test_invalid_payload_logs_invalid_message(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        log = FakeLogService()
        sm = FakeSessionManager()
        ns, rt = _build_namespace(auth=auth, log=log, sessions_mgr=sm)
        _connect(ns)
        # Drop the connect log entries so we can assert on the new row.
        log.entries.clear()

        # ``username`` is required by the schema; sending only password
        # must trigger an ``INVALID_MESSAGE`` log row and no reply.
        _run(ns.on_login_request("sid-1", {"password": "x"}))

        assert sm.start_calls == []
        assert rt.emits == []
        invalid = [e for e in log.entries if e["action"] == "INVALID_MESSAGE"]
        assert len(invalid) == 1
        assert invalid[0]["details"]["type"] == "login_request"

    def test_session_manager_unavailable_replies_internal(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        auth.customers[("alice", "secret")] = SimpleNamespace(
            ok=True, makhachhang=7, hoten="Alice",
            sodu=Decimal("100000"), reason=None,
        )
        # No session manager wired -> reply must surface a clean reason.
        ns, rt = _build_namespace(auth=auth, sessions_mgr=None)
        _connect(ns)
        _login(ns)

        emits = [e for e in rt.emits if e[1] == "login_response"]
        assert len(emits) == 1
        _, _, data = emits[0]
        assert data == {"ok": False, "reason": "session_manager_unavailable"}


# ---------------------------------------------------------------------------
# on_order_request
# ---------------------------------------------------------------------------
class TestOrderRequest:
    def test_creates_order_and_replies(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        auth.customers[("alice", "secret")] = SimpleNamespace(
            ok=True, makhachhang=7, hoten="Alice",
            sodu=Decimal("50000"), reason=None,
        )
        sm = FakeSessionManager()
        order = FakeOrderService()
        order.result = SimpleNamespace(
            madondichvu=99, total=Decimal("30000"), status="ĐÃ GỌI"
        )
        ns, rt = _build_namespace(auth=auth, sessions_mgr=sm, order=order)
        _connect(ns)
        _login(ns)
        rt.emits.clear()

        _run(
            ns.on_order_request(
                "sid-1", {"items": [{"madichvu": 1, "soluong": 2}]}
            )
        )

        assert order.calls == [(7, 1001, [{"madichvu": 1, "soluong": 2}])]
        emits = [e for e in rt.emits if e[1] == "order_response"]
        assert len(emits) == 1
        _, _, data = emits[0]
        assert data == {"madondichvu": 99, "total": 30000.0, "status": "ĐÃ GỌI"}

    def test_drops_when_not_logged_in(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        order = FakeOrderService()
        ns, rt = _build_namespace(auth=auth, order=order)
        _connect(ns)
        # No login -> ``makhachhang`` is None, so the request must be dropped.
        _run(
            ns.on_order_request(
                "sid-1", {"items": [{"madichvu": 1, "soluong": 1}]}
            )
        )
        assert order.calls == []
        assert rt.emits == []

    def test_invalid_payload_logs_and_drops(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        log = FakeLogService()
        order = FakeOrderService()
        ns, rt = _build_namespace(auth=auth, log=log, order=order)
        _connect(ns)
        log.entries.clear()
        # ``items`` must be a non-empty array -> empty list violates schema.
        _run(ns.on_order_request("sid-1", {"items": []}))
        assert order.calls == []
        assert rt.emits == []
        invalid = [e for e in log.entries if e["action"] == "INVALID_MESSAGE"]
        assert len(invalid) == 1
        assert invalid[0]["details"]["type"] == "order_request"


# ---------------------------------------------------------------------------
# on_support_request
# ---------------------------------------------------------------------------
class TestSupportRequest:
    def test_submits_and_replies_with_ticket_id(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        auth.customers[("alice", "secret")] = SimpleNamespace(
            ok=True, makhachhang=7, hoten="Alice",
            sodu=Decimal("50000"), reason=None,
        )
        sm = FakeSessionManager()
        support = FakeSupportService()
        support.ticket_id = 555
        ns, rt = _build_namespace(auth=auth, sessions_mgr=sm, support=support)
        _connect(ns)
        _login(ns)
        rt.emits.clear()

        _run(ns.on_support_request("sid-1", {"body": "Help, the screen is frozen"}))

        assert support.calls == [(7, 42, "Help, the screen is frozen")]
        emits = [e for e in rt.emits if e[1] == "support_ack"]
        assert len(emits) == 1
        _, _, data = emits[0]
        assert data == {"ticket_id": "555"}

    def test_invalid_payload_drops(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        log = FakeLogService()
        support = FakeSupportService()
        ns, rt = _build_namespace(auth=auth, log=log, support=support)
        _connect(ns)
        log.entries.clear()
        # ``body`` is required.
        _run(ns.on_support_request("sid-1", {}))
        assert support.calls == []
        invalid = [e for e in log.entries if e["action"] == "INVALID_MESSAGE"]
        assert len(invalid) == 1


# ---------------------------------------------------------------------------
# on_logout_request
# ---------------------------------------------------------------------------
class TestLogoutRequest:
    def test_ends_session_and_replies(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        auth.customers[("alice", "secret")] = SimpleNamespace(
            ok=True, makhachhang=7, hoten="Alice",
            sodu=Decimal("50000"), reason=None,
        )
        sm = FakeSessionManager()
        sm.end_cost = Decimal("12345")
        sm.invoice_map[1001] = 9001
        ns, rt = _build_namespace(auth=auth, sessions_mgr=sm)
        _connect(ns)
        _login(ns)
        rt.emits.clear()

        _run(ns.on_logout_request("sid-1", {}))

        assert sm.end_calls == [(1001, "logout_request")]
        emits = [e for e in rt.emits if e[1] == "logout_response"]
        assert len(emits) == 1
        _, _, data = emits[0]
        assert data == {"final_cost": 12345.0, "mahoadon": 9001}
        # Per-sid customer / session bookkeeping was cleared so a stray
        # follow-up message will be ignored.
        sess = ns.session_for("sid-1")
        assert sess["makhachhang"] is None
        assert sess["maphien"] is None

    def test_drops_when_no_active_session(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        sm = FakeSessionManager()
        ns, rt = _build_namespace(auth=auth, sessions_mgr=sm)
        _connect(ns)
        # No login was performed -> end must NOT be called.
        _run(ns.on_logout_request("sid-1", {}))
        assert sm.end_calls == []
        assert rt.emits == []


# ---------------------------------------------------------------------------
# on_command_ack
# ---------------------------------------------------------------------------
class TestCommandAck:
    def test_resolves_lock_controller_future(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        lock = FakeLockController()
        ns, _rt = _build_namespace(auth=auth, lock=lock)
        _connect(ns)
        _run(
            ns.on_command_ack(
                "sid-1", {"command_id": "abc123", "status": "ok"}
            )
        )
        assert lock.calls == [("abc123", "ok")]

    def test_invalid_payload_does_not_resolve(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        log = FakeLogService()
        lock = FakeLockController()
        ns, _rt = _build_namespace(auth=auth, log=log, lock=lock)
        _connect(ns)
        log.entries.clear()
        # ``status`` is constrained by the schema's enum.
        _run(
            ns.on_command_ack(
                "sid-1", {"command_id": "abc", "status": "weird"}
            )
        )
        assert lock.calls == []
        invalid = [e for e in log.entries if e["action"] == "INVALID_MESSAGE"]
        assert len(invalid) == 1
        assert invalid[0]["details"]["type"] == "command_ack"

    def test_unknown_sid_is_noop(self) -> None:
        auth = FakeAuthService(mapping={"good": 42})
        lock = FakeLockController()
        ns, _rt = _build_namespace(auth=auth, lock=lock)
        # Don't call _connect first.
        _run(
            ns.on_command_ack(
                "ghost", {"command_id": "abc", "status": "ok"}
            )
        )
        assert lock.calls == []
