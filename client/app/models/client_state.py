"""
ClientState - in-memory model that the Client_App views render.

This module implements the ``ClientState`` dataclass mandated by Requirement
7.5 and Requirement 9.3 of the ``game-cafe-system-revamp`` spec.

Design rules enforced here
--------------------------

1. **Server-authoritative**.  ``ClientState`` is mutated *exclusively* by
   inbound Socket.IO messages received from the server.  The class therefore
   exposes a small set of named ``apply_*`` methods, one per inbound message
   type listed in the design's *Realtime message catalogue*.  Any logic that
   would compute elapsed time or remaining balance locally is intentionally
   absent.
2. **No local timers**.  ``ClientState`` does *not* schedule, hold or trigger
   any ``QTimer`` / ``asyncio`` task.  Elapsed minutes and remaining balance
   are written only when ``apply_playtime_update`` / ``apply_balance_update``
   is invoked.  This guarantees the property tested by Property 13 of the
   design ("Client display is server-driven"): for any sequence of inbound
   messages, the rendered values equal the most recent values pushed by the
   server.
3. **Explicit view enum**.  ``view`` is restricted to two literal values,
   ``"LOCK"`` and ``"PANEL"``, mirroring the two top-level Client_App views
   defined in the design.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import Any, Literal, Mapping, Optional


# Public type alias for the discriminated view state.
ClientView = Literal["LOCK", "PANEL"]

# Connection status strings.  Keep these as plain strings (rather than an Enum)
# so that the value can flow straight into the lock screen's status label
# without an extra translation layer.  The set is closed and documented here;
# callers must use one of these constants.
CONNECTION_DISCONNECTED = "disconnected"
CONNECTION_CONNECTING = "connecting"
CONNECTION_CONNECTED = "connected"
CONNECTION_ERROR = "error"

_VALID_CONNECTION_STATUSES = frozenset(
    {
        CONNECTION_DISCONNECTED,
        CONNECTION_CONNECTING,
        CONNECTION_CONNECTED,
        CONNECTION_ERROR,
    }
)


@dataclass(frozen=True)
class CustomerInfo:
    """Minimal customer projection that the Client_App needs to render.

    The server is responsible for resolving ``MAKHACHHANG`` and ``HOTEN``;
    the client never queries the database directly.
    """

    makhachhang: int
    hoten: str


@dataclass
class ClientState:
    """In-memory state of the Client_App.

    Fields map 1:1 to the spec (Requirement 7.5 / 9.3).  The dataclass is
    mutable on purpose: each ``apply_*`` method rewrites the relevant fields
    in place.  Views read these fields synchronously from the Qt main thread.

    Important
    ---------
    Do **not** add a tick / timer here.  ``elapsed_minutes`` and
    ``remaining_balance`` may only be updated through ``apply_playtime_update``
    / ``apply_balance_update``.  Any code that would advance these values
    without an inbound socket message violates Requirement 9.3 and breaks
    Property 13.
    """

    # Realtime channel state (updated by ``apply_connection_change``).
    connection_status: str = CONNECTION_DISCONNECTED

    # Identity of the machine, populated from ``connected_ack``.
    mamay: Optional[int] = None
    tenmay: Optional[str] = None

    # The currently logged-in customer, ``None`` while on the lock screen.
    customer: Optional[CustomerInfo] = None

    # Server-driven session figures; ``Decimal`` is used to preserve the
    # exact ``KHACHHANG.SODU`` precision (NUMERIC(12,2) in QLQG).
    remaining_balance: Decimal = field(default_factory=lambda: Decimal("0"))
    elapsed_minutes: int = 0

    # Top-level view discriminator.  Defaults to ``"LOCK"`` because the
    # Client_App boots into the lock screen (Requirement 2.1).
    view: ClientView = "LOCK"

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def snapshot(self) -> "ClientState":
        """Return a shallow copy, useful for diffing in tests / views."""
        return replace(self)

    def is_logged_in(self) -> bool:
        """Convenience predicate; true iff a customer context exists."""
        return self.customer is not None

    # ------------------------------------------------------------------
    # Mutation methods - one per inbound message type
    # ------------------------------------------------------------------

    def apply_connection_change(self, status: str) -> None:
        """Apply a Realtime_Channel connection state transition.

        ``status`` must be one of ``CONNECTION_*`` constants.  When the
        channel drops we keep ``customer`` and ``view`` so that an automatic
        reconnect (Requirement 4.6) can resume the panel without a flicker;
        only the connection indicator is updated.
        """
        if status not in _VALID_CONNECTION_STATUSES:
            raise ValueError(
                f"unknown connection_status {status!r}; expected one of "
                f"{sorted(_VALID_CONNECTION_STATUSES)}"
            )
        self.connection_status = status

    def apply_connected_ack(self, data: Mapping[str, Any]) -> None:
        """Bind the resolved machine identity from a ``connected_ack``.

        The server resolves the VPN IP to ``MAMAY`` and ``TENMAY`` and pushes
        them once per connection.  Pending registrations leave ``mamay`` and
        ``tenmay`` ``None`` so the lock screen can render the placeholder.
        """
        pending = bool(data.get("pending", False))
        if pending:
            self.mamay = None
            self.tenmay = None
            return
        self.mamay = _coerce_int(data.get("mamay"))
        self.tenmay = _coerce_str(data.get("tenmay"))

    def apply_login_response(self, data: Mapping[str, Any]) -> None:
        """Apply the result of a ``login_request``.

        On a successful response containing ``maphien`` and ``hoten`` we
        populate ``customer`` and switch the view to ``PANEL``; the initial
        ``remaining_balance`` is whatever ``sodu`` the server returned.

        ``deposit_required`` and ``ok=False`` responses leave the state
        untouched so the lock screen can show the failure reason while
        keeping the customer on the lock screen (Requirement 7.2 / 7.4).
        """
        if not data.get("ok"):
            # Failure: stay on the lock screen, do not mutate session fields.
            return
        if "maphien" not in data:
            # ``deposit_required`` and similar non-session success paths.
            return

        makhachhang = _coerce_int(data.get("makhachhang"))
        hoten = _coerce_str(data.get("hoten")) or ""
        if makhachhang is None:
            # Defensive: a session can't exist without an authenticated
            # customer identifier.  Treat as a failure.
            return

        self.customer = CustomerInfo(makhachhang=makhachhang, hoten=hoten)
        sodu = data.get("sodu")
        if sodu is not None:
            self.remaining_balance = _coerce_decimal(sodu)
        # A fresh session starts at zero elapsed minutes regardless of any
        # stale value previously displayed on the lock screen.
        self.elapsed_minutes = 0
        self.view = "PANEL"

    def apply_playtime_update(self, data: Mapping[str, Any]) -> None:
        """Apply a ``playtime_update`` push.

        The server is the source of truth for both fields; we never compute
        them locally (Requirement 7.5 / 9.3).
        """
        elapsed = data.get("elapsed_minutes")
        if elapsed is not None:
            self.elapsed_minutes = max(0, _coerce_int(elapsed) or 0)
        balance = data.get("remaining_balance")
        if balance is not None:
            self.remaining_balance = _coerce_decimal(balance)

    def apply_balance_update(self, data: Mapping[str, Any]) -> None:
        """Apply a ``balance_update`` push.

        Only updates ``remaining_balance``.  ``elapsed_minutes`` is owned by
        ``playtime_update`` so a deposit-driven balance change does not
        silently rewind the elapsed-time counter.
        """
        new_sodu = data.get("new_sodu")
        if new_sodu is None:
            return
        self.remaining_balance = _coerce_decimal(new_sodu)

    def apply_force_logout(self, data: Mapping[str, Any]) -> None:  # noqa: ARG002
        """Apply a ``force_logout`` push.

        Clears the in-memory customer context and returns the view to
        ``LOCK`` (Requirement 5.5 / 6.6).  We deliberately keep ``mamay``
        and ``tenmay`` so the lock screen still shows the resolved machine
        identity after the customer is kicked off.
        """
        self.customer = None
        self.elapsed_minutes = 0
        self.remaining_balance = Decimal("0")
        self.view = "LOCK"

    def apply_logout_response(self, data: Mapping[str, Any]) -> None:  # noqa: ARG002
        """Apply a ``logout_response`` to the current state.

        Same effect as ``apply_force_logout``.  Kept as a separate method so
        controllers can connect each Qt signal individually.
        """
        self.apply_force_logout(data)

    def apply_lock(self, data: Mapping[str, Any]) -> None:  # noqa: ARG002
        """Apply a ``lock`` command from Lock_Controller.

        Switches the view back to ``LOCK`` without disturbing ``customer``;
        the operator may unlock momentarily and the panel will resume.
        """
        self.view = "LOCK"

    def apply_unlock(self, data: Mapping[str, Any]) -> None:  # noqa: ARG002
        """Apply an ``unlock`` command.

        If a customer is still bound (i.e. the operator's lock did not also
        force-logout), we resume ``PANEL``; otherwise we stay on ``LOCK``
        so the customer can authenticate.
        """
        self.view = "PANEL" if self.customer is not None else "LOCK"


# ----------------------------------------------------------------------
# Internal coercion helpers
# ----------------------------------------------------------------------


def _coerce_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, bool):
        # ``bool`` is a subclass of ``int`` in Python; reject it explicitly.
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _coerce_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    return str(value)


def _coerce_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int,)) and not isinstance(value, bool):
        return Decimal(value)
    if isinstance(value, float):
        # Convert via str to avoid binary-float artefacts.
        return Decimal(str(value))
    if isinstance(value, str):
        try:
            return Decimal(value)
        except Exception:
            return Decimal("0")
    return Decimal("0")
