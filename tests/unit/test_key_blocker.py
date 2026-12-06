"""Unit tests for ``client.app.views.key_blocker``.

The Windows-specific behaviour (registering an actual ``SetWindowsHookExW``)
is exercised by manual smoke testing on the lock screen and is not feasible
to verify in CI. These tests cover:

* the no-op stub on non-Windows platforms exposes the documented API;
* on every platform, ``set_view_state`` validates its argument;
* on every platform, the pure ``_should_block`` predicate decides correctly
  for the cross-product of view states and the four blocked shortcuts.

Property 36 is exercised by ``tests/property/test_key_blocker.py`` which is
added by task 10.6.
"""
from __future__ import annotations

import sys

import pytest

from client.app.views import key_blocker
from client.app.views.key_blocker import (
    VK_ESCAPE,
    VK_F4,
    VK_LWIN,
    VK_RWIN,
    VK_TAB,
    KeyBlocker,
    _should_block,
)


pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Public API surface (cross-platform)
# ---------------------------------------------------------------------------


def test_keyblocker_exposes_documented_methods():
    blocker = KeyBlocker()

    # The class must expose exactly the documented methods.
    assert callable(blocker.install)
    assert callable(blocker.uninstall)
    assert callable(blocker.set_view_state)


def test_set_view_state_accepts_lock_and_panel():
    blocker = KeyBlocker()

    blocker.set_view_state("LOCK")
    assert blocker._view_state == "LOCK"

    blocker.set_view_state("PANEL")
    assert blocker._view_state == "PANEL"


def test_set_view_state_rejects_unknown_value():
    blocker = KeyBlocker()

    with pytest.raises(ValueError):
        blocker.set_view_state("OTHER")  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# No-op stub on non-Windows platforms
# ---------------------------------------------------------------------------


@pytest.mark.skipif(sys.platform == "win32", reason="non-Windows-only stub behaviour")
def test_install_uninstall_are_idempotent_noops_on_non_windows():
    blocker = KeyBlocker()

    # Repeated calls must not raise and must not register any real hook.
    blocker.install()
    blocker.install()
    assert blocker._installed is True

    blocker.uninstall()
    blocker.uninstall()
    assert blocker._installed is False


@pytest.mark.skipif(sys.platform == "win32", reason="non-Windows-only stub behaviour")
def test_stub_class_does_not_pull_in_ctypes_hook_module():
    # The stub branch should not import ctypes Windows symbols, so accessing
    # the Windows-only constants on the module should fail with AttributeError.
    assert not hasattr(key_blocker, "WH_KEYBOARD_LL")
    assert not hasattr(key_blocker, "KBDLLHOOKSTRUCT")


# ---------------------------------------------------------------------------
# _should_block predicate (Property 36 — examples)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "vk, alt",
    [
        (VK_F4, True),       # Alt+F4
        (VK_TAB, True),      # Alt+Tab
        (VK_LWIN, False),    # Win
        (VK_RWIN, False),    # Win (right)
        (VK_ESCAPE, False),  # Esc
    ],
)
def test_should_block_blocks_documented_shortcuts_while_locked(vk, alt):
    assert _should_block("LOCK", vk, alt) is True


@pytest.mark.parametrize(
    "vk, alt",
    [
        (VK_F4, True),
        (VK_TAB, True),
        (VK_LWIN, False),
        (VK_RWIN, False),
        (VK_ESCAPE, False),
    ],
)
def test_should_block_passes_documented_shortcuts_through_on_panel(vk, alt):
    assert _should_block("PANEL", vk, alt) is False


def test_should_block_does_not_swallow_alone_f4_or_tab():
    # F4 / Tab without Alt are ordinary keys and must pass through.
    assert _should_block("LOCK", VK_F4, alt_pressed=False) is False
    assert _should_block("LOCK", VK_TAB, alt_pressed=False) is False


def test_should_block_passes_unrelated_keys_through():
    # An arbitrary letter key ("A" == 0x41) is never blocked.
    assert _should_block("LOCK", 0x41, alt_pressed=False) is False
    assert _should_block("LOCK", 0x41, alt_pressed=True) is False
    assert _should_block("PANEL", 0x41, alt_pressed=False) is False
