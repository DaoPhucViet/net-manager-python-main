"""Reusable :class:`MachineCard` widget for the Server_Dashboard.

This module implements task 12.4 of the Game Cafe System Revamp spec.

The card renders the four machine fields the operator needs at a glance:

* ``TENMAY``       — machine identifier (e.g. ``MAY-01``)
* ``LOAIMAY``      — machine class (e.g. ``PC``, ``PS5``)
* ``TRANGTHAI``    — machine state in Vietnamese, one of
  ``TRỐNG | ĐANG SỬ DỤNG | BẢO TRÌ | KHÓA | OFFLINE``
* current customer's display name (when a session is active)
* current customer's remaining balance (when a session is active)

The card colour is **not** hard-coded in Python. Instead, the widget sets a
dynamic Qt property ``status`` to one of four design-token names declared in
``server/app/views/theme.qss``::

    MachineCard[status="idle"]      -> --color-status-idle
    MachineCard[status="in-use"]    -> --color-status-in-use
    MachineCard[status="error"]     -> --color-status-error
    MachineCard[status="offline"]   -> --color-status-offline

The QSS engine then resolves the matching token rule. This keeps the four
status colours as a single source of truth in the stylesheet (Req 1.4).

A pure helper :func:`status_token` is exposed at module scope so that unit
tests can validate the ``TRANGTHAI -> design-token`` mapping without
booting Qt.

Requirements: 1.3, 1.4
"""
from __future__ import annotations

from typing import Optional

# ----------------------------------------------------------------------------
# Pure helper (no Qt dependency) — covered by unit tests.
# ----------------------------------------------------------------------------

# TRANGTHAI values are the Vietnamese strings persisted in MAYTRAM.TRANGTHAI
# and emitted by the PresenceTracker. The mapping is defined by Req 1.4 and
# the design "Token" table in design.md.
_STATUS_MAP = {
    "TRỐNG": "idle",
    "ĐANG SỬ DỤNG": "in-use",
    "BẢO TRÌ": "error",
    "KHÓA": "error",
    "OFFLINE": "offline",
}

# Fallback used when an unrecognised TRANGTHAI is supplied. Choosing
# ``offline`` keeps the card visually muted instead of leaking a misleading
# colour, which matches the "no silent client trust" design principle.
_DEFAULT_TOKEN = "offline"

# Public set of valid token names — handy for property tests.
VALID_TOKENS = frozenset({"idle", "in-use", "error", "offline"})


def status_token(trangthai: Optional[str]) -> str:
    """Resolve a ``TRANGTHAI`` string to one of four design-token names.

    Parameters
    ----------
    trangthai:
        The machine state as stored in ``MAYTRAM.TRANGTHAI`` or emitted by
        ``PresenceTracker.status``. Leading/trailing whitespace is ignored.
        ``None`` and unknown values resolve to ``"offline"``.

    Returns
    -------
    str
        One of ``"idle" | "in-use" | "error" | "offline"``.
    """
    if trangthai is None:
        return _DEFAULT_TOKEN
    return _STATUS_MAP.get(trangthai.strip(), _DEFAULT_TOKEN)


# ----------------------------------------------------------------------------
# Qt widget — only imported lazily so unit tests can import this module to
# exercise ``status_token`` without PyQt5 installed.
# ----------------------------------------------------------------------------

try:  # pragma: no cover - import guard, exercised by smoke tests.
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget

    _QT_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised on environments w/o PyQt5.
    _QT_AVAILABLE = False


def _format_balance(remaining_balance: Optional[float]) -> str:
    """Render the remaining balance for display.

    ``None`` is rendered as an em dash so the layout never collapses.
    Non-``None`` values are formatted as integer Vietnamese ``đ`` amounts
    with thousands separators.
    """
    if remaining_balance is None:
        return "—"
    try:
        return f"{int(round(float(remaining_balance))):,} đ"
    except (TypeError, ValueError):
        return "—"


def _format_customer(customer_name: Optional[str]) -> str:
    """Render the current customer's display name; em dash when absent."""
    if customer_name is None or not str(customer_name).strip():
        return "—"
    return str(customer_name).strip()


