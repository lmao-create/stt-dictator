"""Mono 16 kHz PCM microphone capture with a non-blocking audio callback."""

from __future__ import annotations

import logging
import queue
import tempfile
import threading
import wave
from dataclasses import dataclass
from pathlib import Path

from .constants import CHANNELS, SAMPLE_RATE, SAMPLE_WIDTH
from .errors import AudioError

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Microphone:
    index: int
    name: str
    is_default: bool = False


def _sounddevice():
    try:
        import sounddevice as sd
    except (ImportError, OSError) as exc:
        raise AudioError(f"PortAudio/sounddevice is unavailable: {exc}") from exc
    return sd


def list_microphones() -> list[Microphone]:
    sd = _sounddevice()
    try:
        devices = sd.query_devices()
        default_index = sd.default.device[0]
    except Exception as exc:
        raise AudioError(f"Cannot enumerate microphones: {exc}") from exc
    result = []
    for index, device in enumerate(devices):
        if int(device.get("max_input_channels", 0)) > 0:
            result.append(
                Microphone(index=index, name=str(device["name"]), is_default=index == default_index)
            )
    return result


def resolve_microphone(selection: str) -> int | None:
    """Resolve a config selection; None means the current Windows default input."""
    selection = selection.strip()
    if not selection:
        return None
    microphones = list_microphones()
    if selection.lstrip("-").isdigit():
        index = int(selection)
        if any(item.index == index for item in microphones):
            return index
        raise AudioError(f"Microphone index {index} does not exist or has no input channels.")
    exact = [item for item in microphones if item.name.casefold() == selection.casefold()]
    if len(exact) == 1:
        return exact[0].index
    partial = [item for item in microphones if selection.casefold() in item.name.casefold()]
    if len(partial) == 1:
        return partial[0].index
    if len(partial) > 1:
        raise AudioError(
            f"Microphone name {selection!r} is ambiguous. Select the device from the tray menu."
        )
    raise AudioError(f"Microphone {selection!r} was not found. Select another device in the tray menu.")


