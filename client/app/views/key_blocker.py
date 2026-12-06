"""Windows low-level keyboard hook for the Lock_Screen.

The hook blocks ``Alt+F4``, ``Alt+Tab``, the Windows key (left/right) and
``Esc`` while the lock screen is the active view, so a customer cannot escape
the fullscreen lock screen via OS shortcuts. Once the in-session panel is
shown the hook is uninstalled and all shortcuts behave normally
(see Requirement 2.2 / Property 36).

On non-Windows platforms ``KeyBlocker`` is a no-op stub exposing the same
public API so the rest of the client and the unit tests can run anywhere
(Linux/macOS/CI).
"""
from __future__ import annotations

import sys
from typing import Literal, Optional

ViewState = Literal["LOCK", "PANEL"]

# ---------------------------------------------------------------------------
# Windows virtual-key codes
#
# These are defined unconditionally so the pure ``_should_block`` predicate
# and the unit tests can reference them on every platform.
# ---------------------------------------------------------------------------
VK_TAB = 0x09
VK_ESCAPE = 0x1B
VK_MENU = 0x12  # Alt key
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_F4 = 0x73

# Modal shortcut combinations the lock screen must swallow.
_BARE_BLOCKED_KEYS = frozenset({VK_LWIN, VK_RWIN, VK_ESCAPE})
_ALT_BLOCKED_KEYS = frozenset({VK_F4, VK_TAB})


def _should_block(view_state: ViewState, vk_code: int, alt_pressed: bool) -> bool:
    """Return ``True`` iff this key event must be swallowed by the hook.

    The decision is purely a function of the current view, the virtual-key
    code and whether Alt is held. While the panel is active the hook is
    expected to be uninstalled, but the predicate also returns ``False`` for
    ``view_state == 'PANEL'`` so the implementation is safe under races
    between message arrival and ``set_view_state``.
    """
    if view_state != "LOCK":
        return False
    if vk_code in _BARE_BLOCKED_KEYS:
        return True
    if alt_pressed and vk_code in _ALT_BLOCKED_KEYS:
        return True
    return False


if sys.platform == "win32":  # pragma: no cover - Windows-only branch
    import ctypes
    from ctypes import wintypes

    WH_KEYBOARD_LL = 13
    HC_ACTION = 0
    WM_KEYDOWN = 0x0100
    WM_KEYUP = 0x0101
    WM_SYSKEYDOWN = 0x0104
    WM_SYSKEYUP = 0x0105
    LLKHF_ALTDOWN = 0x20

    LRESULT = ctypes.c_ssize_t
    ULONG_PTR = ctypes.c_size_t

    class KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = (
            ("vkCode", wintypes.DWORD),
            ("scanCode", wintypes.DWORD),
            ("flags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        )

    LowLevelKeyboardProc = ctypes.WINFUNCTYPE(
        LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM
    )

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _user32.SetWindowsHookExW.restype = wintypes.HHOOK
    _user32.SetWindowsHookExW.argtypes = (
        ctypes.c_int,
        LowLevelKeyboardProc,
        wintypes.HMODULE,
        wintypes.DWORD,
    )
    _user32.CallNextHookEx.restype = LRESULT
    _user32.CallNextHookEx.argtypes = (
        wintypes.HHOOK,
        ctypes.c_int,
        wintypes.WPARAM,
        wintypes.LPARAM,
    )
    _user32.UnhookWindowsHookEx.restype = wintypes.BOOL
    _user32.UnhookWindowsHookEx.argtypes = (wintypes.HHOOK,)
    _kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    _kernel32.GetModuleHandleW.argtypes = (wintypes.LPCWSTR,)

    class KeyBlocker:
        """Windows low-level keyboard hook bound to the lock screen view.

        ``install`` registers a ``WH_KEYBOARD_LL`` hook; ``uninstall`` removes
        it. While the hook is installed and ``view_state == 'LOCK'``, key
        events that match ``Alt+F4``, ``Alt+Tab``, ``Win`` or ``Esc`` are
        swallowed; every other event is forwarded to the next hook in the
        chain via ``CallNextHookEx``.
        """

        def __init__(self) -> None:
            self._view_state: ViewState = "LOCK"
            self._hook: Optional[int] = None
            # Keep the callback alive for the lifetime of the hook so the GC
            # cannot reclaim it while Windows still holds a pointer to it.
            self._proc: Optional[LowLevelKeyboardProc] = None
            self._alt_down = False

        def set_view_state(self, view: ViewState) -> None:
            if view not in ("LOCK", "PANEL"):
                raise ValueError(f"unknown view state: {view!r}")
            self._view_state = view

        def install(self) -> None:
            if self._hook is not None:
                return
            self._proc = LowLevelKeyboardProc(self._callback)
            module = _kernel32.GetModuleHandleW(None)
            hook = _user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, module, 0)
            if not hook:
                err = ctypes.get_last_error()
                self._proc = None
                raise OSError(err, "SetWindowsHookExW failed")
            self._hook = hook

        def uninstall(self) -> None:
            if self._hook is None:
                return
            _user32.UnhookWindowsHookEx(self._hook)
            self._hook = None
            self._proc = None
            self._alt_down = False

        def _callback(self, n_code: int, w_param: int, l_param: int) -> int:
            if n_code == HC_ACTION:
                kbd = ctypes.cast(
                    l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)
                ).contents
                vk = int(kbd.vkCode)
                is_keydown = w_param in (WM_KEYDOWN, WM_SYSKEYDOWN)
                is_keyup = w_param in (WM_KEYUP, WM_SYSKEYUP)
                # Track the Alt key across events. A low-level hook does not
                # see the synthetic state of the keyboard, so we maintain it
                # ourselves and also honour the LLKHF_ALTDOWN flag set by
                # Windows during WM_SYSKEYDOWN.
                if vk == VK_MENU:
                    if is_keydown:
                        self._alt_down = True
                    elif is_keyup:
                        self._alt_down = False
                alt_pressed = self._alt_down or bool(kbd.flags & LLKHF_ALTDOWN)
                if is_keydown and _should_block(self._view_state, vk, alt_pressed):
                    return 1  # swallow the event
            return _user32.CallNextHookEx(self._hook, n_code, w_param, l_param)

else:

    class KeyBlocker:
        """No-op stub used on non-Windows platforms (Linux/macOS/CI).

        Mirrors the public surface of the Windows implementation so callers
        and tests can be platform-agnostic. ``install`` and ``uninstall``
        simply flip an internal flag; no real OS hook is registered.
        """

        def __init__(self) -> None:
            self._view_state: ViewState = "LOCK"
            self._installed = False

        def set_view_state(self, view: ViewState) -> None:
            if view not in ("LOCK", "PANEL"):
                raise ValueError(f"unknown view state: {view!r}")
            self._view_state = view

        def install(self) -> None:
            self._installed = True

        def uninstall(self) -> None:
            self._installed = False
