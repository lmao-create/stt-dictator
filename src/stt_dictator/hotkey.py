"""Passive Windows low-level keyboard hook and configurable hotkey tracking."""

from __future__ import annotations

import ctypes
import logging
import threading
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass

from .errors import ConfigError, DictationError

log = logging.getLogger(__name__)

_ALIASES = {
    "rctrl": "right_ctrl",
    "rightctrl": "right_ctrl",
    "right_control": "right_ctrl",
    "lctrl": "left_ctrl",
    "leftctrl": "left_ctrl",
    "left_control": "left_ctrl",
    "control": "ctrl",
    "capslock": "caps_lock",
    "caps": "caps_lock",
    "esc": "escape",
    "return": "enter",
    "option": "alt",
    "ralt": "right_alt",
    "lalt": "left_alt",
    "rshift": "right_shift",
    "lshift": "left_shift",
    "spacebar": "space",
}
_MODIFIERS = {
    "ctrl",
    "left_ctrl",
    "right_ctrl",
    "alt",
    "left_alt",
    "right_alt",
    "shift",
    "left_shift",
    "right_shift",
    "win",
}
_NAMED_VK = {
    "space": 0x20,
    "caps_lock": 0x14,
    "enter": 0x0D,
    "tab": 0x09,
    "escape": 0x1B,
    "backspace": 0x08,
    "delete": 0x2E,
    "insert": 0x2D,
    "home": 0x24,
    "end": 0x23,
    "page_up": 0x21,
    "page_down": 0x22,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
    **{f"f{number}": 0x6F + number for number in range(1, 25)},
}


def _normalize(value: str) -> str:
    key = value.strip().lower().replace("-", "_").replace(" ", "_")
    if key == "space_bar":
        key = "space"
    return _ALIASES.get(key, key)


@dataclass(frozen=True)
class HotkeySpec:
    trigger: str
    modifiers: frozenset[str]

    @property
    def keys(self) -> frozenset[str]:
        return self.modifiers | {self.trigger}

    @property
    def uses_ctrl(self) -> bool:
        return bool(self.keys & {"ctrl", "left_ctrl", "right_ctrl"})

    def matches_modifier(self, key: str) -> bool:
        """Whether a physical key could be the start of this hotkey chord."""
        return any(_matches(modifier, key) for modifier in self.modifiers)


def parse_hotkey(value: str) -> HotkeySpec:
    parts = [_normalize(part) for part in value.split("+")]
    if not value.strip() or any(not part for part in parts):
        raise ConfigError("hotkey.key cannot be empty or contain an empty chord component.")
    if len(set(parts)) != len(parts):
        raise ConfigError("hotkey.key cannot contain duplicate keys.")
    for part in parts:
        if not is_supported_key(part):
            raise ConfigError(f"Unsupported hotkey key: {part!r}.")
    trigger = parts[-1]
    modifiers = frozenset(parts[:-1])
    if len(parts) > 1 and trigger in _MODIFIERS:
        raise ConfigError("In a hotkey chord, the final key must be a non-modifier (for example, space).")
    if len(parts) > 4:
        raise ConfigError("Hotkey chords support at most three modifiers and one trigger key.")
    return HotkeySpec(trigger=trigger, modifiers=modifiers)


def is_supported_key(key: str) -> bool:
    return (
        key in _MODIFIERS
        or key in _NAMED_VK
        or key in {"win", "left_win", "right_win"}
        or (len(key) == 1 and (key.isalnum() or key in "`;=[]\\,./'-"))
    )


def _matches(configured: str, actual: str) -> bool:
    if configured == actual:
        return True
    return (
        (configured == "ctrl" and actual in {"left_ctrl", "right_ctrl"})
        or (configured == "alt" and actual in {"left_alt", "right_alt"})
        or (configured == "shift" and actual in {"left_shift", "right_shift"})
        or (configured == "win" and actual in {"left_win", "right_win"})
    )


@dataclass(frozen=True)
class KeyEvent:
    key: str
    is_down: bool
    is_new_press: bool
    hotkey: str = ""  # down, up, or empty
    cancel: bool = False


class HotkeyTracker:
    """Pure key/chord tracker. It never consumes a key event."""

    def __init__(self, spec: HotkeySpec):
        self.spec = spec
        self._physical_pressed: set[str] = set()
        self._pressed: set[str] = set()
        self._hotkey_active = False

    def reset(self) -> None:
        self._physical_pressed.clear()
        self._pressed.clear()
        self._hotkey_active = False

    def process(self, key: str, is_down: bool, injected: bool = False) -> KeyEvent | None:
        if injected:
            return None
        is_new = is_down and key not in self._physical_pressed
        if is_down:
            self._physical_pressed.add(key)
            self._pressed.add(key)
            if key.startswith("left_") or key.startswith("right_"):
                self._pressed.add(key.split("_", 1)[1])
        else:
            self._physical_pressed.discard(key)
            self._pressed.discard(key)
            if key.startswith("left_") or key.startswith("right_"):
                generic = key.split("_", 1)[1]
                if not any(_matches(generic, item) for item in self._physical_pressed):
                    self._pressed.discard(generic)

        hotkey = ""
        if is_down and not self._hotkey_active and is_new:
            modifiers_down = all(
                any(_matches(modifier, pressed) for pressed in self._pressed)
                for modifier in self.spec.modifiers
            )
            if _matches(self.spec.trigger, key) and modifiers_down:
                self._hotkey_active = True
                hotkey = "down"
        elif not is_down and self._hotkey_active:
            if any(_matches(configured, key) for configured in self.spec.keys):
                self._hotkey_active = False
                hotkey = "up"

        cancel = bool(
            is_down
            and is_new
            and not hotkey
            and key in {"left_ctrl", "right_ctrl"}
        )
        return KeyEvent(key=key, is_down=is_down, is_new_press=is_new, hotkey=hotkey, cancel=cancel)


