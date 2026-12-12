"""Dictation state machine: hold, double-tap hands-free, timeout, and cancellation."""

from __future__ import annotations

import copy
import logging
import threading
import time
from enum import Enum, auto
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from .audio import AudioRecorder
from .config import Config, ConfigStore
from .errors import AudioError, DictationError, OperationCancelled
from .hotkey import KeyEvent, parse_hotkey
from .pipeline import PipelineResult, SpeechPipeline

log = logging.getLogger(__name__)


class State(Enum):
    IDLE = auto()
    RECORDING = auto()
    PROCESSING = auto()


class Mode(Enum):
    NONE = auto()
    HOLD = auto()
    HANDS_FREE = auto()


class PipelineWorker(QObject):
    completed = Signal(int, object)
    failed = Signal(int, str)
    finished = Signal(int)

    def __init__(self, operation_id: int, config: Config, audio_path: Path, cancel_event: threading.Event):
        super().__init__()
        self.operation_id = operation_id
        self.config = config
        self.audio_path = audio_path
        self.cancel_event = cancel_event

    def run(self) -> None:
        try:
            result = SpeechPipeline(self.config, self.cancel_event).run(self.audio_path)
            self.completed.emit(self.operation_id, result)
        except OperationCancelled:
            pass
        except DictationError as exc:
            self.failed.emit(self.operation_id, str(exc))
        except Exception:
            log.exception("Unexpected dictation pipeline failure")
            self.failed.emit(self.operation_id, "Unexpected transcription failure. See the log file for details.")
        finally:
            try:
                self.audio_path.unlink(missing_ok=True)
            except OSError:
                log.warning("Cannot delete temporary audio %s", self.audio_path, exc_info=True)
            finally:
                self.finished.emit(self.operation_id)


