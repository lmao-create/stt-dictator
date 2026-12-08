import sys

import pytest

from stt_dictator.hotkey import HotkeyTracker, WindowsKeyboardHook, parse_hotkey


@pytest.mark.skipif(sys.platform != "win32", reason="Windows API smoke test")
def test_native_keyboard_hook_starts_and_stops_cleanly():
    hook = WindowsKeyboardHook(HotkeyTracker(parse_hotkey("right_ctrl")), lambda event: None)
    hook.start()
    try:
        assert hook._hook
    finally:
        hook.stop()
    assert hook._hook is None
