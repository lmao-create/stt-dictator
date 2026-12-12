"""Application composition and Windows process lifetime."""

from __future__ import annotations

import argparse
import copy
import ctypes
import logging
import sys
from pathlib import Path

from dotenv import load_dotenv
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from .clipboard import TextInserter
from .config import ConfigStore, default_config_path
from .constants import APP_NAME
from .controller import DictationController
from .errors import DictationError
from .hotkey import HotkeyTracker, WindowsKeyboardHook, parse_hotkey
from .logging_config import configure_logging
from .ui.icon import create_icon
from .ui.pill import StatusPill
from .ui.settings import SettingsDialog
from .ui.tray import TrayIcon

log = logging.getLogger(__name__)


class KeyEventBridge(QObject):
    received = Signal(object)


class SingleInstance:
    def __init__(self):
        self.handle = None

    def acquire(self) -> bool:
        if not hasattr(ctypes, "WinDLL"):
            return True
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        self.handle = kernel32.CreateMutexW(None, False, r"Local\STTDictator-7F38B6C2")
        if not self.handle:
            raise DictationError(f"Cannot create the application mutex (error {ctypes.get_last_error()}).")
        return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS

    def release(self) -> None:
        if self.handle:
            ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(self.handle))
            self.handle = None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--config", type=Path, help="Path to config.toml")
    parser.add_argument("--minimized", action="store_true", help="Start in the tray (the default)")
    parser.add_argument("--validate-config", action="store_true", help="Validate settings and exit")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config_path = (args.config or default_config_path()).expanduser().resolve()
    log_path = configure_logging(config_path.parent / "logs")
    try:
        store = ConfigStore(config_path)
        config = store.load()
        if args.validate_config:
            print(f"Configuration is valid: {config_path}")
            return 0
        load_dotenv(config.base_dir / ".env", override=False)

        instance = SingleInstance()
        if not instance.acquire():
            # A console message is useful for python.exe; pythonw.exe simply exits quietly.
            print(f"{APP_NAME} is already running.")
            return 0

        app = QApplication(sys.argv[:1])
        app.setApplicationName(APP_NAME)
        app.setOrganizationName(APP_NAME)
        app.setWindowIcon(create_icon())
        app.setQuitOnLastWindowClosed(False)
        if not QSystemTrayIcon.isSystemTrayAvailable():
            raise DictationError("Windows did not provide a system tray. The app cannot start.")

        pill = StatusPill(config.ui)
        inserter = TextInserter(
            config.clipboard.restore_previous,
            config.clipboard.restore_delay_ms,
            config.clipboard.paste_delay_ms,
        )
        def apply_settings(updated) -> None:
            updated.path = store.path
            updated.validate()
            store.save(updated)
            for section in ("app", "hotkey", "audio", "transcription", "llm", "clipboard", "ui"):
                setattr(config, section, copy.deepcopy(getattr(updated, section)))
            keyboard.update_hotkey(parse_hotkey(config.hotkey.key))
            controller.apply_settings(config)
            tray.apply_settings(config)

        def open_settings() -> None:
            controller.set_input_suspended(True)
            dialog = SettingsDialog(config, apply_settings)
            dialog.setWindowIcon(create_icon())
            try:
                dialog.exec()
            finally:
                controller.set_input_suspended(False)

        controller: DictationController
        tray = TrayIcon(
            config,
            store,
            log_path,
            on_enabled=lambda enabled: controller.set_enabled(enabled),
            on_hands_free=lambda: controller.toggle_hands_free(),
            on_settings=open_settings,
            on_quit=app.quit,
        )
        controller = DictationController(config, store, pill, tray, inserter)
        bridge = KeyEventBridge()
        bridge.received.connect(controller.handle_key_event)
        keyboard = WindowsKeyboardHook(HotkeyTracker(parse_hotkey(config.hotkey.key)), bridge.received.emit)
        keyboard.start()
        tray.show()
        tray.notify(f"Ready. Hold {config.hotkey.key}; double-tap for hands-free. Press Ctrl to cancel.")

        def shutdown() -> None:
            keyboard.stop()
            controller.shutdown()
            tray.hide()
            instance.release()

        app.aboutToQuit.connect(shutdown)
        return app.exec()
    except DictationError as exc:
        log.critical("Startup failed: %s", exc)
        if QApplication.instance():
            QMessageBox.critical(None, APP_NAME, str(exc))
        else:
            print(f"{APP_NAME}: {exc}", file=sys.stderr)
        return 1
    except Exception:
        log.exception("Fatal startup error")
        if QApplication.instance():
            QMessageBox.critical(None, APP_NAME, "An unexpected startup error occurred. See the log file.")
        raise
