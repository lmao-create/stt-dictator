"""Offline whisper.cpp and OpenAI-compatible cloud transcription backends."""

from __future__ import annotations

import logging
import os
import subprocess
import threading
from abc import ABC, abstractmethod
from pathlib import Path

import httpx

from .config import Config
from .errors import OperationCancelled, TranscriptionError

log = logging.getLogger(__name__)


def _check_cancelled(cancel_event: threading.Event) -> None:
    if cancel_event.is_set():
        raise OperationCancelled("Dictation cancelled.")


class Transcriber(ABC):
    @abstractmethod
    def transcribe(self, audio_path: Path, cancel_event: threading.Event) -> str:
        raise NotImplementedError


class WhisperCppTranscriber(Transcriber):
    def __init__(self, config: Config):
        self.executable = config.resolve_path(config.transcription.executable)
        self.model = config.whisper_model_path
        self.language = config.transcription.language.strip()
        self.threads = config.transcription.threads

    def transcribe(self, audio_path: Path, cancel_event: threading.Event) -> str:
        if not self.executable.is_file():
            raise TranscriptionError(
                f"whisper.cpp executable not found: {self.executable}. See the README installation section."
            )
        if not self.model.is_file():
            raise TranscriptionError(
                f"Whisper model not found: {self.model}. Download the configured small/medium ggml model."
            )
        output_base = audio_path.with_name(audio_path.stem + "-transcript")
        output_txt = output_base.with_suffix(".txt")
        output_txt.unlink(missing_ok=True)
        command = [
            str(self.executable),
            "-m", str(self.model),
            "-f", str(audio_path),
            "-t", str(self.threads),
            "-nt",
            "-otxt",
            "-of", str(output_base),
        ]
        if self.language:
            command.extend(["-l", self.language])
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
            )
        except OSError as exc:
            raise TranscriptionError(f"Cannot start whisper.cpp: {exc}") from exc

        try:
            stdout = ""
            stderr = ""
            while True:
                try:
                    stdout, stderr = process.communicate(timeout=0.2)
                    break
                except subprocess.TimeoutExpired:
                    if cancel_event.is_set():
                        raise OperationCancelled("Dictation cancelled.") from None
            if cancel_event.is_set():
                raise OperationCancelled("Dictation cancelled.")
            if process.returncode != 0:
                detail = (stderr or stdout).strip().splitlines()
                message = detail[-1] if detail else f"exit code {process.returncode}"
                raise TranscriptionError(f"whisper.cpp failed: {message}")
            try:
                text = output_txt.read_text(encoding="utf-8-sig").strip()
            except OSError as exc:
                raise TranscriptionError(f"whisper.cpp did not produce a transcript: {exc}") from exc
            if not text:
                raise TranscriptionError(
                    "Whisper returned an empty transcript. Try speaking longer or closer to the microphone."
                )
            return text
        finally:
            # No exit path may orphan whisper-cli.exe, including cancellation and read errors.
            if process.poll() is None:
                process.terminate()
                try:
                    process.communicate(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()
            try:
                output_txt.unlink(missing_ok=True)
            except OSError:
                log.warning("Cannot delete whisper.cpp output %s", output_txt, exc_info=True)


class CloudWhisperTranscriber(Transcriber):
    def __init__(self, config: Config):
        backend = config.transcription.backend
        if backend == "groq":
            self.endpoint = "https://api.groq.com/openai/v1/audio/transcriptions"
            self.model = config.transcription.groq_model
            env_name = "GROQ_API_KEY"
        elif backend == "openai":
            self.endpoint = "https://api.openai.com/v1/audio/transcriptions"
            self.model = config.transcription.openai_model
            env_name = "OPENAI_API_KEY"
        else:
            raise TranscriptionError(f"Unsupported cloud backend: {backend}")
        self.api_key = os.environ.get(env_name, "").strip()
        self.env_name = env_name
        self.language = config.transcription.language.strip()
        self.timeout = config.transcription.request_timeout_seconds

    def transcribe(self, audio_path: Path, cancel_event: threading.Event) -> str:
        _check_cancelled(cancel_event)
        if not self.api_key:
            raise TranscriptionError(f"{self.env_name} is missing. Add it to .env and restart the app.")
        data = {"model": self.model, "response_format": "json"}
        if self.language:
            data["language"] = self.language
        try:
            with audio_path.open("rb") as audio:
                with httpx.Client(timeout=self.timeout) as client:
                    response = client.post(
                        self.endpoint,
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        data=data,
                        files={"file": (audio_path.name, audio, "audio/wav")},
                    )
            _check_cancelled(cancel_event)
            if response.status_code in {401, 403}:
                raise TranscriptionError(f"{self.env_name} was rejected. Check the key in .env.")
            if response.status_code == 429:
                raise TranscriptionError("The transcription provider rate limit was reached. Try again shortly.")
            response.raise_for_status()
            payload = response.json()
            text = payload.get("text", "").strip()
            if not text:
                raise TranscriptionError("The transcription provider returned an empty transcript.")
            return text
        except (OperationCancelled, TranscriptionError):
            raise
        except httpx.TimeoutException as exc:
            raise TranscriptionError("The transcription request timed out. Check your network and try again.") from exc
        except httpx.HTTPError as exc:
            raise TranscriptionError(f"Cannot reach the transcription provider: {exc}") from exc
        except (OSError, ValueError) as exc:
            raise TranscriptionError(f"Invalid transcription response or audio file: {exc}") from exc


def create_transcriber(config: Config) -> Transcriber:
    if config.transcription.backend == "local":
        return WhisperCppTranscriber(config)
    return CloudWhisperTranscriber(config)
