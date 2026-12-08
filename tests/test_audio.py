import threading
import time
import wave
from pathlib import Path

from stt_dictator.audio import AudioRecorder
from stt_dictator.constants import SAMPLE_RATE


class FakeStream:
    def __init__(self, callback, **kwargs):
        self.callback = callback
        self.kwargs = kwargs

    def start(self):
        self.callback(b"\x01\x00" * 1600, 1600, None, None)

    def stop(self):
        pass

    def close(self):
        pass

    def abort(self):
        pass


class FakeSounddevice:
    RawInputStream = FakeStream


def test_recorder_writes_mono_16khz_pcm(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("stt_dictator.audio._sounddevice", lambda: FakeSounddevice())
    import stt_dictator.audio as audio_module

    monkeypatch.setattr(
        audio_module.tempfile,
        "NamedTemporaryFile",
        lambda **kwargs: _temp_file(tmp_path / "recording.wav"),
    )
    recorder = AudioRecorder()
    path = recorder.start()
    assert recorder.stop() == path
    assert recorder.duration_ms == 100
    with wave.open(str(path), "rb") as recorded:
        assert recorded.getnchannels() == 1
        assert recorded.getsampwidth() == 2
        assert recorded.getframerate() == SAMPLE_RATE
        assert recorded.getnframes() == 1600


class _temp_file:
    def __init__(self, path):
        self.name = str(path)

    def close(self):
        Path(self.name).touch()


def test_dead_writer_and_full_queue_never_block_discard(tmp_path: Path):
    recorder = AudioRecorder()
    path = tmp_path / "recording.wav"
    path.write_bytes(b"wav")
    recorder._path = path
    recorder._write_error = OSError("disk full")
    for _ in range(recorder._queue.maxsize):
        recorder._queue.put_nowait(b"audio")
    writer = threading.Thread(target=lambda: None)
    writer.start()
    writer.join()
    recorder._writer_thread = writer

    started = time.monotonic()
    recorder.discard()
    assert time.monotonic() - started < 1
    assert not path.exists()
    assert recorder._writer_thread is None


def test_stream_stop_error_still_closes_and_finalizes(monkeypatch, tmp_path: Path):
    class StopErrorStream(FakeStream):
        closed = False

        def stop(self):
            raise OSError("driver stop failed")

        def close(self):
            self.closed = True

    class StopErrorSounddevice:
        last_stream = None
        RawInputStream = StopErrorStream

    monkeypatch.setattr("stt_dictator.audio._sounddevice", lambda: StopErrorSounddevice())
    import stt_dictator.audio as audio_module

    monkeypatch.setattr(
        audio_module.tempfile,
        "NamedTemporaryFile",
        lambda **kwargs: _temp_file(tmp_path / "recording.wav"),
    )
    recorder = AudioRecorder()
    path = recorder.start()
    stream = recorder._stream
    try:
        recorder.stop()
    except Exception as exc:
        assert "driver stop failed" in str(exc)
    else:
        raise AssertionError("stop() should report the driver error")
    assert stream.closed
    assert recorder._writer_thread is None
    recorder.discard()
    assert not path.exists()
