from pathlib import Path

import pytest

from stt_dictator.config import Config, ConfigStore
from stt_dictator.controller import DictationController, Mode, State
from stt_dictator.hotkey import HotkeyTracker, KeyEvent, parse_hotkey


class Action:
    def __init__(self):
        self.checked = False

    def isChecked(self):
        return self.checked

    def setChecked(self, value):
        self.checked = value

    def blockSignals(self, value):
        pass


class Tray:
    def __init__(self):
        self.enabled_action = Action()
        self.messages = []
        self.activity = None

    def set_activity(self, activity, hands_free=False):
        self.activity = (activity, hands_free)

    def notify(self, message, error=False):
        self.messages.append((message, error))


class Pill:
    def __init__(self):
        self.statuses = []

    def show_status(self, text, kind="idle"):
        self.statuses.append((text, kind))

    def show_idle(self):
        self.statuses.append(("Idle", "idle"))

    def apply_settings(self, config):
        self.ui_config = config


class Inserter:
    def update_settings(self, *args):
        pass

    def insert(self, text):
        pass


class Recorder:
    duration_ms = 1000

    def __init__(self, device, block_ms, path):
        self.path = path

    def start(self):
        self.path.write_bytes(b"wav")
        return self.path

    def stop(self):
        return self.path

    def discard(self):
        self.path.unlink(missing_ok=True)


class PausedThread:
    def __init__(self, target, name, daemon):
        self.target = target

    def start(self):
        pass

    def join(self, timeout=None):
        pass

    def is_alive(self):
        return False


def press(key="right_ctrl"):
    return KeyEvent(key=key, is_down=True, is_new_press=True, hotkey="down")


def release(key="right_ctrl"):
    return KeyEvent(key=key, is_down=False, is_new_press=False, hotkey="up")


@pytest.fixture
def controller(qtbot, monkeypatch, tmp_path: Path):
    config = Config(path=tmp_path / "config.toml")
    config.hotkey.double_tap_ms = 30
    store = ConfigStore(config.path)
    monkeypatch.setattr(
        "stt_dictator.controller.AudioRecorder",
        lambda device, block_ms: Recorder(device, block_ms, tmp_path / "recording.wav"),
    )
    monkeypatch.setattr("stt_dictator.controller.threading.Thread", PausedThread)
    item = DictationController(config, store, Pill(), Tray(), Inserter())
    yield item
    item.shutdown()


def test_double_tap_converts_same_recording_to_hands_free(controller):
    controller.handle_key_event(press())
    audio_path = controller._recorder.path
    controller.handle_key_event(release())
    assert controller._release_timer.isActive()
    controller.handle_key_event(press())

    assert controller.state == State.RECORDING
    assert controller.mode == Mode.HANDS_FREE
    assert controller._recorder.path == audio_path
    assert not controller._release_timer.isActive()
    assert controller._hands_free_timer.isActive()


def test_single_hold_release_starts_processing(controller, qtbot):
    controller.handle_key_event(press())
    controller.handle_key_event(release())
    qtbot.waitUntil(lambda: controller.state == State.PROCESSING, timeout=1000)
    assert controller._workers
    assert controller.pill.statuses[-1] == ("Transcribing", "processing")


def test_new_ctrl_cancels_recording_and_discards_audio(controller, tmp_path: Path):
    controller.handle_key_event(press())
    cancel = KeyEvent(key="left_ctrl", is_down=True, is_new_press=True, cancel=True)
    controller.handle_key_event(cancel)

    assert controller.state == State.IDLE
    assert not (tmp_path / "recording.wav").exists()
    assert controller.pill.statuses[-1][0] == "Cancelled"


def test_hotkey_ctrl_cancels_processing(controller):
    controller.handle_key_event(press())
    controller.handle_key_event(release())
    controller._finish_recording()
    controller.handle_key_event(press())
    assert controller.state == State.IDLE


def test_hands_free_tap_stops_instead_of_cancelling(controller):
    controller.toggle_hands_free()
    controller.handle_key_event(press())
    assert controller.state == State.PROCESSING
    assert controller._workers


def test_full_ctrl_chord_double_tap_stop_and_processing_cancel(controller):
    controller.hotkey_spec = parse_hotkey("ctrl+alt+space")
    tracker = HotkeyTracker(controller.hotkey_spec)

    def send(key, down):
        event = tracker.process(key, down)
        if event:
            controller.handle_key_event(event)

    def tap():
        send("left_ctrl", True)
        send("left_alt", True)
        send("space", True)
        send("space", False)
        send("left_alt", False)
        send("left_ctrl", False)

    tap()
    assert controller.state == State.RECORDING
    tap()
    assert controller.mode == Mode.HANDS_FREE
    assert not controller._chord_cancel_timer.isActive()
    tap()
    assert controller.state == State.PROCESSING
    tap()
    assert controller.state == State.IDLE


def test_standalone_ctrl_with_chord_hotkey_cancels_after_disambiguation(controller, qtbot):
    controller.hotkey_spec = parse_hotkey("ctrl+alt+space")
    controller.toggle_hands_free()
    event = KeyEvent(key="left_ctrl", is_down=True, is_new_press=True, cancel=True)
    controller.handle_key_event(event)
    assert controller._chord_cancel_timer.isActive()
    qtbot.waitUntil(lambda: controller.state == State.IDLE, timeout=1000)


def test_settings_dialog_suspends_global_input(controller):
    controller.set_input_suspended(True)
    controller.handle_key_event(press())
    assert controller.state == State.IDLE
    controller.set_input_suspended(False)
    controller.handle_key_event(press())
    assert controller.state == State.RECORDING


def test_apply_settings_updates_hotkey_and_enabled_state(controller):
    updated = Config(path=controller.config.path)
    updated.hotkey.key = "f9"
    updated.app.enabled = False
    updated.ui.show_idle = True
    controller.apply_settings(updated)
    assert controller.hotkey_spec.trigger == "f9"
    assert controller.enabled is False
    assert controller.pill.ui_config.show_idle is True
