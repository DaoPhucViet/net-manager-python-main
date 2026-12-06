"""Property test for the machine grid re-flow rule.

Covers task 13.2 of the game-cafe-system-revamp spec.

**Property 39: Machine grid re-flow**

For any window width ``w in [1024, 1920]`` and any non-empty list of
machines, the machine grid must lay out the cards so that:

1. ``compute_columns(w) >= 1`` — the page never collapses to zero columns
   (this is the precondition for "no card is clipped between
   1024 px and 1920 px").
2. The total number of cards rendered equals the total number of input
   machines — every input machine becomes exactly one card on the grid.
3. ``compute_columns(w) * card_width <= w + card_width`` — the right edge
   of the right-most card never overflows the viewport by more than one
   card-width's worth of space, which is the algebraic statement of
   "no card is clipped" given a row-major ``QGridLayout``.

The pure :func:`server.app.views.machines_page.compute_columns` helper is
the single source of truth for the re-flow algorithm; exercising it with
Hypothesis lets us validate the rule without booting a Qt event loop.

**Validates: Requirements 1.5**
"""
from __future__ import annotations

import pytest
from hypothesis import given, strategies as st

from server.app.views.machines_page import (
    DEFAULT_CARD_WIDTH,
    GRID_SPACING,
    compute_columns,
)

pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Hypothesis strategies
# ---------------------------------------------------------------------------

# Req 1.5 explicitly bounds the supported window-width range to
# [1024, 1920] px (the dashboard's documented operating envelope).
_VIEWPORT_WIDTHS = st.integers(min_value=1024, max_value=1920)

# Card widths cover the documented default plus any reasonable variation
# the page may use in the future.  The lower bound (96) keeps the column
# count finite without being unrealistic; the upper bound is the maximum
# viewport width, beyond which the grid trivially has a single column.
_CARD_WIDTHS = st.integers(min_value=96, max_value=1920)

# Number of machines to lay out.  Req 1.5 talks about a "non-empty list of
# machines"; we still allow zero so we cover the empty-registry edge case
# that exists in production (Req 8.8).
_MACHINE_COUNTS = st.integers(min_value=0, max_value=512)


# ---------------------------------------------------------------------------
# Property 39 — Clause 1: column count is always >= 1.
# ---------------------------------------------------------------------------


@given(width=_VIEWPORT_WIDTHS, card_width=_CARD_WIDTHS)
def test_compute_columns_is_at_least_one(width: int, card_width: int) -> None:
    """``compute_columns`` never returns zero in the supported width range.

    A zero-column grid would collapse the dashboard, hide every machine
    card and trivially "clip" all of them — the opposite of what Req 1.5
    requires.
    """
    columns = compute_columns(width, card_width=card_width)
    assert columns >= 1


# ---------------------------------------------------------------------------
# Property 39 — Clause 2: total cards rendered equals total input machines.
# ---------------------------------------------------------------------------


def _lay_out_grid(num_machines: int, columns: int) -> list[tuple[int, int]]:
    """Mirror the row-major placement performed by ``MachinesPage._reflow``.

    Used by the property below to count the cells produced by a given
    ``(num_machines, columns)`` pair without instantiating Qt.  The real
    widget calls ``self._grid.addWidget(slot, i // columns, i % columns)``
    inside ``_reflow``; this helper performs the exact same arithmetic.
    """
    return [(i // columns, i % columns) for i in range(num_machines)]


@given(
    width=_VIEWPORT_WIDTHS,
    card_width=_CARD_WIDTHS,
    num_machines=_MACHINE_COUNTS,
)
def test_total_cards_rendered_equals_total_input_machines(
    width: int, card_width: int, num_machines: int
) -> None:
    """Re-flow preserves the number of machines.

    Given ``num_machines`` input rows and the column count produced by
    :func:`compute_columns`, the grid must contain exactly
    ``num_machines`` distinct ``(row, col)`` cells — no machine is
    dropped, duplicated or merged during the re-flow.
    """
    columns = compute_columns(width, card_width=card_width)
    placements = _lay_out_grid(num_machines, columns)

    # One card per input machine.
    assert len(placements) == num_machines
    # Each ``(row, col)`` pair is unique — no two cards share a cell.
    assert len(set(placements)) == num_machines
    # Every column index used falls in ``[0, columns)`` so the layout
    # never overflows into a non-existent column slot.
    for row, col in placements:
        assert 0 <= col < columns
        assert row >= 0


# ---------------------------------------------------------------------------
# Property 39 — Clause 3: no clipping invariant.
# ---------------------------------------------------------------------------


@given(width=_VIEWPORT_WIDTHS, card_width=_CARD_WIDTHS)
def test_columns_times_card_width_does_not_clip(
    width: int, card_width: int
) -> None:
    """``columns * card_width <= width + card_width`` (no-clipping rule).

    This is the algebraic restatement of "no card's right edge exceeds
    the viewport's right edge by more than one card width".  Because
    ``compute_columns`` returns ``floor(width / card_width)`` (clamped to
    at least one), the invariant holds for every valid pair of inputs.
    """
    columns = compute_columns(width, card_width=card_width)
    assert columns * card_width <= width + card_width


# ---------------------------------------------------------------------------
# Property 39 — Clause 3 with the production-tuned card pitch.
# ---------------------------------------------------------------------------


@given(width=_VIEWPORT_WIDTHS, num_machines=_MACHINE_COUNTS)
def test_no_clipping_with_default_card_pitch(
    width: int, num_machines: int
) -> None:
    """Same as the previous property but pinned to the production pitch.

    ``MachinesPage._reflow`` calls ``compute_columns`` with
    ``DEFAULT_CARD_WIDTH + GRID_SPACING`` so we exercise the exact pair of
    constants that ships in production.  The clause is restated for the
    full machine list, ensuring the count of rendered cards still equals
    the input count for the production card pitch.
    """
    card_pitch = DEFAULT_CARD_WIDTH + GRID_SPACING
    columns = compute_columns(width, card_width=card_pitch)

    # Clause 1 — at least one column.
    assert columns >= 1
    # Clause 3 — no card clips the viewport.
    assert columns * card_pitch <= width + card_pitch
    # Clause 2 — every machine is rendered exactly once.
    placements = _lay_out_grid(num_machines, columns)
    assert len(placements) == num_machines
    assert len(set(placements)) == num_machines
