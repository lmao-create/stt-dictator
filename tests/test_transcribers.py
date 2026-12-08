import subprocess
import threading
from pathlib import Path

import pytest

from stt_dictator.config import Config
from stt_dictator.errors import OperationCancelled, TranscriptionError
from stt_dictator.transcribers import CloudWhisperTranscriber, WhisperCppTranscriber


def test_local_missing_executable_is_graceful(tmp_path: Path):
    config = Config(path=tmp_path / "config.toml")
    transcriber = WhisperCppTranscriber(config)
    with pytest.raises(TranscriptionError, match="executable not found"):
        transcriber.transcribe(tmp_path / "audio.wav", threading.Event())


def test_cloud_missing_key_does_not_make_network_request(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    config = Config(path=tmp_path / "config.toml")
    config.transcription.backend = "groq"
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"wav")
    with pytest.raises(TranscriptionError, match="GROQ_API_KEY"):
        CloudWhisperTranscriber(config).transcribe(audio, threading.Event())


def test_whisper_command_and_text_file(tmp_path: Path, monkeypatch):
    executable = tmp_path / "bin" / "whisper-cli.exe"
    executable.parent.mkdir()
    executable.write_bytes(b"placeholder")
    model = tmp_path / "models" / "ggml-small.bin"
    model.parent.mkdir()
    model.write_bytes(b"placeholder")
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"wav")
    config = Config(path=tmp_path / "config.toml")

    class FakeProcess:
        returncode = 0

        def __init__(self, command, **kwargs):
            self.command = command

        def communicate(self, timeout=None):
            output = Path(self.command[self.command.index("-of") + 1]).with_suffix(".txt")
            output.write_text("Transcribed text.\n", encoding="utf-8")
            return "", ""

        def poll(self):
            return self.returncode

    monkeypatch.setattr("stt_dictator.transcribers.subprocess.Popen", FakeProcess)
    result = WhisperCppTranscriber(config).transcribe(audio, threading.Event())
    assert result == "Transcribed text."
    assert not list(tmp_path.glob("*-transcript.txt"))


def test_whisper_cancellation_always_terminates_process(tmp_path: Path, monkeypatch):
    executable = tmp_path / "bin" / "whisper-cli.exe"
    executable.parent.mkdir()
    executable.write_bytes(b"placeholder")
    model = tmp_path / "models" / "ggml-small.bin"
    model.parent.mkdir()
    model.write_bytes(b"placeholder")
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"wav")
    config = Config(path=tmp_path / "config.toml")

    class HangingProcess:
        def __init__(self, command, **kwargs):
            self.returncode = None
            self.terminated = False

        def communicate(self, timeout=None):
            if self.terminated:
                return "", ""
            raise subprocess.TimeoutExpired("whisper-cli", timeout)

        def poll(self):
            return self.returncode

        def terminate(self):
            self.terminated = True
            self.returncode = 0

    process = HangingProcess([])
    monkeypatch.setattr("stt_dictator.transcribers.subprocess.Popen", lambda *args, **kwargs: process)
    cancelled = threading.Event()
    cancelled.set()
    with pytest.raises(OperationCancelled):
        WhisperCppTranscriber(config).transcribe(audio, cancelled)
    assert process.terminated
