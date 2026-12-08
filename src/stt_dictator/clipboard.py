"""Retrying Windows clipboard access, snapshots, and delayed restoration."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, QTimer

from .errors import ClipboardError
from .input import send_paste

log = logging.getLogger(__name__)


@dataclass
class ClipboardSnapshot:
    items: list[tuple[int, object]]


class WindowsClipboard:
    @staticmethod
    def _module():
        try:
            import win32clipboard
        except ImportError as exc:
            raise ClipboardError("pywin32 is required for Windows clipboard access.") from exc
        return win32clipboard

    @staticmethod
    def _open(win32clipboard) -> None:
        last_error = None
        for _ in range(12):
            try:
                win32clipboard.OpenClipboard(None)
                return
            except Exception as exc:
                last_error = exc
                time.sleep(0.05)
        raise ClipboardError(f"The clipboard is busy or inaccessible: {last_error}")

    def snapshot(self) -> ClipboardSnapshot:
        clipboard = self._module()
        self._open(clipboard)
        items: list[tuple[int, object]] = []
        try:
            fmt = 0
            while True:
                try:
                    fmt = clipboard.EnumClipboardFormats(fmt)
                except Exception:
                    break
                if not fmt:
                    break
                try:
                    items.append((fmt, clipboard.GetClipboardData(fmt)))
                except Exception as exc:
                    # Owner-delayed/private formats may not be renderable. Preserve every
                    # format Windows exposes and do not make dictation fail because of one.
                    log.debug("Cannot snapshot clipboard format %s: %s", fmt, exc)
        finally:
            clipboard.CloseClipboard()
        return ClipboardSnapshot(items)

    def set_text(self, text: str) -> None:
        clipboard = self._module()
        self._open(clipboard)
        try:
            clipboard.EmptyClipboard()
            clipboard.SetClipboardData(clipboard.CF_UNICODETEXT, text)
        except Exception as exc:
            raise ClipboardError(f"Cannot put the transcript on the clipboard: {exc}") from exc
        finally:
            clipboard.CloseClipboard()

    def restore(self, snapshot: ClipboardSnapshot) -> None:
        clipboard = self._module()
        self._open(clipboard)
        failures = []
        try:
            clipboard.EmptyClipboard()
            for fmt, data in snapshot.items:
                try:
                    clipboard.SetClipboardData(fmt, data)
                except Exception as exc:
                    failures.append(fmt)
                    log.debug("Cannot restore clipboard format %s: %s", fmt, exc)
        except Exception as exc:
            raise ClipboardError(f"Cannot restore the previous clipboard: {exc}") from exc
        finally:
            clipboard.CloseClipboard()
        if failures:
            log.warning("Some private clipboard formats could not be restored: %s", failures)


class TextInserter(QObject):
    def __init__(self, restore_previous: bool, restore_delay_ms: int, paste_delay_ms: int):
        super().__init__()
        self.restore_previous = restore_previous
        self.restore_delay_ms = restore_delay_ms
        self.paste_delay_ms = paste_delay_ms
        self.clipboard = WindowsClipboard()
        self._restore_timer = QTimer(self)
        self._restore_timer.setSingleShot(True)
        self._restore_timer.timeout.connect(self._restore_now)
        self._snapshot: ClipboardSnapshot | None = None

    def update_settings(self, restore_previous: bool, restore_delay_ms: int, paste_delay_ms: int) -> None:
        self.restore_previous = restore_previous
        self.restore_delay_ms = restore_delay_ms
        self.paste_delay_ms = paste_delay_ms

    def insert(self, text: str) -> None:
        # Complete an older pending restore before taking a new snapshot, avoiding
        # a stale timer overwriting a newer dictation result.
        if self._restore_timer.isActive():
            self._restore_timer.stop()
            self._restore_now()
        snapshot = self.clipboard.snapshot() if self.restore_previous else None
        self.clipboard.set_text(text)
        if self.paste_delay_ms:
            time.sleep(self.paste_delay_ms / 1000)
        send_paste()
        if snapshot is not None:
            self._snapshot = snapshot
            self._restore_timer.start(self.restore_delay_ms)

    def _restore_now(self) -> None:
        if self._snapshot is None:
            return
        snapshot, self._snapshot = self._snapshot, None
        try:
            self.clipboard.restore(snapshot)
        except ClipboardError:
            log.exception("Failed to restore previous clipboard contents")
