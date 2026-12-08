"""Ends a call by sending the app's own hang-up hotkey to its windows."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence

from call_timer.processes import process_name

log = logging.getLogger(__name__)

_MODIFIERS = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B}
_KEYEVENTF_KEYUP = 0x0002
_SW_RESTORE = 9
_ALT = 0x12


class HotkeyError(ValueError):
    """Raised when a hotkey string cannot be understood."""


def parse_hotkey(text: str) -> list[int]:
    """Turn ``"ctrl+shift+h"`` into virtual key codes, modifiers first."""
    parts = [part.strip().lower() for part in text.split("+")]
    if not all(parts):
        raise HotkeyError(f"Invalid hotkey: {text!r}")
    codes = []
    for part in parts[:-1]:
        if part not in _MODIFIERS:
            raise HotkeyError(f"Unknown modifier {part!r} in hotkey {text!r}")
        codes.append(_MODIFIERS[part])
    key = parts[-1]
    if len(key) != 1 or not key.isalnum():
        raise HotkeyError(f"Hotkey {text!r} must end with a single letter or digit")
    codes.append(ord(key.upper()))
    return codes


def find_windows(process_names: Sequence[str]) -> list[int]:
    """Handles of visible, titled top-level windows owned by the given executables."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    wanted = {name.lower() for name in process_names}
    handles: list[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if process_name(pid.value).lower() in wanted:
                handles.append(hwnd)
        return True

    user32.EnumWindows(visit, 0)
    return handles


def _focus(hwnd: int) -> bool:
    import ctypes

    user32 = ctypes.windll.user32
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, _SW_RESTORE)
    # Windows only lets a process take the foreground right after input; a
    # lone Alt press satisfies that rule.
    user32.keybd_event(_ALT, 0, 0, 0)
    user32.keybd_event(_ALT, 0, _KEYEVENTF_KEYUP, 0)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.3)
    return user32.GetForegroundWindow() == hwnd


def _press(codes: Sequence[int]) -> None:
    import ctypes

    user32 = ctypes.windll.user32
    for code in codes:
        user32.keybd_event(code, 0, 0, 0)
    for code in reversed(codes):
        user32.keybd_event(code, 0, _KEYEVENTF_KEYUP, 0)


def hang_up(
    process_names: Sequence[str],
    hotkey: str,
    call_still_active: Callable[[], bool],
    settle_seconds: float = 3.0,
) -> bool:
    """Send the hang-up hotkey to each candidate window until the call ends.

    Returns True once ``call_still_active`` reports the call is gone.
    """
    codes = parse_hotkey(hotkey)
    windows = find_windows(process_names)
    if not windows:
        log.warning("Hang-up: no window found for %s", ", ".join(process_names))
        return False
    for hwnd in windows:
        if not _focus(hwnd):
            log.warning("Hang-up: could not focus window %s", hwnd)
            continue
        _press(codes)
        time.sleep(settle_seconds)
        if not call_still_active():
            log.info("Hang-up: call ended after hotkey to window %s", hwnd)
            return True
    log.warning("Hang-up: hotkey sent to %d window(s) but the call is still active", len(windows))
    return False
