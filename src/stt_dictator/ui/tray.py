"""System-tray menu and user notifications."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable

from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from ..audio import list_microphones
from ..config import Config, ConfigStore
from ..constants import APP_NAME
from ..errors import DictationError
from ..startup import StartupManager
from .icon import create_icon

log = logging.getLogger(__name__)


class TrayIcon(QSystemTrayIcon):
    def __init__(
        self,
        config: Config,
        store: ConfigStore,
        log_path,
        on_enabled: Callable[[bool], None],
        on_hands_free: Callable[[], None],
        on_settings: Callable[[], None],
        on_quit: Callable[[], None],
    ):
        super().__init__(create_icon())
        self.config = config
        self.store = store
        self.log_path = log_path
        self.startup = StartupManager()
        self.setToolTip(f"{APP_NAME} — {config.hotkey.key}")
        self.menu = QMenu()

        self.enabled_action = self.menu.addAction("Dictation enabled")
        self.enabled_action.setCheckable(True)
        self.enabled_action.setChecked(config.app.enabled)
        self.enabled_action.toggled.connect(on_enabled)

        self.hands_free_action = self.menu.addAction("Start hands-free session")
        self.hands_free_action.triggered.connect(on_hands_free)
        self.menu.addSeparator()

        microphone_menu = self.menu.addMenu("Microphone")
        microphone_menu.aboutToShow.connect(lambda: self._rebuild_microphones(microphone_menu))
        self._rebuild_microphones(microphone_menu)

        backend_menu = self.menu.addMenu("Transcription backend")
        backend_group = QActionGroup(self)
        backend_group.setExclusive(True)
        self.backend_actions = {}
        for value, label in (("local", "Local whisper.cpp (offline)"), ("groq", "Groq Whisper API"), ("openai", "OpenAI Whisper API")):
            action = backend_menu.addAction(label)
            action.setCheckable(True)
            action.setActionGroup(backend_group)
            action.setChecked(config.transcription.backend == value)
            action.triggered.connect(lambda checked=False, selected=value: self._set_backend(selected))
            self.backend_actions[value] = action
        self.menu.addSeparator()

        settings_dialog_action = self.menu.addAction("Settings…")
        settings_dialog_action.triggered.connect(on_settings)
        settings_action = self.menu.addAction("Open settings file")
        settings_action.triggered.connect(lambda: os.startfile(str(self.store.path)))  # type: ignore[attr-defined]
        logs_action = self.menu.addAction("Open log file")
        logs_action.triggered.connect(lambda: os.startfile(str(self.log_path)))  # type: ignore[attr-defined]
        self.startup_action = self.menu.addAction("Launch at Windows startup")
        self.startup_action.setCheckable(True)
        try:
            self.startup_action.setChecked(self.startup.is_enabled())
        except DictationError:
            log.exception("Cannot read startup state")
        self.startup_action.toggled.connect(self._set_startup)
        self.menu.addSeparator()
        quit_action = self.menu.addAction("Quit")
        quit_action.triggered.connect(on_quit)
        self.setContextMenu(self.menu)
        self.activated.connect(self._activated)

    def _activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.hands_free_action.trigger()

    def _rebuild_microphones(self, menu: QMenu) -> None:
        menu.clear()
        group = QActionGroup(self)
        group.setExclusive(True)
        default = menu.addAction("Windows default microphone")
        default.setCheckable(True)
        default.setActionGroup(group)
        default.setChecked(not self.config.audio.device)
        default.triggered.connect(lambda: self._set_microphone(""))
        try:
            microphones = list_microphones()
        except DictationError as exc:
            unavailable = menu.addAction(str(exc))
            unavailable.setEnabled(False)
            return
        for microphone in microphones:
            suffix = " (default)" if microphone.is_default else ""
            action = menu.addAction(f"{microphone.name}{suffix}")
            action.setCheckable(True)
            action.setActionGroup(group)
            action.setChecked(self.config.audio.device == str(microphone.index))
            action.triggered.connect(
                lambda checked=False, index=microphone.index: self._set_microphone(str(index))
            )

    def _set_microphone(self, selection: str) -> None:
        self.config.audio.device = selection
        self._save("Microphone updated.")

    def _set_backend(self, backend: str) -> None:
        self.config.transcription.backend = backend
        self._save(f"Transcription backend: {backend}")

    def _save(self, message: str) -> None:
        try:
            self.store.save(self.config)
        except DictationError as exc:
            self.notify(str(exc), error=True)

    def _set_startup(self, enabled: bool) -> None:
        try:
            self.startup.set_enabled(enabled)
        except DictationError as exc:
            self.startup_action.blockSignals(True)
            self.startup_action.setChecked(not enabled)
            self.startup_action.blockSignals(False)
            self.notify(str(exc), error=True)

    def apply_settings(self, config: Config) -> None:
        self.config = config
        self.setToolTip(f"{APP_NAME} — {config.hotkey.key}")
        self.enabled_action.blockSignals(True)
        self.enabled_action.setChecked(config.app.enabled)
        self.enabled_action.blockSignals(False)
        for backend, action in self.backend_actions.items():
            action.setChecked(backend == config.transcription.backend)

    def set_activity(self, activity: str, hands_free: bool = False) -> None:
        self.setIcon(create_icon(activity))
        self.hands_free_action.setText("Stop hands-free session" if hands_free else "Start hands-free session")

    def notify(self, message: str, error: bool = False) -> None:
        icon = QSystemTrayIcon.MessageIcon.Warning if error else QSystemTrayIcon.MessageIcon.Information
        self.showMessage(APP_NAME, message, icon, 6000)
