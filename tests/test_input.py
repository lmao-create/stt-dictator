import ctypes

from stt_dictator.input import INPUT, _key


def test_sendinput_struct_layout_matches_windows_64_bit():
    # KEYBDINPUT must be aligned for SendInput on 64-bit Windows.
    assert ctypes.sizeof(INPUT) in {28, 40}
    event = _key(0x56)
    assert event.type == 1
    assert event.ki.wVk == 0x56
    assert event.ki.dwFlags == 0
    assert _key(0x56, True).ki.dwFlags == 2
