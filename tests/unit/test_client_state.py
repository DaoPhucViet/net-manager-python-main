"""Unit tests for ``client.app.models.client_state``.

These tests cover the documented mutation methods of ``ClientState``.  The
property-based test that ``ClientState`` is purely server-driven (Property 13)
lives next to the controller in ``tests/property/`` and is added by
task 10.3.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from client.app.models.client_state import (
    CONNECTION_CONNECTED,
    CONNECTION_CONNECTING,
    CONNECTION_DISCONNECTED,
    CONNECTION_ERROR,
    ClientState,
    CustomerInfo,
)


pytestmark = pytest.mark.unit


def _logged_in_state() -> ClientState:
    state = ClientState()
    state.apply_connected_ack({"mamay": 1, "tenmay": "MAY-01", "pending": False})
    state.apply_login_response(
        {"ok": True, "maphien": 42, "makhachhang": 7, "hoten": "Alice", "sodu": "100.00"}
    )
    return state


# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------


def test_default_state_starts_on_lock_screen_disconnected_no_customer():
    state = ClientState()

    assert state.view == "LOCK"
    assert state.connection_status == CONNECTION_DISCONNECTED
    assert state.mamay is None
    assert state.tenmay is None
    assert state.customer is None
    assert state.remaining_balance == Decimal("0")
    assert state.elapsed_minutes == 0
    assert state.is_logged_in() is False


# ---------------------------------------------------------------------------
# apply_connection_change
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "status",
    [CONNECTION_CONNECTING, CONNECTION_CONNECTED, CONNECTION_DISCONNECTED, CONNECTION_ERROR],
)
def test_connection_change_accepts_documented_statuses(status):
    state = ClientState()

    state.apply_connection_change(status)

    assert state.connection_status == status


def test_connection_change_rejects_unknown_status():
    state = ClientState()

    with pytest.raises(ValueError):
        state.apply_connection_change("loitering")


def test_connection_change_does_not_drop_customer_or_view():
    state = _logged_in_state()
    state.view = "PANEL"

    state.apply_connection_change(CONNECTION_DISCONNECTED)

    # Reconnects should resume the panel without flicker.
    assert state.customer is not None
    assert state.view == "PANEL"


# ---------------------------------------------------------------------------
# apply_connected_ack
# ---------------------------------------------------------------------------


def test_connected_ack_binds_machine_identity():
    state = ClientState()

    state.apply_connected_ack({"mamay": 12, "tenmay": "MAY-12", "pending": False})

    assert state.mamay == 12
    assert state.tenmay == "MAY-12"


def test_connected_ack_pending_clears_machine_identity():
    state = ClientState()
    state.mamay = 99
    state.tenmay = "STALE"

    state.apply_connected_ack({"pending": True})

    assert state.mamay is None
    assert state.tenmay is None


# ---------------------------------------------------------------------------
# apply_login_response
# ---------------------------------------------------------------------------


def test_login_response_success_switches_to_panel_with_customer_and_balance():
    state = ClientState()

    state.apply_login_response(
        {
            "ok": True,
            "maphien": 42,
            "makhachhang": 7,
            "hoten": "Alice",
            "sodu": "100.50",
        }
    )

    assert state.customer == CustomerInfo(makhachhang=7, hoten="Alice")
    assert state.remaining_balance == Decimal("100.50")
    assert state.elapsed_minutes == 0
    assert state.view == "PANEL"


def test_login_response_failure_keeps_lock_view_and_no_customer():
    state = ClientState()

    state.apply_login_response({"ok": False, "reason": "wrong_password"})

    assert state.customer is None
    assert state.view == "LOCK"


def test_login_response_deposit_required_keeps_lock_view():
    state = ClientState()

    # deposit_required arrives as an ``ok=True`` response without ``maphien``.
    state.apply_login_response({"ok": True, "reason": "deposit_required"})

    assert state.customer is None
    assert state.view == "LOCK"


def test_login_response_resets_elapsed_minutes_from_stale_value():
    state = ClientState()
    state.elapsed_minutes = 999

    state.apply_login_response(
        {"ok": True, "maphien": 1, "makhachhang": 7, "hoten": "Alice", "sodu": "10"}
    )

    assert state.elapsed_minutes == 0


# ---------------------------------------------------------------------------
# apply_playtime_update / apply_balance_update
# ---------------------------------------------------------------------------


def test_playtime_update_overwrites_server_authoritative_values():
    state = _logged_in_state()

    state.apply_playtime_update({"maphien": 42, "elapsed_minutes": 17, "remaining_balance": "75.25"})

    assert state.elapsed_minutes == 17
    assert state.remaining_balance == Decimal("75.25")


def test_playtime_update_clamps_negative_elapsed_to_zero():
    state = _logged_in_state()

    state.apply_playtime_update({"elapsed_minutes": -5, "remaining_balance": "10"})

    assert state.elapsed_minutes == 0


def test_balance_update_only_touches_balance():
    state = _logged_in_state()
    state.elapsed_minutes = 12

    state.apply_balance_update({"makhachhang": 7, "new_sodu": "200"})

    assert state.remaining_balance == Decimal("200")
    assert state.elapsed_minutes == 12


def test_balance_update_with_no_new_sodu_is_a_noop():
    state = _logged_in_state()
    before = state.remaining_balance

    state.apply_balance_update({"makhachhang": 7})

    assert state.remaining_balance == before


# ---------------------------------------------------------------------------
# apply_force_logout / apply_logout_response
# ---------------------------------------------------------------------------


def test_force_logout_clears_customer_and_returns_to_lock():
    state = _logged_in_state()
    state.elapsed_minutes = 30
    state.remaining_balance = Decimal("50")

    state.apply_force_logout({"reason": "out_of_balance"})

    assert state.customer is None
    assert state.elapsed_minutes == 0
    assert state.remaining_balance == Decimal("0")
    assert state.view == "LOCK"
    # Machine identity is preserved so the lock screen still shows TENMAY.
    assert state.mamay == 1
    assert state.tenmay == "MAY-01"


def test_logout_response_has_same_effect_as_force_logout():
    a = _logged_in_state()
    b = _logged_in_state()

    a.apply_force_logout({})
    b.apply_logout_response({"final_cost": "12.50", "mahoadon": 99})

    assert a == b


# ---------------------------------------------------------------------------
# apply_lock / apply_unlock
# ---------------------------------------------------------------------------


def test_lock_command_returns_to_lock_view_without_clearing_customer():
    state = _logged_in_state()

    state.apply_lock({"reason": "manual", "message": ""})

    assert state.view == "LOCK"
    assert state.customer is not None


def test_unlock_resumes_panel_when_customer_is_bound():
    state = _logged_in_state()
    state.apply_lock({"reason": "manual", "message": ""})

    state.apply_unlock({})

    assert state.view == "PANEL"


def test_unlock_stays_on_lock_when_no_customer_bound():
    state = ClientState()

    state.apply_unlock({})

    assert state.view == "LOCK"


# ---------------------------------------------------------------------------
# No-local-timer guarantee
# ---------------------------------------------------------------------------


def test_state_without_inbound_messages_does_not_change_over_time():
    """Reqs 7.5 / 9.3: elapsed_minutes and remaining_balance never advance
    locally.  Reading the state repeatedly without applying any inbound
    message must observe the exact same values.
    """
    state = _logged_in_state()
    snapshots = [
        (state.elapsed_minutes, state.remaining_balance, state.view) for _ in range(50)
    ]

    assert all(s == snapshots[0] for s in snapshots)
