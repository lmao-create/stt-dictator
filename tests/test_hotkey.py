import pytest

from stt_dictator.errors import ConfigError
from stt_dictator.hotkey import HotkeyTracker, key_name_from_windows, parse_hotkey


def test_right_ctrl_hold_release_and_autorepeat():
    tracker = HotkeyTracker(parse_hotkey("right_ctrl"))
    first = tracker.process("right_ctrl", True)
    repeat = tracker.process("right_ctrl", True)
    release = tracker.process("right_ctrl", False)

    assert first is not None and first.hotkey == "down" and first.is_new_press
    assert repeat is not None and not repeat.hotkey and not repeat.cancel
    assert release is not None and release.hotkey == "up"


def test_double_tap_produces_two_distinct_presses():
    tracker = HotkeyTracker(parse_hotkey("caps_lock"))
    assert tracker.process("caps_lock", True).hotkey == "down"
    assert tracker.process("caps_lock", False).hotkey == "up"
    assert tracker.process("caps_lock", True).hotkey == "down"


def test_other_ctrl_cancels_without_affecting_hotkey():
    tracker = HotkeyTracker(parse_hotkey("right_ctrl"))
    tracker.process("right_ctrl", True)
    cancel = tracker.process("left_ctrl", True)
    assert cancel is not None and cancel.cancel and not cancel.hotkey
    # Returning False/nothing to Windows is never part of this API: the native
    # hook always calls CallNextHookEx, preserving Ctrl+C/V/Z.
    assert tracker.process("left_ctrl", False).cancel is False


def test_chord_requires_modifiers_and_releases_with_any_component():
    tracker = HotkeyTracker(parse_hotkey("ctrl+alt+space"))
    assert tracker.process("space", True).hotkey == ""
    tracker.reset()
    assert tracker.process("left_ctrl", True).cancel  # idle controller ignores this
    assert not tracker.process("left_alt", True).cancel
    assert tracker.process("space", True).hotkey == "down"
    assert tracker.process("space", True).hotkey == ""  # key repeat
    assert tracker.process("left_alt", False).hotkey == "up"


def test_generic_ctrl_tracks_both_physical_controls():
    tracker = HotkeyTracker(parse_hotkey("ctrl+space"))
    tracker.process("left_ctrl", True)
    tracker.process("right_ctrl", True)
    tracker.process("left_ctrl", False)
    assert tracker.process("space", True).hotkey == "down"


def test_injected_ctrl_v_is_ignored():
    tracker = HotkeyTracker(parse_hotkey("caps_lock"))
    assert tracker.process("left_ctrl", True, injected=True) is None
    assert tracker.process("v", True, injected=True) is None


@pytest.mark.parametrize("value", ["", "ctrl+", "ctrl+alt", "ctrl+ctrl+x", "not-a-real-key"])
def test_invalid_hotkeys(value: str):
    with pytest.raises(ConfigError):
        parse_hotkey(value)


def test_windows_extended_control_mapping():
    assert key_name_from_windows(0x11, 0x1D, 0) == "left_ctrl"
    assert key_name_from_windows(0x11, 0x1D, 1) == "right_ctrl"
    assert key_name_from_windows(0x20, 0x39, 0) == "space"
