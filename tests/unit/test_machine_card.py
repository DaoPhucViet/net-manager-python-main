"""Unit tests for ``server.app.views.machine_card``.

Two layers of coverage:

1. **Pure helper tests** for :func:`status_token` — these run without Qt
   so they execute in any environment.
2. **Widget smoke tests** for :class:`MachineCard` — these are guarded by
   ``pytest.importorskip("PyQt5")`` and require a Qt platform plugin
   (``offscreen`` is sufficient on CI).

The module is loaded by file path to bypass ``server/app/views/__init__.py``
which currently imports the legacy ``main_window`` module that depends on
PyQt6. The same loading trick is used by ``tests/unit/test_build_theme.py``.

Validates: Requirements 1.3, 1.4
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Module loading helper
# ---------------------------------------------------------------------------

_MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "server"
    / "app"
    / "views"
    / "machine_card.py"
)


def _load_machine_card_module():
    """Load ``machine_card`` by file path, bypassing the package ``__init__``."""
    spec = importlib.util.spec_from_file_location("machine_card", _MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


machine_card = _load_machine_card_module()
status_token = machine_card.status_token
VALID_TOKENS = machine_card.VALID_TOKENS


# ===========================================================================
# Pure helper tests — no Qt required.
# ===========================================================================


class TestStatusToken:
    """Validate the ``TRANGTHAI -> design-token`` mapping (Req 1.4)."""

    @pytest.mark.parametrize(
        "trangthai, expected",
        [
            ("TRỐNG", "idle"),
            ("ĐANG SỬ DỤNG", "in-use"),
            ("BẢO TRÌ", "error"),
            ("KHÓA", "error"),
            ("OFFLINE", "offline"),
        ],
    )
    def test_known_states_map_to_documented_tokens(
        self, trangthai: str, expected: str
    ) -> None:
        assert status_token(trangthai) == expected

    def test_none_falls_back_to_offline(self) -> None:
        assert status_token(None) == "offline"

    def test_unknown_state_falls_back_to_offline(self) -> None:
        assert status_token("UNDEFINED_STATE") == "offline"

    def test_empty_string_falls_back_to_offline(self) -> None:
        assert status_token("") == "offline"

    def test_whitespace_is_stripped(self) -> None:
        assert status_token("  TRỐNG  ") == "idle"
        assert status_token("\tĐANG SỬ DỤNG\n") == "in-use"

    def test_returned_token_is_always_in_valid_set(self) -> None:
        for trangthai in (
            "TRỐNG",
            "ĐANG SỬ DỤNG",
            "BẢO TRÌ",
            "KHÓA",
            "OFFLINE",
            "anything-else",
            None,
            "",
        ):
            assert status_token(trangthai) in VALID_TOKENS


class TestValidTokens:
    """The four design-token names match the four QSS selectors."""

    def test_valid_tokens_are_exactly_four(self) -> None:
        assert VALID_TOKENS == {"idle", "in-use", "error", "offline"}


# ===========================================================================
# Widget smoke tests — guarded by PyQt5 availability.
# ===========================================================================

# Use the offscreen platform so the widget tests can run on headless CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def qapp():
    """Provide a single ``QApplication`` for every smoke test in this module.

    ``importorskip`` is invoked here (rather than at module scope) so that
    the pure :func:`status_token` tests above still execute on environments
    where PyQt5 is not installed.
    """
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv[:1])
    yield app
    # Do not call app.quit() — pytest may run other Qt tests in the same
    # process and they share the application instance.


class TestMachineCardWidget:
    """Smoke tests for :class:`server.app.views.machine_card.MachineCard`."""

    def test_constructor_renders_required_fields(self, qapp) -> None:
        card = machine_card.MachineCard(
            tenmay="MAY-01",
            loaimay="PC",
            trangthai="ĐANG SỬ DỤNG",
            customer_name="Nguyễn Văn A",
            remaining_balance=12345,
        )

        assert card.tenmay == "MAY-01"
        assert card.loaimay == "PC"
        assert card.trangthai == "ĐANG SỬ DỤNG"
        assert card.customer_name == "Nguyễn Văn A"
        assert card.remaining_balance == 12345

        # Labels expose the rendered text for the property tests downstream.
        assert "MAY-01" in card._tenmay_label.text()
        assert "PC" in card._loaimay_label.text()
        assert "ĐANG SỬ DỤNG" in card._trangthai_label.text()
        assert "Nguyễn Văn A" in card._customer_label.text()
        # 12,345 rendered with thousands separator.
        assert "12,345" in card._balance_label.text()

    def test_status_property_resolves_design_token(self, qapp) -> None:
        card = machine_card.MachineCard("MAY-02", "PS5", "TRỐNG")
        assert card.property("status") == "idle"
        assert card.status() == "idle"

        card.refresh(trangthai="ĐANG SỬ DỤNG")
        assert card.property("status") == "in-use"

        card.refresh(trangthai="BẢO TRÌ")
        assert card.property("status") == "error"

        card.refresh(trangthai="KHÓA")
        assert card.property("status") == "error"

        card.refresh(trangthai="OFFLINE")
        assert card.property("status") == "offline"

    def test_object_name_matches_qss_selector(self, qapp) -> None:
        """The widget's object name must match ``MachineCard[status="..."]``."""
        card = machine_card.MachineCard("MAY-03", "PC", "TRỐNG")
        assert card.objectName() == "MachineCard"

    def test_update_kwargs_refreshes_only_supplied_fields(self, qapp) -> None:
        card = machine_card.MachineCard(
            tenmay="MAY-04",
            loaimay="PC",
            trangthai="TRỐNG",
            customer_name=None,
            remaining_balance=None,
        )
        assert card.property("status") == "idle"

        card.update(
            trangthai="ĐANG SỬ DỤNG",
            customer_name="Trần Thị B",
            remaining_balance=50_000,
        )

        # Updated fields reflect the new values.
        assert card.trangthai == "ĐANG SỬ DỤNG"
        assert card.customer_name == "Trần Thị B"
        assert card.remaining_balance == 50_000
        assert card.property("status") == "in-use"
        # Untouched fields keep their original values.
        assert card.tenmay == "MAY-04"
        assert card.loaimay == "PC"

    def test_update_with_no_args_triggers_qt_repaint(self, qapp) -> None:
        card = machine_card.MachineCard("MAY-05", "PC", "TRỐNG")
        # Should not raise and should not mutate any field.
        card.update()
        assert card.tenmay == "MAY-05"
        assert card.trangthai == "TRỐNG"

    def test_update_rejects_positional_args(self, qapp) -> None:
        card = machine_card.MachineCard("MAY-06", "PC", "TRỐNG")
        with pytest.raises(TypeError):
            card.update("ĐANG SỬ DỤNG")  # type: ignore[arg-type]

    def test_clearing_session_renders_em_dash_placeholders(self, qapp) -> None:
        card = machine_card.MachineCard(
            tenmay="MAY-07",
            loaimay="PC",
            trangthai="ĐANG SỬ DỤNG",
            customer_name="Lê Văn C",
            remaining_balance=10_000,
        )
        # Session ends -> clear the customer row by passing ``None`` again.
        card.refresh(
            trangthai="TRỐNG",
            customer_name=None,
            remaining_balance=None,
        )

        assert card.customer_name is None
        assert card.remaining_balance is None
        assert "—" in card._customer_label.text()
        assert "—" in card._balance_label.text()

    def test_unknown_trangthai_renders_offline_token(self, qapp) -> None:
        card = machine_card.MachineCard(
            tenmay="MAY-08",
            loaimay="PC",
            trangthai="SOME_UNKNOWN_VALUE",
        )
        assert card.property("status") == "offline"
