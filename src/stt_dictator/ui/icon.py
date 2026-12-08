"""In-memory application icons, avoiding external asset dependencies."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap


def create_icon(activity: str = "idle") -> QIcon:
    colors = {"idle": "#0f766e", "recording": "#dc2626", "processing": "#2563eb"}
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(colors.get(activity, colors["idle"])))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(QRectF(2, 2, 60, 60), 15, 15)
    painter.setBrush(QColor("white"))
    painter.drawRoundedRect(QRectF(25, 12, 14, 27), 7, 7)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor("white"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawArc(QRectF(19, 23, 26, 24), 200 * 16, 140 * 16)
    painter.drawLine(32, 46, 32, 52)
    painter.drawLine(24, 52, 40, 52)
    painter.end()
    return QIcon(pixmap)
