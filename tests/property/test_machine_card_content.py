"""Property test for the :class:`MachineCard` widget content.

Covers task 12.6 of the game-cafe-system-revamp spec.

**Property 41: Machine card content**

For any ``(tenmay, loaimay, trangthai, customer_name, remaining_balance)``
tuple, the :class:`MachineCard` widget renders all five fields in its
labels. The test verifies that:

* ``tenmay``, ``loaimay`` and ``trangthai`` always appear verbatim in the
  corresponding labels.
* ``customer_name`` appears verbatim when supplied; otherwise the label
  shows the em-dash placeholder (``"—"``).
* ``remaining_balance`` appears as its formatted Vietnamese amount when
  supplied; otherwise the label shows the em-dash placeholder (``"—"``).

PyQt5 is required to instantiate the widget; the whole module is skipped
when PyQt5 is not available so the property suite still runs on
PyQt5-less environments.

**Validates: Requirements 1.3**
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Optional

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

# Skip the entire module on environments without PyQt5 — the widget cannot
# be instantiated otherwise and the property is undefined.
pytest.importorskip("PyQt5")

# Headless Qt platform for CI. Set before any QApplication is instantiated.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtWidgets  # noqa: E402  -- imported after importorskip.

pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Module loading helper
# ---------------------------------------------------------------------------

# Load ``server.app.views.machine_card`` by file path so we bypass the
# parent package's ``__init__`` (which currently imports a PyQt6-based
# main window). Mirrors the trick used by ``tests/unit/test_machine_card``.
_MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "server"
    / "app"
    / "views"
    / "machine_card.py"
)


def _load_machine_card_module():
    spec = importlib.util.spec_from_file_location("machine_card", _MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_machine_card = _load_machine_card_module()
MachineCard = _machine_card.MachineCard


# ---------------------------------------------------------------------------
# QApplication fixture
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def qapp():
    """Provide a single ``QApplication`` for every property test below."""
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv[:1])
    yield app
    # Do not call ``app.quit()`` — pytest may run other Qt suites in the
    # same process and they share the application instance.


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Em-dash placeholder mandated by the design doc and used by ``_format_*``.
EM_DASH = "—"

# The five documented TRANGTHAI values from MAYTRAM. Property 41 must hold
# for any TRANGTHAI string, but sampling from the documented set keeps the
# generators focused on values the dashboard will ever render.
_TRANGTHAI_VALUES = (
    "TRỐNG",
    "ĐANG SỬ DỤNG",
    "BẢO TRÌ",
    "KHÓA",
    "OFFLINE",
)


def _printable_text(min_size: int, max_size: int) -> st.SearchStrategy[str]:
    """Generate text without control characters or surrogates.

    Control characters (``Cc``) and surrogate code points (``Cs``) are
    excluded because Qt's ``QLabel.setText`` may transform or reject them,
    which would obscure the property under test.
    """
    return st.text(
        alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
        min_size=min_size,
        max_size=max_size,
    )


# ``tenmay`` and ``loaimay`` are persisted as non-empty MAYTRAM columns in
# the schema, so the strategy filters out blank-only inputs.
_NON_BLANK_TEXT = _printable_text(min_size=1, max_size=20).filter(
    lambda s: s.strip() != ""
)

# ``customer_name`` may be ``None`` (no active session). When supplied it
# is also non-blank so ``_format_customer`` does not collapse it to the
# em-dash placeholder.
_CUSTOMER_NAME_STRATEGY = st.one_of(
    st.none(),
    _printable_text(min_size=1, max_size=30).filter(lambda s: s.strip() != ""),
)

# ``remaining_balance`` may be ``None`` or a numeric amount. Use a finite
# range so the rendered string never collapses to scientific notation.
_REMAINING_BALANCE_STRATEGY = st.one_of(
    st.none(),
    st.integers(min_value=0, max_value=10**9),
    st.floats(
        min_value=0.0,
        max_value=10**9,
        allow_nan=False,
        allow_infinity=False,
    ),
)

_TRANGTHAI_STRATEGY = st.sampled_from(_TRANGTHAI_VALUES)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _format_balance(remaining_balance: Optional[float]) -> str:
    """Reference formatter mirroring ``machine_card._format_balance``.

    Kept in this module so the property assertion is independent of the
    private implementation helper.
    """
    if remaining_balance is None:
        return EM_DASH
    return f"{int(round(float(remaining_balance))):,} đ"


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------


@settings(
    max_examples=75,
    # Building Qt widgets is slower than a pure-Python call, so relax the
    # default per-example deadline. The fixture scope is also flagged as
    # acceptable: we deliberately reuse a single QApplication across
    # examples for performance reasons.
    deadline=None,
    suppress_health_check=(HealthCheck.function_scoped_fixture,),
)
@given(
    tenmay=_NON_BLANK_TEXT,
    loaimay=_NON_BLANK_TEXT,
    trangthai=_TRANGTHAI_STRATEGY,
    customer_name=_CUSTOMER_NAME_STRATEGY,
    remaining_balance=_REMAINING_BALANCE_STRATEGY,
)
def test_machine_card_renders_all_five_fields(
    qapp,
    tenmay: str,
    loaimay: str,
    trangthai: str,
    customer_name: Optional[str],
    remaining_balance: Optional[float],
) -> None:
    """All five fields are rendered into their respective labels.

    The assertion checks the textual content of each label rather than
    pixel output: that keeps the property robust to QSS/theme changes
    while still exercising the contract described by Requirement 1.3.
    """
    card = MachineCard(
        tenmay=tenmay,
        loaimay=loaimay,
        trangthai=trangthai,
        customer_name=customer_name,
        remaining_balance=remaining_balance,
    )
    try:
        # Field 1 — TENMAY appears verbatim in the tenmay label.
        assert tenmay in card._tenmay_label.text(), (
            f"tenmay={tenmay!r} not rendered in {card._tenmay_label.text()!r}"
        )

        # Field 2 — LOAIMAY appears verbatim in the loaimay label.
        assert loaimay in card._loaimay_label.text(), (
            f"loaimay={loaimay!r} not rendered in {card._loaimay_label.text()!r}"
        )

        # Field 3 — TRANGTHAI appears verbatim in the trangthai label.
        assert trangthai in card._trangthai_label.text(), (
            f"trangthai={trangthai!r} not rendered in "
            f"{card._trangthai_label.text()!r}"
        )

        # Field 4 — customer_name verbatim when supplied; em dash otherwise.
        customer_text = card._customer_label.text()
        if customer_name is None:
            assert customer_text == EM_DASH, (
                f"expected em-dash placeholder, got {customer_text!r}"
            )
        else:
            assert customer_name.strip() in customer_text, (
                f"customer_name={customer_name!r} not rendered in "
                f"{customer_text!r}"
            )

        # Field 5 — remaining_balance formatted when supplied; em dash otherwise.
        balance_text = card._balance_label.text()
        if remaining_balance is None:
            assert balance_text == EM_DASH, (
                f"expected em-dash placeholder, got {balance_text!r}"
            )
        else:
            assert balance_text == _format_balance(remaining_balance), (
                f"remaining_balance={remaining_balance!r} produced "
                f"{balance_text!r}, expected "
                f"{_format_balance(remaining_balance)!r}"
            )
    finally:
        # Detach from any parent and let Qt reclaim the widget so the
        # offscreen platform does not accumulate frames across examples.
        card.setParent(None)
        card.deleteLater()
