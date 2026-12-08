import threading
from pathlib import Path

from stt_dictator.config import Config
from stt_dictator.controller import PipelineWorker
from stt_dictator.pipeline import PipelineResult


def test_worker_finishes_even_when_audio_deletion_fails(monkeypatch, tmp_path: Path):
    class LockedAudio:
        def unlink(self, missing_ok=False):
            raise PermissionError("locked by antivirus")

    monkeypatch.setattr(
        "stt_dictator.controller.SpeechPipeline.run",
        lambda self, path: PipelineResult("raw", "raw"),
    )
    worker = PipelineWorker(
        7, Config(path=tmp_path / "config.toml"), LockedAudio(), threading.Event()
    )
    finished = []
    worker.finished.connect(finished.append)
    worker.run()
    assert finished == [7]
