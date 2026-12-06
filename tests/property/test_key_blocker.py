"""Property test for the lock-screen key blocker.

Covers task 10.6 of the game-cafe-system-revamp spec.

**Property 36: Lock-screen key blocker**

For any tuple ``(view_state, vk_code, alt_pressed)``:

    _should_block(view_state, vk_code, alt_pressed) is True
        iff view_state == 'LOCK'
            AND (vk_code in {VK_LWIN, VK_RWIN, VK_ESCAPE}
                 OR (alt_pressed AND vk_code in {VK_F4, VK_TAB}))

The predicate is the pure decision function used by the Windows
low-level keyboard hook in
:mod:`client.app.views.key_blocker`. It must:

* allow every key event through while the in-session panel is active
  (``view_state == 'PANEL'``); the hook is normally uninstalled there
  but the predicate must still be safe under races between message
  arrival and ``set_view_state``;
* on the lock screen, swallow ``Win`` (left/right) and ``Esc``
  unconditionally;
* on the lock screen, swallow ``Alt+F4`` and ``Alt+Tab`` only when
  Alt is held;
* let every other key through.

**Validates: Requirements 2.2**
"""
from __future__ import annotations

import pytest
from hypothesis import given, strategies as st

from client.app.views.key_blocker import (
    VK_ESCAPE,
    VK_F4,
    VK_LWIN,
    VK_RWIN,
    VK_TAB,
    _should_block,
)


# View states defined by the lock-screen state machine. ``set_view_state``
# rejects any other value, so the predicate is only ever called with one
# of these two literals in production.
_VIEW_STATES = st.sampled_from(["LOCK", "PANEL"])

# Virtual-key codes are a single byte on Windows. The full ``[0, 255]``
# range exercises every key the hook could ever observe, including the
# four explicitly blocked codes and many that must always pass through.
_VK_CODES = st.integers(min_value=0, max_value=0xFF)

_ALT_PRESSED = st.booleans()

_BARE_BLOCKED = frozenset({VK_LWIN, VK_RWIN, VK_ESCAPE})
_ALT_BLOCKED = frozenset({VK_F4, VK_TAB})


def _expected(view_state: str, vk_code: int, alt_pressed: bool) -> bool:
    """Reference oracle expressed exactly as Property 36 prescribes."""
    if view_state != "LOCK":
        return False
    if vk_code in _BARE_BLOCKED:
        return True
    if alt_pressed and vk_code in _ALT_BLOCKED:
        return True
    return False


@pytest.mark.property
@given(view_state=_VIEW_STATES, vk_code=_VK_CODES, alt_pressed=_ALT_PRESSED)
def test_should_block_matches_specification(
    view_state: str, vk_code: int, alt_pressed: bool
) -> None:
    """``_should_block`` must equal the Property 36 oracle for every input."""
    assert _should_block(view_state, vk_code, alt_pressed) is _expected(
        view_state, vk_code, alt_pressed
    )


@pytest.mark.property
@given(vk_code=_VK_CODES, alt_pressed=_ALT_PRESSED)
def test_panel_view_never_blocks(vk_code: int, alt_pressed: bool) -> None:
    """No key may be swallowed while the in-session panel is active."""
    assert _should_block("PANEL", vk_code, alt_pressed) is False


@pytest.mark.property
@given(
    vk_code=st.sampled_from(sorted(_BARE_BLOCKED)),
    alt_pressed=_ALT_PRESSED,
)
def test_lock_blocks_win_and_escape_unconditionally(
    vk_code: int, alt_pressed: bool
) -> None:
    """``Win`` (L/R) and ``Esc`` are blocked on the lock screen regardless of Alt."""
    assert _should_block("LOCK", vk_code, alt_pressed) is True


@pytest.mark.property
@given(vk_code=st.sampled_from(sorted(_ALT_BLOCKED)))
def test_lock_blocks_alt_combos_only_when_alt_held(vk_code: int) -> None:
    """``F4`` and ``Tab`` are blocked iff Alt is held."""
    assert _should_block("LOCK", vk_code, True) is True
    assert _should_block("LOCK", vk_code, False) is False


@pytest.mark.property
@given(
    vk_code=_VK_CODES.filter(
        lambda c: c not in _BARE_BLOCKED and c not in _ALT_BLOCKED
    ),
    alt_pressed=_ALT_PRESSED,
)
def test_lock_passes_through_unrelated_keys(
    vk_code: int, alt_pressed: bool
) -> None:
    """Keys outside the four blocked codes are never swallowed."""
    assert _should_block("LOCK", vk_code, alt_pressed) is False
