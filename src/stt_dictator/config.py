"""Typed TOML settings, defaults, validation, and atomic persistence."""

from __future__ import annotations

import os
import sys
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import tomli_w

from .errors import ConfigError


@dataclass
class HotkeyConfig:
    key: str = "right_ctrl"
    double_tap_ms: int = 280


@dataclass
class AudioConfig:
    # Empty selects the Windows default input. Otherwise use an exact device name,
    # a unique name substring, or a numeric sounddevice device index.
    device: str = ""
    block_ms: int = 100


@dataclass
class TranscriptionConfig:
    backend: str = "local"
    model_size: str = "small"
    language: str = "en"
    executable: str = "bin/whisper-cli.exe"
    model_path: str = ""
    threads: int = 4
    request_timeout_seconds: int = 90
    groq_model: str = "whisper-large-v3-turbo"
    openai_model: str = "whisper-1"


@dataclass
class LLMConfig:
    # Disabled by default so a fresh local installation makes no network requests.
    enabled: bool = False
    provider: str = "local"
    model: str = "llama3.2:3b"
    endpoint: str = ""
    api_key_env: str = ""
    request_timeout_seconds: int = 45
    max_tokens: int = 1024


@dataclass
class ClipboardConfig:
    restore_previous: bool = False
    restore_delay_ms: int = 1000
    paste_delay_ms: int = 80


@dataclass
class UIConfig:
    position: str = "cursor"  # cursor, top_center, bottom_center
    opacity: float = 0.96
    font_size: int = 10
    show_idle: bool = False


@dataclass
class AppConfig:
    enabled: bool = True
    hands_free_timeout_seconds: int = 300
    min_recording_ms: int = 250
    log_level: str = "INFO"


@dataclass
class Config:
    app: AppConfig = field(default_factory=AppConfig)
    hotkey: HotkeyConfig = field(default_factory=HotkeyConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)
    transcription: TranscriptionConfig = field(default_factory=TranscriptionConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    clipboard: ClipboardConfig = field(default_factory=ClipboardConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    path: Path | None = None

    @property
    def base_dir(self) -> Path:
        return self.path.parent if self.path else Path.cwd()

    def resolve_path(self, value: str | Path) -> Path:
        path = Path(value).expanduser()
        return path if path.is_absolute() else (self.base_dir / path).resolve()

    @property
    def whisper_model_path(self) -> Path:
        configured = self.transcription.model_path
        if configured:
            return self.resolve_path(configured)
        return self.resolve_path(f"models/ggml-{self.transcription.model_size}.bin")

    def to_dict(self) -> dict[str, Any]:
        return {
            "app": asdict(self.app),
            "hotkey": asdict(self.hotkey),
            "audio": asdict(self.audio),
            "transcription": asdict(self.transcription),
            "llm": asdict(self.llm),
            "clipboard": asdict(self.clipboard),
            "ui": asdict(self.ui),
        }

    def validate(self) -> None:
        if self.transcription.backend not in {"local", "groq", "openai"}:
            raise ConfigError("transcription.backend must be local, groq, or openai.")
        if self.transcription.model_size not in {"small", "medium"}:
            raise ConfigError("transcription.model_size must be small or medium.")
        if self.llm.provider not in {"local", "openai", "anthropic", "groq"}:
            raise ConfigError("llm.provider must be local, openai, anthropic, or groq.")
        if self.ui.position not in {"cursor", "top_center", "bottom_center"}:
            raise ConfigError("ui.position must be cursor, top_center, or bottom_center.")
        if not 0.25 <= self.ui.opacity <= 1.0:
            raise ConfigError("ui.opacity must be between 0.25 and 1.0.")
        positive = {
            "hotkey.double_tap_ms": self.hotkey.double_tap_ms,
            "audio.block_ms": self.audio.block_ms,
            "transcription.threads": self.transcription.threads,
            "transcription.request_timeout_seconds": self.transcription.request_timeout_seconds,
            "llm.request_timeout_seconds": self.llm.request_timeout_seconds,
            "llm.max_tokens": self.llm.max_tokens,
            "clipboard.restore_delay_ms": self.clipboard.restore_delay_ms,
            "app.hands_free_timeout_seconds": self.app.hands_free_timeout_seconds,
            "ui.font_size": self.ui.font_size,
        }
        for name, value in positive.items():
            if value <= 0:
                raise ConfigError(f"{name} must be greater than zero.")
        if self.app.hands_free_timeout_seconds > 3600:
            raise ConfigError("app.hands_free_timeout_seconds cannot exceed 3600.")
        if not 0 <= self.app.min_recording_ms <= 10_000:
            raise ConfigError("app.min_recording_ms must be between 0 and 10000.")
        if not 0 <= self.clipboard.paste_delay_ms <= 5000:
            raise ConfigError("clipboard.paste_delay_ms must be between 0 and 5000.")
        # Import here so config validation does not initialize the native hook.
        from .hotkey import parse_hotkey

        parse_hotkey(self.hotkey.key)


class ConfigStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> Config:
        if not self.path.exists():
            config = Config(path=self.path)
            config.validate()
            self.save(config)
            return config
        try:
            with self.path.open("rb") as handle:
                raw = tomllib.load(handle)
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise ConfigError(f"Cannot read {self.path}: {exc}") from exc

        try:
            config = Config(
                app=self._section(AppConfig, raw, "app"),
                hotkey=self._section(HotkeyConfig, raw, "hotkey"),
                audio=self._section(AudioConfig, raw, "audio"),
                transcription=self._section(TranscriptionConfig, raw, "transcription"),
                llm=self._section(LLMConfig, raw, "llm"),
                clipboard=self._section(ClipboardConfig, raw, "clipboard"),
                ui=self._section(UIConfig, raw, "ui"),
                path=self.path,
            )
        except (TypeError, ValueError) as exc:
            raise ConfigError(f"Invalid setting in {self.path}: {exc}") from exc
        config.validate()
        return config

    @staticmethod
    def _section(cls: type, raw: dict[str, Any], name: str) -> Any:
        values = raw.get(name, {})
        if not isinstance(values, dict):
            raise ConfigError(f"[{name}] must be a TOML table.")
        known = set(cls.__dataclass_fields__)
        unknown = set(values) - known
        if unknown:
            raise ConfigError(f"Unknown [{name}] setting(s): {', '.join(sorted(unknown))}")
        for key, value in values.items():
            default = cls.__dataclass_fields__[key].default
            if default is not None and type(value) is not type(default):
                # Exact types reject booleans for integer options and ints for float options.
                raise ConfigError(f"[{name}].{key} has the wrong value type.")
        return cls(**values)

    def save(self, config: Config) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        try:
            temporary.write_bytes(tomli_w.dumps(config.to_dict()).encode("utf-8"))
            os.replace(temporary, self.path)
        except OSError as exc:
            temporary.unlink(missing_ok=True)
            raise ConfigError(f"Cannot save {self.path}: {exc}") from exc


def default_config_path() -> Path:
    override = os.environ.get("STT_DICTATOR_CONFIG")
    if override:
        return Path(override).expanduser().resolve()
    if getattr(sys, "frozen", False):
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
        return root / "STT Dictator" / "config.toml"
    return Path(__file__).resolve().parents[2] / "config.toml"