if _QT_AVAILABLE:

    class MachineCard(QFrame):
        """Card widget describing a single ``MAYTRAM`` row.

        Parameters
        ----------
        tenmay:
            Machine identifier (``MAYTRAM.TENMAY``).
        loaimay:
            Machine class (``MAYTRAM.LOAIMAY``).
        trangthai:
            One of ``TRỐNG | ĐANG SỬ DỤNG | BẢO TRÌ | KHÓA | OFFLINE``.
        customer_name:
            Display name of the customer currently in session, or ``None``.
        remaining_balance:
            Remaining account balance for the active customer, or ``None``.
        parent:
            Optional Qt parent widget.

        Notes
        -----
        The widget exposes its data via four ``QLabel`` children so that the
        complementary property tests (tasks 12.5 and 12.6) can introspect
        the rendered text without screen-grabbing the widget.
        """

        # Object name used by QSS selectors and accessibility tooling.
        OBJECT_NAME = "MachineCard"

        def __init__(
            self,
            tenmay: str,
            loaimay: str,
            trangthai: str,
            customer_name: Optional[str] = None,
            remaining_balance: Optional[float] = None,
            parent: Optional["QWidget"] = None,
        ) -> None:
            super().__init__(parent)
            self.setObjectName(self.OBJECT_NAME)
            self.setFrameShape(QFrame.StyledPanel)
            self.setFrameShadow(QFrame.Raised)
            self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)

            # Build the static layout once; ``update`` only mutates label text
            # and the dynamic ``status`` property.
            layout = QVBoxLayout(self)
            layout.setContentsMargins(12, 12, 12, 12)
            layout.setSpacing(4)

            self._tenmay_label = QLabel(self)
            self._tenmay_label.setObjectName("MachineCardTenmay")
            font = self._tenmay_label.font()
            font.setBold(True)
            font.setPointSize(font.pointSize() + 2)
            self._tenmay_label.setFont(font)

            self._loaimay_label = QLabel(self)
            self._loaimay_label.setObjectName("MachineCardLoaimay")

            self._trangthai_label = QLabel(self)
            self._trangthai_label.setObjectName("MachineCardTrangthai")

            self._customer_label = QLabel(self)
            self._customer_label.setObjectName("MachineCardCustomer")
            self._customer_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

            self._balance_label = QLabel(self)
            self._balance_label.setObjectName("MachineCardBalance")
            self._balance_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

            for label in (
                self._tenmay_label,
                self._loaimay_label,
                self._trangthai_label,
                self._customer_label,
                self._balance_label,
            ):
                layout.addWidget(label)

            # Apply the initial values via the same code-path used by refresh.
            self.refresh(
                tenmay=tenmay,
                loaimay=loaimay,
                trangthai=trangthai,
                customer_name=customer_name,
                remaining_balance=remaining_balance,
            )

        # --------------------------------------------------------------
        # Public API
        # --------------------------------------------------------------

        def refresh(
            self,
            *,
            tenmay: Optional[str] = None,
            loaimay: Optional[str] = None,
            trangthai: Optional[str] = None,
            customer_name: Optional[str] = None,
            remaining_balance: Optional[float] = None,
        ) -> None:
            """Update any subset of fields and re-resolve the status colour.

            ``None`` for ``customer_name`` / ``remaining_balance`` clears
            those rows. ``None`` for ``tenmay`` / ``loaimay`` / ``trangthai``
            leaves the existing value untouched so callers can issue partial
            updates from incremental Socket.IO events.
            """
            if tenmay is not None:
                self._tenmay = str(tenmay)
                self._tenmay_label.setText(self._tenmay)

            if loaimay is not None:
                self._loaimay = str(loaimay)
                self._loaimay_label.setText(self._loaimay)

            if trangthai is not None:
                self._trangthai = str(trangthai)
                self._trangthai_label.setText(self._trangthai)
                self._apply_status_property(self._trangthai)

            # ``customer_name`` and ``remaining_balance`` are always assigned
            # from the call so that passing ``None`` clears the row when a
            # session ends.
            self._customer_name = customer_name
            self._customer_label.setText(_format_customer(customer_name))

            self._remaining_balance = remaining_balance
            self._balance_label.setText(_format_balance(remaining_balance))

            # Schedule a Qt repaint via the C++ base method so the override
            # does not break the parent widget's normal repaint flow.
            QFrame.update(self)

        # ``update`` is the public name mandated by the task description.
        # We delegate to :meth:`refresh` so internal call-sites can use
        # ``QFrame.update(self)`` (no kwargs) for a plain repaint without
        # accidentally clearing the customer row.
        def update(self, *args, **kwargs) -> None:  # type: ignore[override]
            """Refresh card fields, or trigger a Qt repaint when called bare.

            Calling ``card.update()`` with no arguments preserves the
            ``QWidget.update()`` semantics (request a repaint). Passing any
            keyword in :py:meth:`refresh`'s signature refreshes that field.
            """
            if not args and not kwargs:
                QFrame.update(self)
                return
            if args:
                # Disallow positional args to avoid ambiguity with the Qt
                # repaint overloads (``update(QRect)`` / ``update(int, ...)``).
                raise TypeError(
                    "MachineCard.update() takes only keyword arguments; "
                    "use refresh(...) or call update() with no positional args."
                )
            self.refresh(**kwargs)

        # --------------------------------------------------------------
        # Read-only accessors used by tests and controllers.
        # --------------------------------------------------------------

        @property
        def tenmay(self) -> str:
            return self._tenmay

        @property
        def loaimay(self) -> str:
            return self._loaimay

        @property
        def trangthai(self) -> str:
            return self._trangthai

        @property
        def customer_name(self) -> Optional[str]:
            return self._customer_name

        @property
        def remaining_balance(self) -> Optional[float]:
            return self._remaining_balance

        def status(self) -> str:
            """Return the resolved design-token name for the current state."""
            return status_token(self._trangthai)

        # --------------------------------------------------------------
        # Internal helpers
        # --------------------------------------------------------------

        def _apply_status_property(self, trangthai: str) -> None:
            """Set the dynamic ``status`` property and re-polish the style.

            Re-polishing is required by Qt for dynamic-property-based QSS
            selectors to take effect after construction.
            """
            token = status_token(trangthai)
            self.setProperty("status", token)
            style = self.style()
            if style is not None:
                style.unpolish(self)
                style.polish(self)

else:  # pragma: no cover - exercised when PyQt5 is unavailable.

    class MachineCard:  # type: ignore[no-redef]
        """Stub raised when :mod:`PyQt5` is missing.

        The pure :func:`status_token` helper is still importable so unit
        tests that only exercise the mapping continue to work.
        """

        def __init__(self, *args, **kwargs) -> None:
            raise ImportError(
                "MachineCard requires PyQt5 to be installed. "
                "Install the server requirements (`pip install -r "
                "server/requirements.txt`) before instantiating the widget."
            )


__all__ = ["MachineCard", "status_token", "VALID_TOKENS"]
