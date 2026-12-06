"""Property test for :class:`MachinesPage` rendering the IPMAY column.

Covers task 13.3 of the game-cafe-system-revamp spec.

**Property 19: Machines page renders IP for every row**

For any list of MAYTRAM rows (including the empty list),
:meth:`MachinesPage.set_machines` populates the page so that:

* a slot is rendered for every input row, in input order,
* every slot exposes an IPMAY label whose text matches the
  formatted IPMAY value (empty/blank values are rendered as the
  ``"—"`` placeholder),
* when the list is empty, exactly one placeholder slot is rendered
  and that placeholder still exposes an IPMAY label.

PyQt5 is required to instantiate the widget; the whole module is skipped
when PyQt5 is not available so the property suite still runs on
PyQt5-less environments.

**Validates: Requirements 8.7, 8.8**
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import List, Optional

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

# Skip the entire module on environments without PyQt5 — the widget cannot
# be instantiated otherwise and the property is undefined.
pytest.importorskip("PyQt5")

# Headless Qt platform for CI. Set before any QApplication is instantiated.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtWidgets  # noqa: E402  -- imported after importorskip.

from server.app.views.machines_page import MachinesPage  # noqa: E402

pytestmark = pytest.mark.property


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

# Em-dash placeholder used by ``machines_page._format_ipmay`` whenever the
# IPMAY column is missing or blank.
EM_DASH = "—"

# The five documented TRANGTHAI values from MAYTRAM. Property 19 must hold
# for any TRANGTHAI string but sampling from the documented set keeps the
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

# IPMAY may be ``None``, an empty/blank string, or a real-looking IP. The
# property must hold for every variant so all three cases are sampled.
_IPMAY_STRATEGY = st.one_of(
    st.none(),
    st.just(""),
    st.just("   "),
    st.builds(
        lambda a, b, c, d: f"{a}.{b}.{c}.{d}",
        st.integers(min_value=0, max_value=255),
        st.integers(min_value=0, max_value=255),
        st.integers(min_value=0, max_value=255),
        st.integers(min_value=0, max_value=255),
    ),
    _printable_text(min_size=1, max_size=15).filter(lambda s: s.strip() != ""),
)


@dataclass(frozen=True)
class _MachineRow:
    """Minimal MAYTRAM stand-in matching the attributes ``MachinesPage`` reads."""

    mamay: int
    tenmay: str
    loaimay: str
    trangthai: str
    ipmay: Optional[str]


def _machine_row_strategy() -> st.SearchStrategy[_MachineRow]:
    return st.builds(
        _MachineRow,
        mamay=st.integers(min_value=1, max_value=10_000),
        tenmay=_NON_BLANK_TEXT,
        loaimay=_NON_BLANK_TEXT,
        trangthai=st.sampled_from(_TRANGTHAI_VALUES),
        ipmay=_IPMAY_STRATEGY,
    )


# Generate lists of MAYTRAM rows with unique ``mamay`` values so the page's
# selection logic remains well defined. The empty list is intentionally
# included to exercise the placeholder branch (Req 8.8).
_MACHINE_LIST_STRATEGY = st.lists(
    _machine_row_strategy(),
    min_size=0,
    max_size=12,
    unique_by=lambda row: row.mamay,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _expected_ipmay_text(ipmay: Optional[str]) -> str:
    """Mirror ``machines_page._format_ipmay`` for use as the test oracle."""
    if ipmay is None or not str(ipmay).strip():
        return EM_DASH
    return str(ipmay).strip()


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------


@settings(
    max_examples=50,
    # Building Qt widgets is slower than a pure-Python call, so relax the
    # default per-example deadline. Reusing a single QApplication across
    # examples is required for performance, hence the suppressed health
    # check on the function-scoped Qt fixture.
    deadline=None,
    suppress_health_check=(HealthCheck.function_scoped_fixture,),
)
@given(rows=_MACHINE_LIST_STRATEGY)
def test_machines_page_renders_ipmay_for_every_row(
    qapp,
    rows: List[_MachineRow],
) -> None:
    """A slot exists per row and every slot exposes a matching IPMAY label.

    The empty-registry edge case is enforced inside the same property:
    when ``rows`` is empty, exactly one placeholder slot is rendered and
    that placeholder still exposes an IPMAY label whose text equals the
    em-dash placeholder.
    """
    page = MachinesPage()
    try:
        page.set_machines(rows)
        slots = page.slots

        if not rows:
            # Empty list → exactly one placeholder slot with IPMAY label.
            assert len(slots) == 1, (
                f"empty registry should render one placeholder, got {len(slots)}"
            )
            placeholder = slots[0]
            assert placeholder.is_placeholder() is True, (
                "the only slot for an empty registry must be a placeholder"
            )
            assert placeholder.ipmay_label is not None, (
                "placeholder slot must still expose an IPMAY label"
            )
            assert placeholder.ipmay_label.text() == EM_DASH, (
                f"placeholder IPMAY should be {EM_DASH!r}, "
                f"got {placeholder.ipmay_label.text()!r}"
            )
            return

        # Non-empty list → one slot per row, in input order, no placeholders.
        assert len(slots) == len(rows), (
            f"expected {len(rows)} slots, got {len(slots)}"
        )
        for index, (row, slot) in enumerate(zip(rows, slots)):
            assert slot.is_placeholder() is False, (
                f"slot {index} for mamay={row.mamay} must not be a placeholder"
            )
            assert slot.ipmay_label is not None, (
                f"slot {index} for mamay={row.mamay} must expose an IPMAY label"
            )
            assert slot.view.mamay == row.mamay, (
                f"slot {index} renders mamay={slot.view.mamay}, "
                f"expected {row.mamay}"
            )
            expected = _expected_ipmay_text(row.ipmay)
            actual = slot.ipmay_label.text()
            assert actual == expected, (
                f"slot {index} (mamay={row.mamay}) IPMAY text was {actual!r}, "
                f"expected {expected!r} for input ipmay={row.ipmay!r}"
            )
    finally:
        # Detach the page so Qt reclaims its children between examples.
        page.setParent(None)
        page.deleteLater()
        qapp.processEvents()
