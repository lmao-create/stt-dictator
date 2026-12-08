"""Sequential transcription and optional cleanup for a cancellable worker."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

from .config import Config
from .errors import LLMError
from .llm import LLMCleaner
from .transcribers import create_transcriber


@dataclass(frozen=True)
class PipelineResult:
    raw_text: str
    final_text: str
    cleanup_warning: str = ""


class SpeechPipeline:
    def __init__(self, config: Config, cancel_event: threading.Event):
        self.config = config
        self.cancel_event = cancel_event

    def run(self, audio_path: Path) -> PipelineResult:
        raw = create_transcriber(self.config).transcribe(audio_path, self.cancel_event)
        if self.cancel_event.is_set():
            from .errors import OperationCancelled

            raise OperationCancelled("Dictation cancelled.")
        if not self.config.llm.enabled:
            return PipelineResult(raw_text=raw, final_text=raw)
        try:
            cleaned = LLMCleaner(self.config.llm).clean(raw, self.cancel_event)
            return PipelineResult(raw_text=raw, final_text=cleaned)
        except LLMError as exc:
            # Dictation remains useful during an LLM outage: preserve and insert Whisper's text.
            return PipelineResult(raw_text=raw, final_text=raw, cleanup_warning=str(exc))
