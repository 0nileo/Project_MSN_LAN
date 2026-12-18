"""Original glossy icons drawn in logical coordinates."""

from functools import lru_cache

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QRadialGradient

COLORS = {
    "online": "#39b948",
    "away": "#f5a41a",
    "busy": "#dc4153",
    "offline": "#94a3b7",
    "chat": "#329bea",
}


@lru_cache(maxsize=8)
def artwork(kind):
    image = QPixmap(128, 128)
    image.fill(Qt.GlobalColor.transparent)
    color = QColor(COLORS.get(kind, "#258bd9"))
    with QPainter(image) as p:
        p.scale(2, 2)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        def gloss(x, y, r):
            gradient = QRadialGradient(x, y, r)
            gradient.setColorAt(0, QColor("#f3ffff"))
            gradient.setColorAt(0.48, color)
            gradient.setColorAt(1, color.darker(160))
            p.setBrush(gradient)
            p.setPen(QPen(color.darker(185), 1.5))

        if kind in ("chat", "nudge"):
            gloss(22, 12, 43)
            p.drawRoundedRect(5, 6, 53, 42, 15, 15)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color.darker(155))
            p.drawPolygon([QPoint(17, 46), QPoint(17, 59), QPoint(32, 46)])
            p.setBrush(QColor("white"))
            if kind == "chat":
                for x in (18, 31, 44):
                    p.drawEllipse(x - 3, 25, 7, 7)
            else:
                p.drawRoundedRect(28, 13, 7, 19, 3, 3)
                p.drawEllipse(28, 35, 7, 7)
        else:
            gloss(23, 34, 34)
            p.drawRoundedRect(6, 30, 52, 29, 14, 14)
            gloss(25, 11, 27)
            p.drawEllipse(15, 3, 34, 34)
            p.setPen(QPen(QColor("white"), 3))
            p.setBrush(color.darker(115))
            p.drawEllipse(37, 37, 25, 25)
            p.setPen(QPen(QColor("white"), 3))
            if kind == "online":
                p.drawLine(43, 50, 48, 55)
                p.drawLine(48, 55, 56, 44)
            elif kind == "away":
                p.drawLine(49, 42, 49, 50)
                p.drawLine(49, 50, 55, 53)
            else:
                p.drawLine(43, 50, 56, 50)
    return QIcon(image)


def avatar(status="online"):
    return artwork(status)
