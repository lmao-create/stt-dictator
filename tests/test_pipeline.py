import threading
from pathlib import Path

from stt_dictator.config import Config
from stt_dictator.errors import LLMError
from stt_dictator.pipeline import SpeechPipeline


class FakeTranscriber:
    def transcribe(self, audio_path: Path, cancel_event: threading.Event) -> str:
        return "um this is is a test"


def test_disabled_cleanup_returns_raw_text(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("stt_dictator.pipeline.create_transcriber", lambda config: FakeTranscriber())
    result = SpeechPipeline(Config(path=tmp_path / "config.toml"), threading.Event()).run(tmp_path / "a.wav")
    assert result.raw_text == result.final_text == "um this is is a test"
    assert not result.cleanup_warning


def test_llm_failure_preserves_raw_dictation(monkeypatch, tmp_path: Path):
    class BrokenCleaner:
        def __init__(self, config):
            pass

        def clean(self, transcript, cancel_event):
            raise LLMError("offline")

    monkeypatch.setattr("stt_dictator.pipeline.create_transcriber", lambda config: FakeTranscriber())
    monkeypatch.setattr("stt_dictator.pipeline.LLMCleaner", BrokenCleaner)
    config = Config(path=tmp_path / "config.toml")
    config.llm.enabled = True
    result = SpeechPipeline(config, threading.Event()).run(tmp_path / "a.wav")
    assert result.final_text == result.raw_text
    assert "offline" in result.cleanup_warning