def key_name_from_windows(vk_code: int, scan_code: int, flags: int) -> str:
    extended = bool(flags & 0x01)
    if vk_code in {0x10, 0xA0, 0xA1}:  # Shift
        if vk_code == 0xA1 or scan_code == 0x36:
            return "right_shift"
        return "left_shift"
    if vk_code in {0x11, 0xA2, 0xA3}:  # Control
        return "right_ctrl" if vk_code == 0xA3 or extended else "left_ctrl"
    if vk_code in {0x12, 0xA4, 0xA5}:  # Alt
        return "right_alt" if vk_code == 0xA5 or extended else "left_alt"
    if vk_code in {0x5B, 0x5C}:
        return "left_win" if vk_code == 0x5B else "right_win"
    for name, code in _NAMED_VK.items():
        if code == vk_code:
            return name
    if 0x30 <= vk_code <= 0x39 or 0x41 <= vk_code <= 0x5A:
        return chr(vk_code).lower()
    punctuation = {
        0xC0: "`", 0xBA: ";", 0xBB: "=", 0xDB: "[", 0xDD: "]",
        0xDC: "\\", 0xBC: ",", 0xBD: "-", 0xBE: ".", 0xBF: "/", 0xDE: "'",
    }
    return punctuation.get(vk_code, f"vk_{vk_code}")


# Native declarations are intentionally isolated from the pure parser/tracker tests.
if ctypes.sizeof(ctypes.c_void_p) == 8:
    _ULONG_PTR = ctypes.c_ulonglong
else:
    _ULONG_PTR = wintypes.ULONG


class _KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", _ULONG_PTR),
    ]


class WindowsKeyboardHook:
    """WH_KEYBOARD_LL listener with its own required Windows message loop."""

    def __init__(self, tracker: HotkeyTracker, callback: Callable[[KeyEvent], None]):
        self._tracker = tracker
        self._callback = callback
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._hook = None
        self._native_callback = None
        self._ready = threading.Event()
        self._start_error: Exception | None = None
        self._stopping = threading.Event()

    def update_hotkey(self, spec: HotkeySpec) -> None:
        # Replace, rather than mutate, so the hook thread never observes a partial reset.
        self._tracker = HotkeyTracker(spec)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._ready.clear()
        self._stopping.clear()
        self._start_error = None
        self._hook = None
        self._thread = threading.Thread(target=self._run, name="keyboard-hook", daemon=True)
        self._thread.start()
        ready = self._ready.wait(timeout=5)
        if self._start_error or not ready or not self._hook:
            message = str(self._start_error or "The Windows keyboard hook did not start.")
            self.stop()
            raise DictationError(message)

    def _run(self) -> None:
        try:
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        except (OSError, AttributeError):
            self._start_error = DictationError("Global hotkeys are only supported on Windows.")
            self._ready.set()
            return

        result_type = ctypes.c_longlong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_long
        callback_type = ctypes.WINFUNCTYPE(
            result_type,
            ctypes.c_int,
            wintypes.WPARAM,
            ctypes.POINTER(_KBDLLHOOKSTRUCT),
        )
        user32.SetWindowsHookExW.argtypes = [
            ctypes.c_int, callback_type, wintypes.HINSTANCE, wintypes.DWORD
        ]
        user32.SetWindowsHookExW.restype = wintypes.HHOOK
        user32.CallNextHookEx.argtypes = [
            wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, ctypes.POINTER(_KBDLLHOOKSTRUCT)
        ]
        user32.CallNextHookEx.restype = result_type
        user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
        user32.GetMessageW.argtypes = [
            ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT
        ]
        user32.PostThreadMessageW.argtypes = [
            wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
        ]
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        self._thread_id = kernel32.GetCurrentThreadId()

        def low_level_handler(code: int, message: int, data: ctypes.POINTER(_KBDLLHOOKSTRUCT)):
            if code == 0 and message in {0x100, 0x101, 0x104, 0x105}:
                item = data.contents
                try:
                    event = self._tracker.process(
                        key_name_from_windows(item.vkCode, item.scanCode, item.flags),
                        is_down=message in {0x100, 0x104},
                        injected=bool(item.flags & 0x10),
                    )
                    if event:
                        self._callback(event)
                except Exception:
                    log.exception("Keyboard event handler failed")
            return user32.CallNextHookEx(self._hook, code, message, data)

        self._native_callback = callback_type(low_level_handler)
        self._hook = user32.SetWindowsHookExW(
            13, self._native_callback, kernel32.GetModuleHandleW(None), 0  # WH_KEYBOARD_LL
        )
        if not self._hook:
            error = ctypes.get_last_error()
            self._start_error = DictationError(
                f"Cannot register the global keyboard hook (Windows error {error}). "
                "Check security software and run the app at the same privilege level as your other apps."
            )
            self._ready.set()
            return
        self._ready.set()
        message = wintypes.MSG()
        while not self._stopping.is_set() and user32.GetMessageW(
            ctypes.byref(message), None, 0, 0
        ) > 0:
            # The low-level hook is invoked by GetMessage; no window messages need dispatching.
            pass
        user32.UnhookWindowsHookEx(self._hook)
        self._hook = None

    def stop(self) -> None:
        self._stopping.set()
        if self._thread_id:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)  # WM_QUIT
            except OSError:
                pass
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=2)
        if self._thread and not self._thread.is_alive():
            self._thread = None
            self._thread_id = 0
            self._native_callback = None