class AudioRecorder:
    """Writes a standard Whisper-compatible WAV without third-party resampling."""

    def __init__(self, device: str = "", block_ms: int = 100):
        self._device_setting = device
        self._block_ms = block_ms
        self._stream = None
        self._writer_thread: threading.Thread | None = None
        self._queue: queue.Queue[bytes | None] = queue.Queue(maxsize=1000)
        self._path: Path | None = None
        self._frames = 0
        self._write_error: Exception | None = None
        self._dropped_blocks = 0
        self._lock = threading.Lock()
        self._stopping = False
        self._writer_signalled = False

    @property
    def path(self) -> Path | None:
        return self._path

    @property
    def duration_ms(self) -> int:
        return round(self._frames * 1000 / SAMPLE_RATE)

    def start(self) -> Path:
        with self._lock:
            if self._stream is not None or self._writer_thread is not None:
                raise AudioError("The microphone is already recording or finalizing a WAV file.")
            device = resolve_microphone(self._device_setting)
            try:
                handle = tempfile.NamedTemporaryFile(
                    prefix="stt-dictator-", suffix=".wav", delete=False
                )
                self._path = Path(handle.name)
                handle.close()
                self._frames = 0
                self._dropped_blocks = 0
                self._write_error = None
                self._stopping = False
                self._writer_signalled = False
                self._writer_thread = threading.Thread(
                    target=self._write_loop, name="wav-writer", daemon=True
                )
                self._writer_thread.start()
                sd = _sounddevice()
                self._stream = sd.RawInputStream(
                    samplerate=SAMPLE_RATE,
                    channels=CHANNELS,
                    dtype="int16",
                    blocksize=SAMPLE_RATE * self._block_ms // 1000,
                    device=device,
                    callback=self._audio_callback,
                )
                self._stream.start()
                return self._path
            except Exception as exc:
                self._abort_resources()
                if isinstance(exc, AudioError):
                    raise
                raise AudioError(
                    f"Cannot record mono 16 kHz audio from the selected microphone: {exc}. "
                    "Check Windows microphone privacy settings and the tray microphone selection."
                ) from exc

    def _audio_callback(self, indata, frames: int, time_info, status) -> None:
        if status:
            log.warning("Microphone stream status: %s", status)
        if self._stopping:
            return
        try:
            self._queue.put_nowait(bytes(indata))
        except queue.Full:
            self._dropped_blocks += 1

    def _write_loop(self) -> None:
        try:
            if self._path is None:
                return
            with wave.open(str(self._path), "wb") as output:
                output.setnchannels(CHANNELS)
                output.setsampwidth(SAMPLE_WIDTH)
                output.setframerate(SAMPLE_RATE)
                while True:
                    block = self._queue.get()
                    if block is None:
                        break
                    output.writeframesraw(block)
                    self._frames += len(block) // SAMPLE_WIDTH
        except Exception as exc:
            self._write_error = exc
            log.exception("Failed writing microphone audio")

    def _signal_writer(self) -> None:
        """Never block the UI thread, even if the writer died with a full queue."""
        if self._writer_signalled:
            return
        self._writer_signalled = True
        try:
            self._queue.put_nowait(None)
            return
        except queue.Full:
            pass
        try:
            # Capture has stopped. Dropping one stale block makes room for the sentinel.
            self._queue.get_nowait()
            self._dropped_blocks += 1
            self._queue.put_nowait(None)
        except (queue.Empty, queue.Full):
            # A dead writer needs no sentinel; a live writer will hit the join timeout
            # instead of leaving the UI thread stuck here.
            log.error("Cannot enqueue the WAV writer stop sentinel")

    def _join_writer(self, timeout: float = 5.0) -> None:
        thread = self._writer_thread
        if thread is None:
            return
        thread.join(timeout=timeout)
        if thread.is_alive():
            raise AudioError("The WAV writer did not stop; the recording was kept on disk.")
        self._writer_thread = None

    def stop(self) -> Path:
        with self._lock:
            stream = self._stream
            self._stream = None
            self._stopping = True
        stream_error: Exception | None = None
        if stream is not None:
            try:
                stream.stop()
            except Exception as exc:
                stream_error = exc
            try:
                stream.close()
            except Exception as exc:
                stream_error = stream_error or exc
        self._signal_writer()
        # Always finalize the writer before returning a WAV or propagating a stream error.
        self._join_writer()
        if self._write_error:
            raise AudioError(f"Cannot save microphone audio: {self._write_error}")
        if stream_error:
            raise AudioError(f"Cannot stop the microphone stream cleanly: {stream_error}")
        if self._path is None:
            raise AudioError("No recording is available.")
        if self._dropped_blocks:
            log.warning("Dropped %s audio blocks because the WAV writer fell behind", self._dropped_blocks)
        return self._path

    def discard(self) -> None:
        """Best-effort, non-throwing cleanup suitable for cancel and shutdown."""
        try:
            if self._stream is not None or self._writer_thread is not None:
                self.stop()
        except AudioError:
            log.exception("Error while finalizing a discarded recording")
        writer_alive = self._writer_thread is not None and self._writer_thread.is_alive()
        if not writer_alive:
            self._safe_unlink()
            self._path = None
            self._frames = 0

    def _safe_unlink(self) -> None:
        if self._writer_thread is not None and self._writer_thread.is_alive():
            return
        if self._path:
            try:
                self._path.unlink(missing_ok=True)
            except OSError:
                log.warning("Cannot delete temporary recording %s", self._path, exc_info=True)

    def _abort_resources(self) -> None:
        self._stopping = True
        stream = self._stream
        self._stream = None
        if stream is not None:
            try:
                stream.abort()
            except Exception:
                log.debug("Error aborting failed input stream", exc_info=True)
            try:
                stream.close()
            except Exception:
                log.debug("Error closing failed input stream", exc_info=True)
        self._signal_writer()
        try:
            self._join_writer(timeout=2)
        except AudioError:
            log.exception("WAV writer did not exit after microphone startup failed")
        self._safe_unlink()
        if self._writer_thread is None:
            self._path = None
