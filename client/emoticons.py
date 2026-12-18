"""Local artwork and plain-text transcript rendering."""

import json
import re
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import (
    QAbstractTextDocumentLayout,
    QIcon,
    QImage,
    QPalette,
    QPixmap,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextImageFormat,
)
from PySide6.QtWidgets import (
    QGridLayout,
    QMenu,
    QStyle,
    QStyledItemDelegate,
    QToolButton,
    QWidget,
    QWidgetAction,
)

ROOT = Path(__file__).with_name("resources")
PACK = json.loads((ROOT / "emoticons.json").read_text(encoding="utf-8"))["emoticons"]
SHORTCUTS = {token: entry["id"] for entry in PACK for token in entry["triggers"]}
TOKEN = re.compile(r"(?<!\S)(?:" + "|".join(map(re.escape, SHORTCUTS)) + r")(?!\S)")
GRAPHIC = Qt.ItemDataRole.UserRole + 1


@lru_cache(maxsize=48)
def image(name, size):
    if not re.fullmatch("[a-z_]+", name):
        raise ValueError("Invalid icon name")
    return QImage(str(ROOT / f"png_{size}" / f"{name}.png"))


def picker(button, insert):
    menu = QMenu(button)
    panel = QWidget()
    panel.setObjectName("animePicker")
    grid = QGridLayout(panel)
    grid.setSpacing(2)
    for i, entry in enumerate(PACK):
        token = entry["triggers"][0]
        icon = QIcon()
        for size in (32, 128):
            icon.addPixmap(QPixmap.fromImage(image(entry["id"], size)))
        cell = QToolButton(panel)
        cell.setIcon(icon)
        cell.setIconSize(QSize(32, 32))
        cell.setToolTip(f"{entry['label']}  {token}")
        cell.setAccessibleName(cell.toolTip())
        cell.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        cell.clicked.connect(menu.close)
        cell.clicked.connect(lambda checked=False, t=token: insert(t))
        grid.addWidget(cell, i // 4, i % 4)
        if i == 0:
            button.setIcon(icon)
    action = QWidgetAction(menu)
    action.setDefaultWidget(panel)
    menu.addAction(action)
    button.setMenu(menu)


def transcript(text, font, width, dpi):
    header, _, body = text.partition("\n")
    doc = QTextDocument()
    doc.setUndoRedoEnabled(False)
    doc.setDefaultFont(font)
    doc.setDocumentMargin(6)
    doc.setTextWidth(width)
    cursor = QTextCursor(doc)
    cursor.insertText(header + "\n")
    start = 0
    for match in TOKEN.finditer(body):
        cursor.insertText(body[start : match.start()])
        name = SHORTCUTS[match[0]]
        url = QUrl("anime:" + name)
        doc.addResource(
            QTextDocument.ResourceType.ImageResource,
            url,
            image(name, 19 if dpi <= 1 else 32 if dpi <= 1.6 else 128),
        )
        fmt = QTextImageFormat()
        fmt.setName(url.toString())
        fmt.setWidth(19)
        fmt.setHeight(19)
        fmt.setVerticalAlignment(QTextCharFormat.VerticalAlignment.AlignMiddle)
        cursor.insertImage(fmt)
        start = match.end()
    cursor.insertText(body[start:])
    return doc


class TranscriptDelegate(QStyledItemDelegate):
    def document(self, index):
        view = self.parent()
        return transcript(
            index.data(),
            index.data(Qt.ItemDataRole.FontRole),
            max(60, view.viewport().width() - 4),
            view.devicePixelRatioF(),
        )

    def sizeHint(self, option, index):
        if not index.data(GRAPHIC):
            return super().sizeHint(option, index)
        return self.document(index).size().toSize()

    def paint(self, painter, option, index):
        if not index.data(GRAPHIC):
            return super().paint(painter, option, index)
        doc = self.document(index)
        painter.save()
        painter.setClipRect(option.rect)
        selected = option.state & QStyle.StateFlag.State_Selected
        painter.fillRect(
            option.rect,
            option.palette.highlight()
            if selected
            else index.data(Qt.ItemDataRole.BackgroundRole),
        )
        painter.translate(option.rect.topLeft())
        context = QAbstractTextDocumentLayout.PaintContext()
        context.palette.setBrush(
            QPalette.ColorRole.Text,
            option.palette.highlightedText()
            if selected
            else index.data(Qt.ItemDataRole.ForegroundRole),
        )
        doc.documentLayout().draw(painter, context)
        painter.restore()
