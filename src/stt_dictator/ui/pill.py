"""A non-activating, multi-monitor-aware floating dictation status pill."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from ..config import UIConfig

_COLORS = {
    "idle": ("#e2e8f0", "#334155"),
    "recording": ("#ffffff", "#dc2626"),
    "handsfree": ("#ffffff", "#7c3aed"),
    "processing": ("#ffffff", "#2563eb"),
    "success": ("#ffffff", "#15803d"),
    "error": ("#ffffff", "#b45309"),
}


class StatusPill(QWidget):
    def __init__(self, config: UIConfig):
        super().__init__()
        self.config = config
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowOpacity(config.opacity)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        self.label = QLabel("Idle")
        font = self.label.font()
        font.setPointSize(config.font_size)
        font.setWeight(font.Weight.Medium)
        self.label.setFont(font)
        layout.addWidget(self.label)
        self.setStyleSheet("QWidget { border-radius: 16px; } QLabel { border: none; }")
        self._kind = "idle"

    def show_status(self, text: str, kind: str = "idle") -> None:
        self._kind = kind
        foreground, background = _COLORS.get(kind, _COLORS["idle"])
        self.setStyleSheet(
            f"QWidget#StatusPill {{ background: {background}; border-radius: 16px; }}"
            f"QLabel {{ color: {foreground}; background: transparent; border: none; }}"
        )
        self.setObjectName("StatusPill")
        self.label.setText(text)
        self.adjustSize()
        self._reposition()
        self.show()
        self.raise_()

    def show_idle(self) -> None:
        if self.config.show_idle:
            self.show_status("Idle", "idle")
        else:
            self.hide()

    def apply_settings(self, config: UIConfig) -> None:
        self.config = config
        self.setWindowOpacity(config.opacity)
        font = self.label.font()
        font.setPointSize(config.font_size)
        self.label.setFont(font)
        if self.isVisible():
            self.show_status(self.label.text(), self._kind)
        else:
            self.show_idle()

    def _reposition(self) -> None:
        size = self.sizeHint()
        cursor = QCursor.pos()
        screen = QGuiApplication.screenAt(cursor) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        if self.config.position == "cursor":
            x, y = cursor.x() + 18, cursor.y() + 22
        else:
            x = area.center().x() - size.width() // 2
            if self.config.position == "top_center":
                y = area.top() + 24
            else:
                y = area.bottom() - size.height() - 32
        x = max(area.left(), min(x, area.right() - size.width() + 1))
        y = max(area.top(), min(y, area.bottom() - size.height() + 1))
        self.move(x, y)
