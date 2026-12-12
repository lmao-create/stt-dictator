"""Native settings editor for all user-facing TOML options."""

from __future__ import annotations

import copy
from collections.abc import Callable

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..audio import list_microphones
from ..config import Config
from ..errors import DictationError


class SettingsDialog(QDialog):
    """Edit a deep copy; only a validated Apply/Save changes the running app."""

    def __init__(self, config: Config, on_apply: Callable[[Config], None], parent=None):
        super().__init__(parent)
        self._original = copy.deepcopy(config)
        self._on_apply = on_apply
        self.setWindowTitle("STT Dictator — Settings")
        self.setModal(True)
        self.resize(680, 650)
        self.setMinimumSize(560, 480)

        outer = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._general_tab(), "General")
        tabs.addTab(self._transcription_tab(), "Transcription")
        tabs.addTab(self._llm_tab(), "LLM cleanup")
        tabs.addTab(self._insertion_tab(), "Insertion && overlay")
        outer.addWidget(tabs, 1)

        self.status = QLabel("Changes apply immediately. API keys remain in .env.")
        self.status.setStyleSheet("color: #64748b;")
        outer.addWidget(self.status)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Apply
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save_and_close)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(self._apply)
        outer.addWidget(buttons)

    def _general_tab(self) -> QScrollArea:
        config = self._original
        body = QWidget()
        form = QFormLayout(body)
        form.addRow(QLabel("Dictation"))
        self.enabled = QCheckBox("Enable global hotkeys")
        self.enabled.setChecked(config.app.enabled)
        form.addRow("", self.enabled)

        self.hotkey = QComboBox()
        self.hotkey.setEditable(True)
        self.hotkey.addItems(["right_ctrl", "caps_lock", "f9", "ctrl+alt+space"])
        self.hotkey.setCurrentText(config.hotkey.key)
        self.hotkey.setToolTip("Examples: right_ctrl, caps_lock, f9, ctrl+alt+space")
        form.addRow("Global hotkey", self.hotkey)

        self.double_tap_ms = self._spin(100, 1000, config.hotkey.double_tap_ms, " ms")
        form.addRow("Double-tap interval", self.double_tap_ms)
        self.hands_free_timeout = self._spin(5, 3600, config.app.hands_free_timeout_seconds, " seconds")
        form.addRow("Hands-free timeout", self.hands_free_timeout)
        self.min_recording_ms = self._spin(0, 10_000, config.app.min_recording_ms, " ms")
        form.addRow("Minimum recording", self.min_recording_ms)
        self.log_level = QComboBox()
        self.log_level.addItems(["DEBUG", "INFO", "WARNING", "ERROR"])
        self.log_level.setCurrentText(config.app.log_level.upper())
        form.addRow("Log level", self.log_level)

        form.addRow(QLabel("Microphone"))
        microphone_row = QHBoxLayout()
        self.microphone = QComboBox()
        self.microphone.setMinimumContentsLength(24)
        self.microphone.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        microphone_row.addWidget(self.microphone, 1)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self._load_microphones)
        microphone_row.addWidget(refresh)
        form.addRow("Input device", microphone_row)
        self._load_microphones()
        return self._scroll(body)

    def _transcription_tab(self) -> QScrollArea:
        config = self._original.transcription
        body = QWidget()
        form = QFormLayout(body)
        self.backend = QComboBox()
        for label, value in (
            ("Local whisper.cpp (offline)", "local"),
            ("Groq Whisper API", "groq"),
            ("OpenAI Whisper API", "openai"),
        ):
            self.backend.addItem(label, value)
        self.backend.setCurrentIndex(self.backend.findData(config.backend))
        form.addRow("Backend", self.backend)
        self.model_size = QComboBox()
        self.model_size.addItems(["small", "medium"])
        self.model_size.setCurrentText(config.model_size)
        form.addRow("Local model size", self.model_size)
        self.language = QLineEdit(config.language)
        self.language.setPlaceholderText("en (empty = auto-detect)")
        form.addRow("Language", self.language)
        self.executable, executable_row = self._path_editor(
            config.executable, "Choose whisper-cli.exe", "Executables (*.exe);;All files (*)"
        )
        form.addRow("whisper.cpp executable", executable_row)
        self.model_path, model_row = self._path_editor(
            config.model_path,
            "Choose a GGML Whisper model",
            "GGML models (*.bin);;All files (*)",
            empty_note="Empty = models/ggml-<size>.bin",
        )
        form.addRow("Custom model path", model_row)
        self.threads = self._spin(1, 64, config.threads)
        form.addRow("CPU threads", self.threads)
        self.transcription_timeout = self._spin(5, 600, config.request_timeout_seconds, " seconds")
        form.addRow("Cloud request timeout", self.transcription_timeout)
        self.groq_model = QLineEdit(config.groq_model)
        form.addRow("Groq Whisper model", self.groq_model)
        self.openai_model = QLineEdit(config.openai_model)
        form.addRow("OpenAI Whisper model", self.openai_model)
        return self._scroll(body)

    def _llm_tab(self) -> QScrollArea:
        config = self._original.llm
        body = QWidget()
        form = QFormLayout(body)
        self.llm_enabled = QCheckBox("Clean transcripts with an LLM")
        self.llm_enabled.setChecked(config.enabled)
        form.addRow("", self.llm_enabled)
        self.llm_provider = QComboBox()
        for label, value in (
            ("Local OpenAI-compatible endpoint", "local"),
            ("OpenAI", "openai"),
            ("Anthropic", "anthropic"),
            ("Groq", "groq"),
        ):
            self.llm_provider.addItem(label, value)
        self.llm_provider.setCurrentIndex(self.llm_provider.findData(config.provider))
        form.addRow("Provider", self.llm_provider)
        self.llm_model = QLineEdit(config.model)
        form.addRow("Model", self.llm_model)
        self.llm_endpoint = QLineEdit(config.endpoint)
        self.llm_endpoint.setPlaceholderText("Empty = provider default")
        form.addRow("Custom endpoint", self.llm_endpoint)
        self.llm_key_env = QLineEdit(config.api_key_env)
        self.llm_key_env.setPlaceholderText("Empty = provider's standard variable")
        self.llm_key_env.setToolTip("Variable name only. Put the secret value in .env, not here.")
        form.addRow("API key variable", self.llm_key_env)
        self.llm_timeout = self._spin(5, 600, config.request_timeout_seconds, " seconds")
        form.addRow("Request timeout", self.llm_timeout)
        self.llm_max_tokens = self._spin(64, 32_768, config.max_tokens)
        form.addRow("Maximum output tokens", self.llm_max_tokens)
        note = QLabel(
            "Cloud cleanup sends the transcript to the selected provider. "
            "For fully offline use, disable cleanup or choose a local endpoint."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #64748b;")
        form.addRow(note)
        return self._scroll(body)

    def _insertion_tab(self) -> QScrollArea:
        clipboard = self._original.clipboard
        ui = self._original.ui
        body = QWidget()
        form = QFormLayout(body)
        form.addRow(QLabel("Clipboard and insertion"))
        self.restore_clipboard = QCheckBox("Restore previous clipboard after pasting")
        self.restore_clipboard.setChecked(clipboard.restore_previous)
        form.addRow("", self.restore_clipboard)
        self.restore_delay = self._spin(100, 10_000, clipboard.restore_delay_ms, " ms")
        form.addRow("Clipboard restore delay", self.restore_delay)
        self.paste_delay = self._spin(0, 5000, clipboard.paste_delay_ms, " ms")
        form.addRow("Delay before Ctrl+V", self.paste_delay)

        form.addRow(QLabel("Floating status pill"))
        self.ui_position = QComboBox()
        for label, value in (
            ("Near cursor", "cursor"),
            ("Top center", "top_center"),
            ("Bottom center", "bottom_center"),
        ):
            self.ui_position.addItem(label, value)
        self.ui_position.setCurrentIndex(self.ui_position.findData(ui.position))
        form.addRow("Position", self.ui_position)
        self.ui_opacity = QDoubleSpinBox()
        self.ui_opacity.setRange(0.25, 1.0)
        self.ui_opacity.setSingleStep(0.05)
        self.ui_opacity.setDecimals(2)
        self.ui_opacity.setValue(ui.opacity)
        form.addRow("Opacity", self.ui_opacity)
        self.ui_font_size = self._spin(6, 32, ui.font_size, " pt")
        form.addRow("Font size", self.ui_font_size)
        self.ui_show_idle = QCheckBox("Keep the pill visible when idle")
        self.ui_show_idle.setChecked(ui.show_idle)
        form.addRow("", self.ui_show_idle)
        return self._scroll(body)

    def _load_microphones(self) -> None:
        selected = self._original.audio.device if self.microphone.count() == 0 else self.microphone.currentData()
        self.microphone.clear()
        self.microphone.addItem("Windows default microphone", "")
        try:
            devices = list_microphones()
        except DictationError as exc:
            self.microphone.addItem(f"Unavailable: {exc}", "")
            self.microphone.model().item(1).setEnabled(False)
            devices = []
        found = False
        for device in devices:
            label = f"{device.name} ({device.index})"
            if device.is_default:
                label += " — default"
            self.microphone.addItem(label, str(device.index))
            if str(device.index) == selected:
                self.microphone.setCurrentIndex(self.microphone.count() - 1)
                found = True
        if selected and not found:
            self.microphone.addItem(f"Saved device: {selected}", selected)
            self.microphone.setCurrentIndex(self.microphone.count() - 1)

    def _collect(self) -> Config:
        config = copy.deepcopy(self._original)
        config.app.enabled = self.enabled.isChecked()
        config.app.hands_free_timeout_seconds = self.hands_free_timeout.value()
        config.app.min_recording_ms = self.min_recording_ms.value()
        config.app.log_level = self.log_level.currentText()
        config.hotkey.key = self.hotkey.currentText().strip()
        config.hotkey.double_tap_ms = self.double_tap_ms.value()
        config.audio.device = self.microphone.currentData() or ""
        config.transcription.backend = self.backend.currentData()
        config.transcription.model_size = self.model_size.currentText()
        config.transcription.language = self.language.text().strip()
        config.transcription.executable = self.executable.text().strip()
        config.transcription.model_path = self.model_path.text().strip()
        config.transcription.threads = self.threads.value()
        config.transcription.request_timeout_seconds = self.transcription_timeout.value()
        config.transcription.groq_model = self.groq_model.text().strip()
        config.transcription.openai_model = self.openai_model.text().strip()
        config.llm.enabled = self.llm_enabled.isChecked()
        config.llm.provider = self.llm_provider.currentData()
        config.llm.model = self.llm_model.text().strip()
        config.llm.endpoint = self.llm_endpoint.text().strip()
        config.llm.api_key_env = self.llm_key_env.text().strip()
        config.llm.request_timeout_seconds = self.llm_timeout.value()
        config.llm.max_tokens = self.llm_max_tokens.value()
        config.clipboard.restore_previous = self.restore_clipboard.isChecked()
        config.clipboard.restore_delay_ms = self.restore_delay.value()
        config.clipboard.paste_delay_ms = self.paste_delay.value()
        config.ui.position = self.ui_position.currentData()
        config.ui.opacity = self.ui_opacity.value()
        config.ui.font_size = self.ui_font_size.value()
        config.ui.show_idle = self.ui_show_idle.isChecked()
        return config

    def _apply(self) -> None:
        config = self._collect()
        try:
            config.validate()
            self._on_apply(config)
        except DictationError as exc:
            QMessageBox.critical(self, "Cannot apply settings", str(exc))
            return
        self._original = copy.deepcopy(config)
        self.status.setText("Settings saved and applied.")

    def _save_and_close(self) -> None:
        config = self._collect()
        try:
            config.validate()
            self._on_apply(config)
        except DictationError as exc:
            QMessageBox.critical(self, "Cannot save settings", str(exc))
            return
        self.accept()

    @staticmethod
    def _spin(minimum: int, maximum: int, value: int, suffix: str = "") -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setValue(value)
        spin.setSuffix(suffix)
        return spin

    @staticmethod
    def _scroll(body: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QScrollArea.Shape.NoFrame)
        area.setWidget(body)
        return area

    @staticmethod
    def _path_editor(
        value: str, title: str, file_filter: str, empty_note: str = ""
    ) -> tuple[QLineEdit, QWidget]:
        editor = QLineEdit(value)
        editor.setPlaceholderText(empty_note)
        widget = QWidget()
        row = QHBoxLayout(widget)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(editor, 1)
        browse = QPushButton("Browse…")

        def choose_file() -> None:
            selected, _ = QFileDialog.getOpenFileName(widget, title, editor.text(), file_filter)
            if selected:
                editor.setText(selected)

        browse.clicked.connect(choose_file)
        row.addWidget(browse)
        return editor, widget