class DictationController(QObject):
    def __init__(self, config: Config, store: ConfigStore, pill, tray, inserter):
        super().__init__()
        self.config = config
        self.store = store
        self.pill = pill
        self.tray = tray
        self.inserter = inserter
        self.enabled = config.app.enabled
        self.state = State.IDLE
        self.mode = Mode.NONE
        self.hotkey_spec = parse_hotkey(config.hotkey.key)
        self._recorder: AudioRecorder | None = None
        self._operation_id = 0
        self._cancel_event: threading.Event | None = None
        self._workers: dict[int, PipelineWorker] = {}
        self._worker_threads: dict[int, threading.Thread] = {}
        self._shutting_down = False
        self._input_suspended = False

        self._chord_cancel_timer = QTimer(self)
        self._chord_cancel_timer.setSingleShot(True)
        self._chord_cancel_timer.timeout.connect(self._deferred_chord_cancel)
        self._release_timer = QTimer(self)
        self._release_timer.setSingleShot(True)
        self._release_timer.timeout.connect(self._release_grace_elapsed)
        self._hands_free_timer = QTimer(self)
        self._hands_free_timer.setSingleShot(True)
        self._hands_free_timer.timeout.connect(self._hands_free_timed_out)
        self._transient_timer = QTimer(self)
        self._transient_timer.setSingleShot(True)
        self._transient_timer.timeout.connect(self._transient_elapsed)
        self._update_tray()
        self.pill.show_idle()

    def handle_key_event(self, event: KeyEvent) -> None:
        if self._shutting_down or self._input_suspended:
            return
        # Injected Ctrl+V is filtered by the native hook, so this only observes physical input.
        if not self.enabled:
            return
        if event.hotkey == "down":
            self._chord_cancel_timer.stop()
            self._hotkey_down(event)
            return
        if event.cancel and self.state != State.IDLE:
            if self.hotkey_spec.matches_modifier(event.key):
                # A full Ctrl-containing chord starts with Ctrl. Give the remaining
                # chord keys a brief window before treating it as standalone Ctrl.
                self._chord_cancel_timer.start(min(150, self.config.hotkey.double_tap_ms))
            else:
                self.cancel()
            return
        if self._chord_cancel_timer.isActive() and event.is_down:
            if not self.hotkey_spec.matches_modifier(event.key):
                # Ctrl+C/V/Z and incomplete chords cancel without swallowing the input.
                self.cancel()
            return
        if event.hotkey == "up":
            self._hotkey_up()

    def _hotkey_down(self, event: KeyEvent) -> None:
        if self.state == State.IDLE:
            self._begin_recording(Mode.HOLD)
            return
        if self.state == State.PROCESSING:
            # A completed Ctrl-containing hotkey is also a Ctrl cancellation gesture.
            if self.hotkey_spec.uses_ctrl:
                self.cancel()
            return
        if self.mode == Mode.HANDS_FREE:
            self._finish_recording()
        elif self.mode == Mode.HOLD and self._release_timer.isActive():
            # The first release started a short grace window instead of transcribing.
            # A second press within that window converts the same recording to hands-free.
            self._release_timer.stop()
            self.mode = Mode.HANDS_FREE
            self._hands_free_timer.start(self.config.app.hands_free_timeout_seconds * 1000)
            self.pill.show_status("Recording — hands-free", "handsfree")
            self._update_tray()

    def _hotkey_up(self) -> None:
        if self.state == State.RECORDING and self.mode == Mode.HOLD:
            self._release_timer.start(self.config.hotkey.double_tap_ms)

    def _deferred_chord_cancel(self) -> None:
        if self.state != State.IDLE:
            self.cancel()

    def _begin_recording(self, mode: Mode) -> None:
        self._chord_cancel_timer.stop()
        self._transient_timer.stop()
        self._release_timer.stop()
        self._hands_free_timer.stop()
        self._operation_id += 1
        self._cancel_event = threading.Event()
        recorder = AudioRecorder(self.config.audio.device, self.config.audio.block_ms)
        self._recorder = recorder
        try:
            recorder.start()
        except AudioError as exc:
            recorder.discard()
            self._recorder = None
            self._reset_idle()
            self._show_error(str(exc))
            return
        self.mode = mode
        self.state = State.RECORDING
        if mode == Mode.HANDS_FREE:
            self._hands_free_timer.start(self.config.app.hands_free_timeout_seconds * 1000)
            self.pill.show_status("Recording — hands-free", "handsfree")
        else:
            self.pill.show_status("Recording — hold", "recording")
        self._update_tray()

    def _release_grace_elapsed(self) -> None:
        if self.state == State.RECORDING and self.mode == Mode.HOLD:
            self._finish_recording()

    def _hands_free_timed_out(self) -> None:
        if self.state == State.RECORDING and self.mode == Mode.HANDS_FREE:
            self.tray.notify("Hands-free dictation reached its time limit; transcribing now.")
            self._finish_recording()

    def toggle_hands_free(self) -> None:
        if not self.enabled or self._shutting_down:
            return
        if self.state == State.IDLE:
            self._begin_recording(Mode.HANDS_FREE)
        elif self.state == State.RECORDING:
            if self.mode == Mode.HOLD:
                self._release_timer.stop()
                self.mode = Mode.HANDS_FREE
                self._hands_free_timer.start(self.config.app.hands_free_timeout_seconds * 1000)
                self.pill.show_status("Recording — hands-free", "handsfree")
                self._update_tray()
            else:
                self._finish_recording()

    def _finish_recording(self) -> None:
        if self.state != State.RECORDING or self._recorder is None:
            return
        self._release_timer.stop()
        self._hands_free_timer.stop()
        recorder = self._recorder
        self._recorder = None
        try:
            audio_path = recorder.stop()
        except AudioError as exc:
            recorder.discard()
            self._reset_idle()
            self._show_error(str(exc))
            return
        if recorder.duration_ms < self.config.app.min_recording_ms:
            audio_path.unlink(missing_ok=True)
            self._reset_idle()
            self._show_transient("Recording too short", "idle")
            return

        operation_id = self._operation_id
        cancel_event = self._cancel_event or threading.Event()
        worker = PipelineWorker(operation_id, copy.deepcopy(self.config), audio_path, cancel_event)
        self._workers[operation_id] = worker
        worker.completed.connect(self._pipeline_completed)
        worker.failed.connect(self._pipeline_failed)
        worker.finished.connect(self._pipeline_finished)
        self.state = State.PROCESSING
        self.mode = Mode.NONE
        self.pill.show_status("Transcribing", "processing")
        self._update_tray()
        # Results are ignored after cancellation. Shutdown retains and briefly joins
        # workers so local whisper.cpp can terminate and remove its temporary files.
        thread = threading.Thread(
            target=worker.run, name=f"dictation-{operation_id}", daemon=True
        )
        self._worker_threads[operation_id] = thread
        thread.start()

    def _pipeline_completed(self, operation_id: int, result: PipelineResult) -> None:
        if not self._is_current(operation_id):
            return
        try:
            self.inserter.update_settings(
                self.config.clipboard.restore_previous,
                self.config.clipboard.restore_delay_ms,
                self.config.clipboard.paste_delay_ms,
            )
            self.inserter.insert(result.final_text)
        except DictationError as exc:
            self._reset_idle()
            self._show_error(str(exc))
            return
        self._reset_idle()
        self._show_transient("Inserted", "success")
        if result.cleanup_warning:
            self.tray.notify(
                f"LLM cleanup failed; the raw Whisper transcript was inserted. {result.cleanup_warning}",
                error=True,
            )

    def _pipeline_failed(self, operation_id: int, message: str) -> None:
        if not self._is_current(operation_id):
            return
        self._reset_idle()
        self._show_error(message)

    def _pipeline_finished(self, operation_id: int) -> None:
        self._workers.pop(operation_id, None)
        self._worker_threads.pop(operation_id, None)

    def cancel(self) -> None:
        self._chord_cancel_timer.stop()
        if self.state == State.IDLE:
            return
        self._release_timer.stop()
        self._hands_free_timer.stop()
        self._operation_id += 1  # invalidate any worker result already queued to the UI thread
        if self._cancel_event:
            self._cancel_event.set()
        if self._recorder:
            self._recorder.discard()
            self._recorder = None
        self._reset_idle()
        self._show_transient("Cancelled", "idle")

    def set_input_suspended(self, suspended: bool) -> None:
        self._input_suspended = suspended
        if suspended:
            self.cancel()

    def apply_settings(self, config: Config) -> None:
        self.config = config
        self.hotkey_spec = parse_hotkey(config.hotkey.key)
        self.enabled = config.app.enabled
        self.pill.apply_settings(config.ui)
        self.inserter.update_settings(
            config.clipboard.restore_previous,
            config.clipboard.restore_delay_ms,
            config.clipboard.paste_delay_ms,
        )
        logging.getLogger().setLevel(getattr(logging, config.app.log_level.upper(), logging.INFO))

    def set_enabled(self, enabled: bool) -> None:
        if self.enabled == enabled:
            return
        if not enabled:
            self.cancel()
        self.enabled = enabled
        self.config.app.enabled = enabled
        try:
            self.store.save(self.config)
        except DictationError as exc:
            self.tray.notify(str(exc), error=True)
        if self.tray.enabled_action.isChecked() != enabled:
            self.tray.enabled_action.blockSignals(True)
            self.tray.enabled_action.setChecked(enabled)
            self.tray.enabled_action.blockSignals(False)
        self._reset_idle()

    def _is_current(self, operation_id: int) -> bool:
        return (
            not self._shutting_down
            and operation_id == self._operation_id
            and self.state == State.PROCESSING
            and not (self._cancel_event and self._cancel_event.is_set())
        )

    def _reset_idle(self) -> None:
        self.state = State.IDLE
        self.mode = Mode.NONE
        self._cancel_event = None
        self._update_tray()

    def _update_tray(self) -> None:
        activity = "idle"
        if self.state == State.RECORDING:
            activity = "recording"
        elif self.state == State.PROCESSING:
            activity = "processing"
        self.tray.set_activity(activity, self.state == State.RECORDING and self.mode == Mode.HANDS_FREE)

    def _show_transient(self, text: str, kind: str) -> None:
        self.pill.show_status(text, kind)
        self._transient_timer.start(1100)

    def _transient_elapsed(self) -> None:
        if self.state == State.IDLE:
            self.pill.show_idle()

    def _show_error(self, message: str) -> None:
        log.error("%s", message)
        self._show_transient("Error — see notification", "error")
        self.tray.notify(message, error=True)

    def shutdown(self) -> None:
        self._shutting_down = True
        self._chord_cancel_timer.stop()
        self._release_timer.stop()
        self._hands_free_timer.stop()
        self._transient_timer.stop()
        if self._cancel_event:
            self._cancel_event.set()
        for worker in self._workers.values():
            worker.cancel_event.set()
        if self._recorder:
            self._recorder.discard()
            self._recorder = None
        deadline = time.monotonic() + 3.0
        for thread in list(self._worker_threads.values()):
            thread.join(timeout=max(0.0, deadline - time.monotonic()))
            if thread.is_alive():
                log.warning("A dictation worker did not stop before application exit")
        self._workers.clear()
        self._worker_threads.clear()
