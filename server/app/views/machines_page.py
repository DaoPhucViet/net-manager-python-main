"""Server Dashboard — :class:`MachinesPage` (task 13.1).

Renders the ``Machines`` page of the Server_Dashboard:

* A left pane with a ``QGridLayout`` of :class:`~server.app.views.machine_card.MachineCard`
  widgets that **re-flows on resize** so that no card is clipped between
  1024–1920 px window widths and no horizontal scrollbar appears
  (Req 1.5).
* The IPMAY (VPN IP) value is rendered for **every** row, including when the
  registry is empty — in that case a single placeholder slot is rendered so
  the operator still sees the IPMAY column (Req 8.7, 8.8).
* A right-side detail panel that lists the machine identifier, VPN IP, the
  current session summary and four remote-action buttons:
  ``lock``, ``unlock``, ``force_logout`` and ``force_fullscreen``
  (Req 1.7, 3.1).
* Every destructive action goes through a confirmation dialog that names the
  affected machine identifier *before* the controller emits its signal
  (Req 3.7).

The widget is intentionally decoupled from the operator namespace: it
emits Qt signals (``lock_clicked``, ``unlock_clicked`` …) which the
``server.app.controllers`` layer wires to ``LockController``.

The pure :func:`compute_columns` helper is exposed at module scope so the
re-flow rule can be exercised by property tests without booting Qt
(task 13.2 / Property 39).

Validates: Requirements 1.5, 1.7, 3.1, 3.7, 8.7, 8.8.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable, List, Mapping, Optional, Sequence

# ---------------------------------------------------------------------------
# Pure helper — covered by unit tests without PyQt5.
# ---------------------------------------------------------------------------

#: Default visual width of a :class:`MachineCard` including grid spacing.
#: Tuned so the dashboard renders 4 columns at 1024 px and 7 columns at
#: 1920 px, matching the bounds in Req 1.5.
DEFAULT_CARD_WIDTH: int = 240

#: Spacing between cards in the ``QGridLayout``.
GRID_SPACING: int = 12

#: Outer margins around the grid (left/top/right/bottom).
GRID_MARGIN: int = 12


def compute_columns(width: int, card_width: int = DEFAULT_CARD_WIDTH) -> int:
    """Return the number of card columns that fit in ``width`` pixels.

    The helper is the single source of truth for the grid re-flow rule and
    is exposed at module scope so unit tests and property tests can
    exercise it without instantiating any Qt widget.

    Parameters
    ----------
    width:
        The available horizontal space in pixels (typically the viewport
        width of the page minus the detail panel).  Negative or zero values
        are coerced to ``1`` so the function never returns ``0``.
    card_width:
        The visual width of a single card including its inter-card spacing.
        Must be positive; non-positive values are coerced to
        :data:`DEFAULT_CARD_WIDTH`.

    Returns
    -------
    int
        ``max(1, floor(width / card_width))``.  At least one column is
        always returned so the page never collapses to zero cards even at
        sub-card widths.
    """
    if not isinstance(width, (int, float)):
        raise TypeError("width must be numeric")
    if not isinstance(card_width, (int, float)):
        raise TypeError("card_width must be numeric")
    if card_width <= 0:
        card_width = DEFAULT_CARD_WIDTH
    if width <= 0:
        return 1
    columns = int(width) // int(card_width)
    return max(1, columns)


# ---------------------------------------------------------------------------
# Qt-based widget — guarded so callers without PyQt5 can still import the
# pure helper above.
# ---------------------------------------------------------------------------

try:  # pragma: no cover - import guard, exercised by smoke tests.
    from PyQt5.QtCore import Qt, pyqtSignal, pyqtSlot
    from PyQt5.QtWidgets import (
        QFrame,
        QGridLayout,
        QHBoxLayout,
        QLabel,
        QMessageBox,
        QPushButton,
        QScrollArea,
        QSizePolicy,
        QSplitter,
        QStackedLayout,
        QVBoxLayout,
        QWidget,
    )

    _QT_AVAILABLE = True
except ImportError:  # pragma: no cover - environments without PyQt5.
    _QT_AVAILABLE = False


# Sentinel mamay used by the empty placeholder row (Req 8.8).  ``None`` would
# be ambiguous because ``mamay`` is otherwise an ``int``; using a dedicated
# sentinel makes the empty state unambiguous in tests.
_EMPTY_PLACEHOLDER_MAMAY: int = -1


# ---------------------------------------------------------------------------
# Lightweight machine descriptor used by the page when the caller does not
# pass a fully-populated ``Maytram`` row.  Accepts any object that has the
# attributes we read: ``mamay``, ``tenmay``, ``loaimay``, ``trangthai``,
# ``ipmay`` (and optionally ``customer_name`` and ``remaining_balance``
# from an active session).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _MachineView:
    """Internal view-model wrapping a ``Maytram`` row + session overlay."""

    mamay: int
    tenmay: str
    loaimay: str
    trangthai: str
    ipmay: Optional[str]
    customer_name: Optional[str] = None
    remaining_balance: Optional[float] = None
    session_summary: Optional[str] = None

    @classmethod
    def from_any(cls, obj: Any) -> "_MachineView":
        """Build a ``_MachineView`` from a ``Maytram`` instance or a dict."""
        if isinstance(obj, _MachineView):
            return obj
        if isinstance(obj, Mapping):
            getter = obj.get
        else:
            def getter(name, default=None):  # type: ignore[no-redef]
                return getattr(obj, name, default)
        return cls(
            mamay=int(getter("mamay")),
            tenmay=str(getter("tenmay") or ""),
            loaimay=str(getter("loaimay") or ""),
            trangthai=str(getter("trangthai") or ""),
            ipmay=(None if getter("ipmay") in (None, "") else str(getter("ipmay"))),
            customer_name=(
                None if getter("customer_name") in (None, "") else str(getter("customer_name"))
            ),
            remaining_balance=getter("remaining_balance"),
            session_summary=(
                None if getter("session_summary") in (None, "") else str(getter("session_summary"))
            ),
        )


def _format_ipmay(ipmay: Optional[str]) -> str:
    """Render the IPMAY value for display.  Empty values become an em dash."""
    if ipmay is None or not str(ipmay).strip():
        return "—"
    return str(ipmay).strip()


if _QT_AVAILABLE:
    # The local import keeps the pure helper above usable without PyQt5.
    from server.app.views.machine_card import MachineCard

    # ------------------------------------------------------------------
    # MachineCardSlot — composite cell rendering a card + IPMAY label.
    # ------------------------------------------------------------------

    class _MachineCardSlot(QFrame):
        """A grid cell that always renders the IPMAY value (Req 8.7, 8.8)."""

        clicked = pyqtSignal(int)  # emits ``mamay``

        def __init__(
            self,
            view: _MachineView,
            *,
            parent: Optional[QWidget] = None,
        ) -> None:
            super().__init__(parent)
            self.setObjectName("MachineCardSlot")
            self.setFrameShape(QFrame.NoFrame)
            self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
            self._view = view

            layout = QVBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(4)

            if view.mamay == _EMPTY_PLACEHOLDER_MAMAY:
                # Empty registry placeholder: still render the IPMAY row so
                # the operator can see the column even before any machine
                # has been confirmed (Req 8.8).
                self._card: Optional[MachineCard] = None
                placeholder = QLabel("Chưa có máy nào đăng ký", self)
                placeholder.setObjectName("MachinesPagePlaceholder")
                placeholder.setAlignment(Qt.AlignCenter)
                layout.addWidget(placeholder)
            else:
                self._card = MachineCard(
                    tenmay=view.tenmay,
                    loaimay=view.loaimay,
                    trangthai=view.trangthai,
                    customer_name=view.customer_name,
                    remaining_balance=view.remaining_balance,
                    parent=self,
                )
                layout.addWidget(self._card)

            ip_row = QHBoxLayout()
            ip_row.setContentsMargins(0, 0, 0, 0)
            ip_row.setSpacing(4)
            self._ip_caption = QLabel("IPMAY:", self)
            self._ip_caption.setObjectName("MachinesPageIpmayCaption")
            self._ip_value = QLabel(_format_ipmay(view.ipmay), self)
            self._ip_value.setObjectName("MachinesPageIpmayValue")
            self._ip_value.setTextInteractionFlags(Qt.TextSelectableByMouse)
            ip_row.addWidget(self._ip_caption)
            ip_row.addWidget(self._ip_value, 1)
            layout.addLayout(ip_row)

        # -- public API ------------------------------------------------

        @property
        def view(self) -> _MachineView:
            return self._view

        @property
        def ipmay_label(self) -> QLabel:
            return self._ip_value

        @property
        def card(self) -> Optional[MachineCard]:
            return self._card

        def is_placeholder(self) -> bool:
            return self._view.mamay == _EMPTY_PLACEHOLDER_MAMAY

        # -- mouse handling --------------------------------------------

        def mousePressEvent(self, event):  # type: ignore[override]
            if event.button() == Qt.LeftButton and not self.is_placeholder():
                self.clicked.emit(self._view.mamay)
            super().mousePressEvent(event)

    # ------------------------------------------------------------------
    # DetailPanel — right-hand side of the splitter.
    # ------------------------------------------------------------------

    class _DetailPanel(QFrame):
        """Detail panel for the currently selected machine (Req 1.7, 3.1)."""

        lock_requested = pyqtSignal(int)
        unlock_requested = pyqtSignal(int)
        force_logout_requested = pyqtSignal(int)
        force_fullscreen_requested = pyqtSignal(int)
        issue_token_requested = pyqtSignal(int)

        def __init__(self, parent: Optional[QWidget] = None) -> None:
            super().__init__(parent)
            self.setObjectName("MachinesPageDetail")
            self.setFrameShape(QFrame.StyledPanel)
            self.setMinimumWidth(280)
            self._view: Optional[_MachineView] = None

            layout = QVBoxLayout(self)
            layout.setContentsMargins(16, 16, 16, 16)
            layout.setSpacing(8)

            self._header = QLabel("Chi tiết máy", self)
            self._header.setObjectName("MachinesPageDetailHeader")
            font = self._header.font()
            font.setBold(True)
            font.setPointSize(font.pointSize() + 1)
            self._header.setFont(font)
            layout.addWidget(self._header)

            self._mamay_label = self._make_field(layout, "Mã máy:")
            self._tenmay_label = self._make_field(layout, "Tên máy:")
            self._loaimay_label = self._make_field(layout, "Loại máy:")
            self._trangthai_label = self._make_field(layout, "Trạng thái:")
            self._ipmay_label = self._make_field(layout, "VPN IP:")

            session_caption = QLabel("Phiên hiện tại:", self)
            session_caption.setObjectName("MachinesPageDetailSessionCaption")
            layout.addWidget(session_caption)
            self._session_label = QLabel("—", self)
            self._session_label.setObjectName("MachinesPageDetailSessionValue")
            self._session_label.setWordWrap(True)
            layout.addWidget(self._session_label)

            layout.addStretch(1)

            actions_caption = QLabel("Lệnh điều khiển từ xa:", self)
            actions_caption.setObjectName("MachinesPageDetailActionsCaption")
            layout.addWidget(actions_caption)

            self._lock_btn = QPushButton("Lock", self)
            self._lock_btn.setObjectName("MachinesPageBtnLock")
            self._unlock_btn = QPushButton("Unlock", self)
            self._unlock_btn.setObjectName("MachinesPageBtnUnlock")
            self._force_logout_btn = QPushButton("Force logout", self)
            self._force_logout_btn.setObjectName("MachinesPageBtnForceLogout")
            self._force_fullscreen_btn = QPushButton("Fullscreen", self)
            self._force_fullscreen_btn.setObjectName("MachinesPageBtnFullscreen")

            self._issue_token_btn = QPushButton("🔑 Issue Token", self)
            self._issue_token_btn.setObjectName("MachinesPageBtnIssueToken")

            for btn in (
                self._lock_btn,
                self._unlock_btn,
                self._force_logout_btn,
                self._force_fullscreen_btn,
                self._issue_token_btn,
            ):
                btn.setMinimumHeight(36)
                layout.addWidget(btn)

            self._lock_btn.clicked.connect(self._on_lock_clicked)
            self._unlock_btn.clicked.connect(self._on_unlock_clicked)
            self._force_logout_btn.clicked.connect(self._on_force_logout_clicked)
            self._force_fullscreen_btn.clicked.connect(
                self._on_force_fullscreen_clicked
            )
            self._issue_token_btn.clicked.connect(self._on_issue_token_clicked)

            # Confirmation hook — overridable by tests so the dialog does
            # not block the event loop.  Returns ``True`` if the action
            # should proceed.
            self._confirm_callable: Callable[[str, str], bool] = self._default_confirm

            self.clear()

        # ------------------------------------------------------------------
        # Helpers
        # ------------------------------------------------------------------

        def _make_field(self, layout: QVBoxLayout, caption_text: str) -> QLabel:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(6)
            caption = QLabel(caption_text, self)
            caption.setObjectName("MachinesPageDetailCaption")
            value = QLabel("—", self)
            value.setObjectName("MachinesPageDetailValue")
            value.setTextInteractionFlags(Qt.TextSelectableByMouse)
            value.setWordWrap(True)
            row.addWidget(caption)
            row.addWidget(value, 1)
            layout.addLayout(row)
            return value

        # ------------------------------------------------------------------
        # Public API
        # ------------------------------------------------------------------

        def set_confirmation_callable(
            self, fn: Callable[[str, str], bool]
        ) -> None:
            """Override the confirmation dialog (used by tests)."""
            self._confirm_callable = fn

        def show_machine(self, view: Optional[_MachineView]) -> None:
            self._view = view
            if view is None or view.mamay == _EMPTY_PLACEHOLDER_MAMAY:
                self.clear()
                return

            self._mamay_label.setText(str(view.mamay))
            self._tenmay_label.setText(view.tenmay or "—")
            self._loaimay_label.setText(view.loaimay or "—")
            self._trangthai_label.setText(view.trangthai or "—")
            self._ipmay_label.setText(_format_ipmay(view.ipmay))
            self._session_label.setText(self._format_session_summary(view))
            self._set_buttons_enabled(True)

        def clear(self) -> None:
            self._view = None
            self._mamay_label.setText("—")
            self._tenmay_label.setText("—")
            self._loaimay_label.setText("—")
            self._trangthai_label.setText("—")
            self._ipmay_label.setText("—")
            self._session_label.setText("—")
            self._set_buttons_enabled(False)

        @property
        def current_view(self) -> Optional[_MachineView]:
            return self._view

        # ------------------------------------------------------------------
        # Slots
        # ------------------------------------------------------------------

        @pyqtSlot()
        def _on_lock_clicked(self) -> None:
            self._dispatch("lock", self.lock_requested)

        @pyqtSlot()
        def _on_unlock_clicked(self) -> None:
            self._dispatch("unlock", self.unlock_requested)

        @pyqtSlot()
        def _on_force_logout_clicked(self) -> None:
            self._dispatch("force_logout", self.force_logout_requested)

        @pyqtSlot()
        def _on_force_fullscreen_clicked(self) -> None:
            self._dispatch("force_fullscreen", self.force_fullscreen_requested)

        @pyqtSlot()
        def _on_issue_token_clicked(self) -> None:
            """Issue a new machine token and display it in a copyable dialog."""
            view = self._view
            if view is None or view.mamay == _EMPTY_PLACEHOLDER_MAMAY:
                return

            mamay = int(view.mamay)
            tenmay = view.tenmay or f"MAMAY={mamay}"

            # Confirm before issuing (revokes any existing token)
            answer = QMessageBox.question(
                self,
                "Cấp Machine Token",
                f"Cấp token mới cho máy {tenmay}?\n\n"
                "Token cũ (nếu có) sẽ bị thu hồi. "
                "Token mới chỉ hiển thị MỘT LẦN — hãy copy ngay.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return

            # Run the async issue_machine_token in the current event loop
            import asyncio
            try:
                from server.database.db import Database
                from server.app.repositories import KhachhangRepo, MachineTokenRepo
                from server.app.services.auth_service import AuthService

                async def _issue():
                    db = Database()
                    auth = AuthService(KhachhangRepo(db), MachineTokenRepo(db))
                    token = await auth.issue_machine_token(mamay)
                    await db.close()
                    return token

                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # We are inside qasync — schedule and wait via a future
                    import concurrent.futures
                    future = asyncio.ensure_future(_issue())
                    # Use a nested event processing loop to wait
                    from PyQt5.QtWidgets import QApplication
                    while not future.done():
                        QApplication.processEvents()
                    token = future.result()
                else:
                    token = loop.run_until_complete(_issue())

                # Show token in a dialog with selectable text
                msg = QMessageBox(self)
                msg.setWindowTitle("Machine Token — Copy ngay!")
                msg.setIcon(QMessageBox.Information)
                msg.setText(
                    f"Token cho máy <b>{tenmay}</b> (MAMAY={mamay}):"
                )
                msg.setInformativeText(
                    "Copy token bên dưới vào file machine_token.txt trên máy khách.\n"
                    "Token này CHỈ HIỂN THỊ MỘT LẦN."
                )
                msg.setDetailedText(token)
                # Make the detailed text area wider and selectable
                msg.setStyleSheet("QTextEdit { min-width: 500px; font-family: Consolas; }")
                msg.exec_()

            except Exception as exc:
                QMessageBox.critical(
                    self,
                    "Lỗi cấp token",
                    f"Không thể cấp token cho {tenmay}:\n{exc}",
                )

        # ------------------------------------------------------------------
        # Internals
        # ------------------------------------------------------------------

        def _dispatch(self, action: str, signal) -> None:
            view = self._view
            if view is None or view.mamay == _EMPTY_PLACEHOLDER_MAMAY:
                return
            title, body = self._format_confirmation(action, view)
            if not self._confirm_callable(title, body):
                return
            signal.emit(int(view.mamay))

        @staticmethod
        def _format_confirmation(action: str, view: _MachineView) -> tuple[str, str]:
            human = {
                "lock": "Khoá máy",
                "unlock": "Mở khoá máy",
                "force_logout": "Buộc đăng xuất",
                "force_fullscreen": "Bật toàn màn hình",
            }.get(action, action)
            identifier = f"MAMAY={view.mamay} ({view.tenmay or 'không tên'})"
            title = f"Xác nhận: {human}"
            body = (
                f"Bạn có chắc muốn {human.lower()} cho máy {identifier}? "
                f"Thao tác này sẽ tác động trực tiếp tới máy được chọn."
            )
            return title, body

        def _default_confirm(self, title: str, body: str) -> bool:
            answer = QMessageBox.question(
                self,
                title,
                body,
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            return answer == QMessageBox.Yes

        @staticmethod
        def _format_session_summary(view: _MachineView) -> str:
            if view.session_summary:
                return view.session_summary
            if view.customer_name:
                if view.remaining_balance is not None:
                    try:
                        balance = (
                            f"{int(round(float(view.remaining_balance))):,} đ"
                        )
                    except (TypeError, ValueError):
                        balance = "—"
                    return f"{view.customer_name} (số dư còn {balance})"
                return view.customer_name
            return "Không có phiên đang hoạt động"

        def _set_buttons_enabled(self, enabled: bool) -> None:
            for btn in (
                self._lock_btn,
                self._unlock_btn,
                self._force_logout_btn,
                self._force_fullscreen_btn,
                self._issue_token_btn,
            ):
                btn.setEnabled(enabled)

    # ------------------------------------------------------------------
    # MachinesPage — public widget.
    # ------------------------------------------------------------------

    class MachinesPage(QWidget):
        """Server Dashboard ``Machines`` page.

        Public API
        ----------
        ``set_machines(machines)``
            Populate the grid from an iterable of ``Maytram`` rows or
            mappings with the same fields.
        ``selected_mamay``
            Currently-selected machine identifier or ``None``.
        ``lock_clicked(int)`` / ``unlock_clicked(int)`` /
        ``force_logout_clicked(int)`` / ``force_fullscreen_clicked(int)``
            Qt signals emitted *after* the operator confirms a destructive
            action.  The integer payload is the ``MAMAY`` of the affected
            machine.
        """

        # Public signals consumed by the operator-namespace controller.
        lock_clicked = pyqtSignal(int)
        unlock_clicked = pyqtSignal(int)
        force_logout_clicked = pyqtSignal(int)
        force_fullscreen_clicked = pyqtSignal(int)
        machine_selected = pyqtSignal(int)

        def __init__(
            self,
            parent: Optional[QWidget] = None,
            *,
            card_width: int = DEFAULT_CARD_WIDTH,
        ) -> None:
            super().__init__(parent)
            self.setObjectName("MachinesPage")
            self._card_width = max(1, int(card_width))
            self._slots: List[_MachineCardSlot] = []
            self._views: List[_MachineView] = []
            self._current_columns: int = 1

            outer = QHBoxLayout(self)
            outer.setContentsMargins(0, 0, 0, 0)
            outer.setSpacing(0)

            self._splitter = QSplitter(Qt.Horizontal, self)
            self._splitter.setObjectName("MachinesPageSplitter")
            self._splitter.setChildrenCollapsible(False)

            # ---- left side: scrollable grid of cards -----------------
            self._scroll = QScrollArea(self._splitter)
            self._scroll.setObjectName("MachinesPageScroll")
            self._scroll.setWidgetResizable(True)
            # Disable horizontal scrolling so a clipped card forces the
            # re-flow path instead of producing a horizontal scrollbar
            # (Req 1.5).
            self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

            self._grid_host = QWidget(self._scroll)
            self._grid_host.setObjectName("MachinesPageGridHost")
            self._grid = QGridLayout(self._grid_host)
            self._grid.setContentsMargins(
                GRID_MARGIN, GRID_MARGIN, GRID_MARGIN, GRID_MARGIN
            )
            self._grid.setHorizontalSpacing(GRID_SPACING)
            self._grid.setVerticalSpacing(GRID_SPACING)
            self._grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            self._scroll.setWidget(self._grid_host)

            # ---- right side: detail panel ----------------------------
            self._detail = _DetailPanel(self._splitter)

            self._splitter.addWidget(self._scroll)
            self._splitter.addWidget(self._detail)
            self._splitter.setStretchFactor(0, 1)
            self._splitter.setStretchFactor(1, 0)
            self._splitter.setSizes([800, 320])

            outer.addWidget(self._splitter, 1)

            # Forward detail-panel signals upward.
            self._detail.lock_requested.connect(self.lock_clicked)
            self._detail.unlock_requested.connect(self.unlock_clicked)
            self._detail.force_logout_requested.connect(self.force_logout_clicked)
            self._detail.force_fullscreen_requested.connect(
                self.force_fullscreen_clicked
            )

            # Render an empty placeholder by default so the IPMAY column is
            # always visible (Req 8.8).
            self.set_machines([])

        # ------------------------------------------------------------------
        # Public API
        # ------------------------------------------------------------------

        def set_machines(self, machines: Iterable[Any]) -> None:
            """Populate the grid from ``machines``.

            Accepts ``Maytram`` instances, dicts, or any object exposing the
            same attribute names.  When ``machines`` is empty a single
            placeholder slot is rendered so the IPMAY column never
            disappears (Req 8.8).
            """
            self._views = [_MachineView.from_any(m) for m in (machines or [])]
            self._clear_slots()

            slot_views: Sequence[_MachineView]
            if not self._views:
                slot_views = [
                    _MachineView(
                        mamay=_EMPTY_PLACEHOLDER_MAMAY,
                        tenmay="",
                        loaimay="",
                        trangthai="",
                        ipmay=None,
                    )
                ]
            else:
                slot_views = self._views

            for view in slot_views:
                slot = _MachineCardSlot(view, parent=self._grid_host)
                slot.clicked.connect(self._on_slot_clicked)
                self._slots.append(slot)

            self._reflow()
            # Selection is reset whenever the model changes.
            self._detail.clear()

        def set_confirmation_callable(
            self, fn: Callable[[str, str], bool]
        ) -> None:
            """Override the confirmation dialog (primarily for tests)."""
            self._detail.set_confirmation_callable(fn)

        def select_machine(self, mamay: int) -> None:
            """Programmatically select a machine and populate the panel."""
            for view in self._views:
                if view.mamay == mamay:
                    self._detail.show_machine(view)
                    self.machine_selected.emit(mamay)
                    return

        @property
        def selected_mamay(self) -> Optional[int]:
            view = self._detail.current_view
            return None if view is None else view.mamay

        @property
        def detail_panel(self) -> "_DetailPanel":
            return self._detail

        @property
        def grid(self) -> QGridLayout:
            return self._grid

        @property
        def slots(self) -> List["_MachineCardSlot"]:
            return list(self._slots)

        def current_columns(self) -> int:
            """Return the column count currently used by the grid."""
            return self._current_columns

        # ------------------------------------------------------------------
        # Layout management
        # ------------------------------------------------------------------

        def resizeEvent(self, event):  # type: ignore[override]
            self._reflow()
            super().resizeEvent(event)

        def _available_grid_width(self) -> int:
            """Return the horizontal space available for the card grid."""
            viewport = self._scroll.viewport()
            if viewport is not None and viewport.width() > 0:
                return max(1, viewport.width() - 2 * GRID_MARGIN)
            # Before the widget has been shown ``viewport().width()`` may
            # be ``0``; fall back to the splitter handle position so the
            # initial layout uses a sensible column count.
            sizes = self._splitter.sizes()
            if sizes and sizes[0] > 0:
                return max(1, sizes[0] - 2 * GRID_MARGIN)
            return max(1, self.width() - 2 * GRID_MARGIN)

        def _reflow(self) -> None:
            if not self._slots:
                return
            available = self._available_grid_width()
            columns = compute_columns(
                available, self._card_width + GRID_SPACING
            )
            # Detach every slot from the grid first; re-add them at the new
            # row/column positions.
            for slot in self._slots:
                self._grid.removeWidget(slot)

            for index, slot in enumerate(self._slots):
                row = index // columns
                col = index % columns
                self._grid.addWidget(slot, row, col)

            self._current_columns = columns
            # Make sure the grid widget never asks for more horizontal
            # space than the viewport, otherwise QScrollArea would grow a
            # horizontal scrollbar — which Req 1.5 explicitly forbids.
            self._grid_host.setMaximumWidth(self._scroll.viewport().width() or 16777215)

        def _clear_slots(self) -> None:
            for slot in self._slots:
                slot.clicked.disconnect()
                self._grid.removeWidget(slot)
                slot.setParent(None)
                slot.deleteLater()
            self._slots = []

        # ------------------------------------------------------------------
        # Slots
        # ------------------------------------------------------------------

        @pyqtSlot(int)
        def _on_slot_clicked(self, mamay: int) -> None:
            self.select_machine(mamay)


else:  # pragma: no cover - exercised when PyQt5 is unavailable.

    class MachinesPage:  # type: ignore[no-redef]
        """Stub raised when :mod:`PyQt5` is missing."""

        def __init__(self, *args, **kwargs) -> None:
            raise ImportError(
                "MachinesPage requires PyQt5 to be installed. "
                "Install the server requirements (`pip install -r "
                "server/requirements.txt`) before instantiating the page."
            )


__all__ = [
    "DEFAULT_CARD_WIDTH",
    "GRID_MARGIN",
    "GRID_SPACING",
    "MachinesPage",
    "compute_columns",
]
