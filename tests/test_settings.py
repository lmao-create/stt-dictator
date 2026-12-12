from pathlib import Path

import pytest
from PySide6.QtWidgets import QDialog, QMessageBox

from stt_dictator.config import Config
from stt_dictator.ui.settings import SettingsDialog


@pytest.fixture
def dialog(qtbot, monkeypatch, tmp_path: Path):
    monkeypatch.setattr("stt_dictator.ui.settings.list_microphones", lambda: [])
    config = Config(path=tmp_path / "config.toml")
    applied = []
    item = SettingsDialog(config, applied.append)
    qtbot.addWidget(item)
    item.test_applied = applied
    item.test_original = config
    return item


def test_apply_updates_all_runtime_categories(dialog):
    dialog.hotkey.setCurrentText("ctrl+alt+space")
    dialog.double_tap_ms.setValue(350)
    dialog.hands_free_timeout.setValue(120)
    dialog.backend.setCurrentIndex(dialog.backend.findData("groq"))
    dialog.llm_enabled.setChecked(True)
    dialog.llm_provider.setCurrentIndex(dialog.llm_provider.findData("groq"))
    dialog.llm_model.setText("cleanup-model")
    dialog.restore_clipboard.setChecked(True)
    dialog.ui_position.setCurrentIndex(dialog.ui_position.findData("bottom_center"))

    dialog._apply()

    assert len(dialog.test_applied) == 1
    saved = dialog.test_applied[0]
    assert saved.hotkey.key == "ctrl+alt+space"
    assert saved.hotkey.double_tap_ms == 350
    assert saved.app.hands_free_timeout_seconds == 120
    assert saved.transcription.backend == "groq"
    assert saved.llm.provider == "groq"
    assert saved.llm.model == "cleanup-model"
    assert saved.clipboard.restore_previous is True
    assert saved.ui.position == "bottom_center"
    assert dialog.test_original.hotkey.key == "right_ctrl"


def test_invalid_hotkey_is_not_applied(dialog, monkeypatch):
    errors = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: errors.append(args))
    dialog.hotkey.setCurrentText("not-a-real-key")

    dialog._apply()

    assert dialog.test_applied == []
    assert len(errors) == 1


def test_save_closes_dialog(dialog):
    dialog.hotkey.setCurrentText("f9")
    dialog._save_and_close()
    assert dialog.result() == QDialog.DialogCode.Accepted
    assert dialog.test_applied[0].hotkey.key == "f9"


def test_cancel_does_not_change_original(dialog):
    dialog.hotkey.setCurrentText("f9")
    dialog.reject()
    assert dialog.result() == QDialog.DialogCode.Rejected
    assert dialog.test_applied == []
    assert dialog.test_original.hotkey.key == "right_ctrl"
