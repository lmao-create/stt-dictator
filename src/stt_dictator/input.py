"""Focus-independent Ctrl+V insertion through the Windows SendInput API."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from .errors import ClipboardError

if ctypes.sizeof(ctypes.c_void_p) == 8:
    ULONG_PTR = ctypes.c_ulonglong
else:
    ULONG_PTR = wintypes.ULONG


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("union",)
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUTUNION)]


def _key(vk: int, key_up: bool = False) -> INPUT:
    return INPUT(type=1, ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=2 if key_up else 0, time=0, dwExtraInfo=0))


def send_paste() -> None:
    """Send an injected Ctrl+V without changing foreground-window focus."""
    if not hasattr(ctypes, "WinDLL"):
        raise ClipboardError("Simulated Windows input is only available on Windows.")
    events = (_key(0x11), _key(0x56), _key(0x56, True), _key(0x11, True))
    array = (INPUT * len(events))(*events)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    sent = user32.SendInput(len(events), array, ctypes.sizeof(INPUT))
    if sent != len(events):
        error = ctypes.get_last_error()
        raise ClipboardError(
            f"Windows blocked simulated paste input (error {error}). "
            "The transcript is still on the clipboard; press Ctrl+V manually."
        )
