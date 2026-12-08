from pathlib import Path

import pytest

from stt_dictator.config import Config, ConfigStore
from stt_dictator.errors import ConfigError


def test_default_config_is_offline_and_valid(tmp_path: Path):
    store = ConfigStore(tmp_path / "config.toml")
    config = store.load()

    assert config.transcription.backend == "local"
    assert config.llm.enabled is False
    assert config.app.hands_free_timeout_seconds == 300
    assert store.path.exists()
    assert config.whisper_model_path == tmp_path / "models" / "ggml-small.bin"


def test_round_trip_preserves_settings(tmp_path: Path):
    store = ConfigStore(tmp_path / "config.toml")
    config = Config(path=store.path)
    config.hotkey.key = "ctrl+alt+space"
    config.transcription.backend = "groq"
    config.transcription.model_size = "medium"
    config.llm.enabled = True
    config.llm.provider = "anthropic"
    config.clipboard.restore_previous = True
    store.save(config)

    loaded = store.load()
    assert loaded.to_dict() == config.to_dict()
    assert loaded.whisper_model_path.name == "ggml-medium.bin"


@pytest.mark.parametrize(
    ("section", "setting", "value"),
    [
        ("transcription", "backend", "invalid"),
        ("transcription", "model_size", "tiny"),
        ("llm", "provider", "invalid"),
        ("ui", "position", "everywhere"),
        ("hotkey", "key", "not_a_key"),
    ],
)
def test_invalid_values_are_rejected(section: str, setting: str, value: str):
    config = Config()
    setattr(getattr(config, section), setting, value)
    with pytest.raises(ConfigError):
        config.validate()


def test_unknown_and_wrong_typed_settings_have_useful_errors(tmp_path: Path):
    path = tmp_path / "config.toml"
    path.write_text("[audio]\nunknown = true\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="Unknown"):
        ConfigStore(path).load()

    path.write_text("[app]\nhands_free_timeout_seconds = true\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="wrong value type"):
        ConfigStore(path).load()


def test_absolute_model_path_is_not_rebased(tmp_path: Path):
    absolute = (tmp_path / "elsewhere" / "model.bin").resolve()
    config = Config(path=tmp_path / "settings" / "config.toml")
    config.transcription.model_path = str(absolute)
    assert config.whisper_model_path == absolute
