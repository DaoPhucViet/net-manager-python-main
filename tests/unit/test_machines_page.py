"""Unit tests for ``server.app.views.machines_page``.

Two layers of coverage:

1. **Pure helper tests** for :func:`compute_columns` — these run without
   Qt so they execute in any environment.
2. **Widget smoke tests** for :class:`MachinesPage` — guarded by
   ``pytest.importorskip("PyQt5")`` and the offscreen platform.

Validates: Requirements 1.5, 1.7, 3.1, 3.7, 8.7, 8.8.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pytest

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Module loading helper — load by file path so the package ``__init__``
# (which still imports the legacy ``main_window`` flow) does not interfere.
# ---------------------------------------------------------------------------

_MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "server"
    / "app"
    / "views"
    / "machines_page.py"
)


def _load_machines_page_module():
    # Use a unique module name to avoid colliding with the regular package
    # path; register it in ``sys.modules`` first so ``@dataclass`` can
    # resolve ``cls.__module__`` during decoration.
    spec = importlib.util.spec_from_file_location(
        "machines_page_pure_helper_only", _MODULE_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(spec.name, None)
        raise
    return module


# Force the offscreen platform so the widget tests can run on headless CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# The pure :func:`compute_columns` helper lives at module scope of
# ``server.app.views.machines_page`` and does not need PyQt5 to import,
# but the file does declare a ``@dataclass`` at module scope which
# requires the module to be registered in ``sys.modules`` before
# decoration.  We import it through the regular package path so that
# subsequent widget tests reuse the same module instance.
try:
    from server.app.views import machines_page as _machines_page_module
except Exception:  # pragma: no cover - exercised when PyQt5 is missing
    _machines_page_module = _load_machines_page_module()

compute_columns = _machines_page_module.compute_columns
DEFAULT_CARD_WIDTH = _machines_page_module.DEFAULT_CARD_WIDTH


# ===========================================================================
# Pure helper tests — no Qt required.
# ===========================================================================


class TestComputeColumns:
    """Validate the re-flow rule (Req 1.5)."""

    @pytest.mark.parametrize(
        "width, card_width, expected",
        [
            (1024, 252, 4),         # 1024 / 252 = 4
            (1280, 252, 5),         # 1280 / 252 = 5
            (1440, 252, 5),         # 1440 / 252 = 5
            (1600, 252, 6),         # 1600 / 252 = 6
            (1920, 252, 7),         # 1920 / 252 = 7
            (240, 252, 1),          # narrow viewport → at least one column
            (0, 252, 1),            # zero width → coerced to one column
            (-50, 252, 1),          # negative width → coerced to one column
        ],
    )
    def test_known_widths(self, width, card_width, expected):
        assert compute_columns(width, card_width) == expected

    def test_default_card_width_renders_at_least_4_columns_at_1024(self):
        # The default card width must guarantee at least 4 columns at the
        # documented lower bound (1024 px) so no card is clipped.
        assert compute_columns(1024) >= 4

    def test_default_card_width_does_not_overflow_at_1920(self):
        # And a comfortable count at the upper bound (1920 px).
        assert compute_columns(1920) >= 6

    def test_invalid_card_width_falls_back_to_default(self):
        assert compute_columns(1024, 0) == compute_columns(1024, DEFAULT_CARD_WIDTH)
        assert compute_columns(1024, -10) == compute_columns(1024, DEFAULT_CARD_WIDTH)

    def test_non_numeric_inputs_raise(self):
        with pytest.raises(TypeError):
            compute_columns("1024")  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            compute_columns(1024, "240")  # type: ignore[arg-type]


# ===========================================================================
# Widget smoke tests — guarded by PyQt5 availability.
# ===========================================================================


pytest.importorskip("PyQt5")


@dataclass(frozen=True)
class _MachineRow:
    """Minimal stand-in for :class:`server.app.repositories.maytram_repo.Maytram`."""

    mamay: int
    tenmay: str
    loaimay: str
    trangthai: str
    ipmay: Optional[str]
    customer_name: Optional[str] = None
    remaining_balance: Optional[float] = None


@pytest.fixture(scope="module")
def qapp():
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv[:1])
    yield app


@pytest.fixture
def machines_page(qapp):
    """Provide a fresh :class:`MachinesPage` for every widget test."""
    from server.app.views.machines_page import MachinesPage

    page = MachinesPage()
    # Resize to a known viewport so the grid re-flow has a stable starting
    # point.  Use 1024 px which is the documented lower bound (Req 1.5).
    page.resize(1024, 720)
    page.show()
    qapp.processEvents()
    yield page
    page.deleteLater()
    qapp.processEvents()


class TestMachinesPageEmpty:
    """Behaviour when the registry is empty (Req 8.8)."""

    def test_empty_registry_renders_a_placeholder_slot(self, machines_page):
        machines_page.set_machines([])
        slots = machines_page.slots
        assert len(slots) == 1
        slot = slots[0]
        assert slot.is_placeholder() is True
        # The IPMAY column must still render — the value is the em-dash
        # placeholder defined by the module.
        assert slot.ipmay_label.text() == "—"

    def test_detail_panel_starts_cleared(self, machines_page):
        machines_page.set_machines([])
        assert machines_page.selected_mamay is None
        # All four buttons are disabled until the operator selects a machine.
        panel = machines_page.detail_panel
        assert panel._lock_btn.isEnabled() is False
        assert panel._unlock_btn.isEnabled() is False
        assert panel._force_logout_btn.isEnabled() is False
        assert panel._force_fullscreen_btn.isEnabled() is False


class TestMachinesPageRendering:
    """Rendering behaviour with one or more machine rows (Req 8.7, 8.8)."""

    def test_every_row_renders_an_ipmay_label(self, machines_page):
        rows = [
            _MachineRow(1, "MAY-01", "PC", "TRỐNG", "26.0.0.1"),
            _MachineRow(2, "MAY-02", "PC", "ĐANG SỬ DỤNG", "26.0.0.2"),
            _MachineRow(3, "MAY-03", "PS5", "OFFLINE", None),
        ]
        machines_page.set_machines(rows)
        slots = machines_page.slots
        assert len(slots) == 3
        # IPMAY appears for *every* slot.  The third row has no IP — it
        # must still render an em dash, not vanish.
        texts = [slot.ipmay_label.text() for slot in slots]
        assert texts == ["26.0.0.1", "26.0.0.2", "—"]

    def test_set_machines_accepts_dict_rows(self, machines_page):
        rows = [
            {
                "mamay": 7,
                "tenmay": "MAY-07",
                "loaimay": "PC",
                "trangthai": "TRỐNG",
                "ipmay": "26.0.0.7",
            }
        ]
        machines_page.set_machines(rows)
        slots = machines_page.slots
        assert len(slots) == 1
        assert slots[0].view.mamay == 7
        assert slots[0].ipmay_label.text() == "26.0.0.7"


class TestMachinesPageReflow:
    """Grid re-flow on resize (Req 1.5)."""

    def test_no_horizontal_scrollbar_after_set_machines(self, machines_page, qapp):
        rows = [
            _MachineRow(i, f"MAY-{i:02d}", "PC", "TRỐNG", f"26.0.0.{i}")
            for i in range(1, 13)
        ]
        machines_page.set_machines(rows)
        qapp.processEvents()
        scroll = machines_page._scroll
        # Horizontal scrollbar policy is hard-coded to ``AlwaysOff`` so a
        # clipped card forces re-flow rather than horizontal scrolling.
        from PyQt5.QtCore import Qt

        assert scroll.horizontalScrollBarPolicy() == Qt.ScrollBarAlwaysOff

    def test_columns_increase_with_width(self, machines_page, qapp):
        # Populate the page with enough machines to fill several rows.
        rows = [
            _MachineRow(i, f"MAY-{i:02d}", "PC", "TRỐNG", f"26.0.0.{i}")
            for i in range(1, 25)
        ]
        machines_page.set_machines(rows)

        machines_page.resize(1024, 720)
        qapp.processEvents()
        narrow_columns = machines_page.current_columns()

        machines_page.resize(1920, 720)
        qapp.processEvents()
        wide_columns = machines_page.current_columns()

        assert narrow_columns >= 1
        assert wide_columns >= narrow_columns


class TestMachinesPageDetailPanel:
    """Detail panel + confirmation dialog (Req 1.7, 3.1, 3.7)."""

    def _populate(self, machines_page):
        rows = [
            _MachineRow(
                1,
                "MAY-01",
                "PC",
                "ĐANG SỬ DỤNG",
                "26.0.0.1",
                customer_name="Nguyễn Văn A",
                remaining_balance=12_345,
            ),
            _MachineRow(2, "MAY-02", "PC", "OFFLINE", None),
        ]
        machines_page.set_machines(rows)
        return rows

    def test_select_machine_populates_detail_panel(self, machines_page):
        rows = self._populate(machines_page)
        machines_page.select_machine(1)
        panel = machines_page.detail_panel
        assert panel.current_view is not None
        assert panel.current_view.mamay == 1
        assert panel._mamay_label.text() == "1"
        assert panel._tenmay_label.text() == "MAY-01"
        assert panel._loaimay_label.text() == "PC"
        assert panel._trangthai_label.text() == "ĐANG SỬ DỤNG"
        assert panel._ipmay_label.text() == "26.0.0.1"
        # Session summary mentions the customer name.
        assert "Nguyễn Văn A" in panel._session_label.text()
        # All four buttons enabled.
        assert panel._lock_btn.isEnabled()
        assert panel._unlock_btn.isEnabled()
        assert panel._force_logout_btn.isEnabled()
        assert panel._force_fullscreen_btn.isEnabled()

    def test_lock_click_emits_signal_after_confirmation(self, machines_page, qapp):
        from PyQt5.QtCore import Qt
        from PyQt5.QtTest import QSignalSpy

        self._populate(machines_page)
        machines_page.select_machine(1)
        captured: list[tuple[str, str]] = []

        def confirm(title: str, body: str) -> bool:
            captured.append((title, body))
            return True

        machines_page.set_confirmation_callable(confirm)
        spy = QSignalSpy(machines_page.lock_clicked)
        machines_page.detail_panel._lock_btn.click()
        qapp.processEvents()

        assert len(captured) == 1
        title, body = captured[0]
        # The confirmation dialog must mention the affected machine
        # identifier (Req 3.7).
        assert "MAMAY=1" in body
        assert "MAY-01" in body
        # The signal is emitted with the affected MAMAY.
        assert len(spy) == 1
        assert spy[0][0] == 1

    def test_cancelling_confirmation_blocks_signal(self, machines_page, qapp):
        from PyQt5.QtTest import QSignalSpy

        self._populate(machines_page)
        machines_page.select_machine(1)
        machines_page.set_confirmation_callable(lambda title, body: False)

        for spy_signal, btn in [
            (machines_page.lock_clicked, machines_page.detail_panel._lock_btn),
            (machines_page.unlock_clicked, machines_page.detail_panel._unlock_btn),
            (
                machines_page.force_logout_clicked,
                machines_page.detail_panel._force_logout_btn,
            ),
            (
                machines_page.force_fullscreen_clicked,
                machines_page.detail_panel._force_fullscreen_btn,
            ),
        ]:
            spy = QSignalSpy(spy_signal)
            btn.click()
            qapp.processEvents()
            assert len(spy) == 0

    def test_each_action_button_emits_its_own_signal(self, machines_page, qapp):
        from PyQt5.QtTest import QSignalSpy

        self._populate(machines_page)
        machines_page.select_machine(1)
        machines_page.set_confirmation_callable(lambda title, body: True)

        cases = [
            (machines_page.lock_clicked, machines_page.detail_panel._lock_btn),
            (machines_page.unlock_clicked, machines_page.detail_panel._unlock_btn),
            (
                machines_page.force_logout_clicked,
                machines_page.detail_panel._force_logout_btn,
            ),
            (
                machines_page.force_fullscreen_clicked,
                machines_page.detail_panel._force_fullscreen_btn,
            ),
        ]
        for signal, btn in cases:
            spy = QSignalSpy(signal)
            btn.click()
            qapp.processEvents()
            assert len(spy) == 1, f"{btn.objectName()} did not emit"
            assert spy[0][0] == 1

    def test_signal_payload_uses_affected_mamay(self, machines_page, qapp):
        from PyQt5.QtTest import QSignalSpy

        self._populate(machines_page)
        machines_page.select_machine(2)
        machines_page.set_confirmation_callable(lambda t, b: True)

        spy = QSignalSpy(machines_page.lock_clicked)
        machines_page.detail_panel._lock_btn.click()
        qapp.processEvents()
        assert len(spy) == 1
        assert spy[0][0] == 2
