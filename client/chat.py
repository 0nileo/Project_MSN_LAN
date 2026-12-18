from collections import deque
from datetime import datetime

from PySide6.QtCore import QEvent, QPoint, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QActionGroup, QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPlainTextEdit,
    QPushButton,
)

from client.artwork import artwork, avatar
from client.emoticons import GRAPHIC, TOKEN, TranscriptDelegate, picker
from client.formatting import FormatBar, message_font, safe_style
from client.views import Shell, label

BACKGROUNDS = {
    "default": "Blanco",
    "sky": "Cielo",
    "mint": "Menta",
    "lilac": "Lila",
    "sunset": "Atardecer",
}


class Composer(QPlainTextEdit):
    submitted = Signal()

    def keyPressEvent(self, event):
        if (
            event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return)
            and not event.modifiers()
        ):
            self.submitted.emit()
            return
        super().keyPressEvent(event)


class Chat(Shell):
    visible_messages = Signal(list)
    background_changed = Signal(str)

    def __init__(self, name):
        super().__init__(name, portrait_in_header=False)
        self.resize(620, 560)
        self.banner.setObjectName("conversation")
        self.title.setObjectName("peer")
        self.picture.setPixmap(avatar("offline").pixmap(72, 72))
        self.own_picture = label()
        self.own_picture.setPixmap(avatar().pixmap(72, 72))
        for photo in (self.picture, self.own_picture):
            photo.setObjectName("portrait")
            photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            photo.setFixedSize(84, 84)
        self.peer = name
        self.vibration = QPropertyAnimation(self.picture, b"pos", self)
        self.vibration.setDuration(360)
        self.older = QPushButton("Ver mensajes anteriores")
        self.older.hide()
        self.log = QListWidget()
        self.log.setItemDelegate(TranscriptDelegate(self.log))
        self.log.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.latest = QPushButton("Mensajes nuevos ↓")
        self.latest.hide()
        self.latest.clicked.connect(self.scroll_end)
        self.options.setText("Fondo")
        self.options.show()
        menu = QMenu(self.options)
        self.options.setMenu(menu)
        self.backgrounds = QActionGroup(menu)
        for key, title in BACKGROUNDS.items():
            action = menu.addAction(title)
            action.setCheckable(True)
            action.setData(key)
            self.backgrounds.addAction(action)
        self.backgrounds.triggered.connect(self.choose_background)
        self.log.setWordWrap(True)
        self.log.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.log.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.log.setSpacing(2)
        self.indicator = label("", "typing")
        self.input = Composer()
        self.format_bar = FormatBar(self.input)
        self.input.setPlaceholderText("Escribí un mensaje…")
        self.input.setMaximumHeight(100)
        self.failed = deque()
        self.restore = QPushButton()
        self.restore.hide()
        self.restore.clicked.connect(self.restore_failed)
        self.column.addWidget(self.restore)
        self.send = QPushButton("Enviar")
        self.send.setObjectName("primary")
        self.input.submitted.connect(self.send.click)
        self.nudge = QPushButton("Zumbido")
        self.nudge.setIcon(artwork("nudge"))
        self.length = label("0 / 4000", "hint")
        self.input.textChanged.connect(self.update_length)
        buttons = QHBoxLayout()
        self.emoticons = QPushButton("Emoticones")
        picker(self.emoticons, self.insert_emoticon)
        buttons.addWidget(self.emoticons)
        buttons.addWidget(self.nudge)
        buttons.addStretch()
        buttons.addWidget(self.length)
        buttons.addWidget(self.send)
        self.column.addWidget(self.older)
        transcript = QHBoxLayout()
        transcript.addWidget(self.log, 1)
        transcript.addWidget(self.picture, 0, Qt.AlignmentFlag.AlignTop)
        self.column.addLayout(transcript, 1)
        self.column.addWidget(self.latest)
        status = QHBoxLayout()
        status.addWidget(self.indicator, 1)
        status.addWidget(self.notice)
        self.column.addLayout(status)
        self.column.addWidget(self.format_bar)
        compose = QHBoxLayout()
        compose.addWidget(self.input, 1)
        compose.addWidget(self.own_picture)
        self.column.addLayout(compose)
        self.column.addLayout(buttons)
        self.ids = set()
        self.newest = 0
        self.pending = set()
        self.scan = QTimer(self, interval=80, singleShot=True)
        self.scan.timeout.connect(self.check_visible)
        self.log.verticalScrollBar().valueChanged.connect(self.schedule_scan)
        self.log.verticalScrollBar().valueChanged.connect(self.check_end)
        self.follow = QTimer(self, singleShot=True)
        self.follow.timeout.connect(self.scroll_end)
        self.typing_timeout = QTimer(self, interval=5000, singleShot=True)
        self.typing_timeout.timeout.connect(self.indicator.clear)
        self.typing_pause = QTimer(self, interval=2500, singleShot=True)

    def shake(self):
        if not self.isVisible() or self.isMinimized():
            return
        if self.vibration.state() == QPropertyAnimation.State.Running:
            return
        origin = self.picture.pos()
        for step, dx in enumerate((0, -6, 6, -5, 5, -3, 3, 0)):
            self.vibration.setKeyValueAt(step / 7, origin + QPoint(dx, 0))
        self.vibration.start()

    def insert_emoticon(self, shortcut):
        cursor = self.input.textCursor()
        doc = self.input.document()
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        if start and not doc.characterAt(start - 1).isspace():
            shortcut = " " + shortcut
        if end < doc.characterCount() - 1 and not doc.characterAt(end).isspace():
            shortcut += " "
        self.input.insertPlainText(shortcut)
        self.input.setFocus()

    def load_background(self, key):
        if not isinstance(key, str) or key not in BACKGROUNDS:
            key = "default"
        for action in self.backgrounds.actions():
            if action.data() == key:
                action.setChecked(True)
        self.log.setProperty("backgroundName", key)
        self.log.style().unpolish(self.log)
        self.log.style().polish(self.log)
        self.log.viewport().update()

    def choose_background(self, action):
        self.load_background(action.data())
        self.background_changed.emit(action.data())

    def update_length(self):
        size = len(self.input.toPlainText())
        self.restore.setEnabled(size == 0)
        self.restore.setToolTip(
            "Vaciá el editor para recuperar el texto." if size else ""
        )
        self.length.setText(f"{size} / 4000")
        self.send.setEnabled(0 < size <= 4000)

    def keep_failed(self, text, style):
        self.failed.append((text, style))
        self.restore.setText(f"Recuperar texto no enviado ({len(self.failed)})")
        self.restore.show()
        self.update_length()

    def restore_failed(self):
        if self.failed and not self.input.toPlainText():
            text, style = self.failed.popleft()
            self.format_bar.load(style)
            self.input.setPlainText(text)
            self.restore.setVisible(bool(self.failed))
            self.restore.setText(f"Recuperar texto no enviado ({len(self.failed)})")
            self.input.setFocus()

    def schedule_scan(self):
        self.scan.start()

    def event(self, event):
        if hasattr(self, "scan") and event.type() in (
            QEvent.Type.WindowActivate,
            QEvent.Type.Show,
            QEvent.Type.Resize,
        ):
            self.schedule_scan()
        return super().event(event)

    def check_end(self):
        bar = self.log.verticalScrollBar()
        if bar.value() == bar.maximum():
            self.latest.hide()
        else:
            self.follow.stop()

    def scroll_end(self):
        self.latest.hide()
        self.log.scrollToBottom()
        self.schedule_scan()

    def history(self, page):
        bar = self.log.verticalScrollBar()
        anchor = None
        if bar.value() < bar.maximum():
            for y in range(0, self.log.viewport().height(), 4):
                anchor = self.log.itemAt(8, y)
                if anchor is not None:
                    offset = self.log.visualItemRect(anchor).top()
                    break
        for row in reversed(page["items"]):
            self.append(row, row["sender"] == self.peer, history=True)
        self.older.setVisible(page["has_more"])
        self.older.setEnabled(True)
        self.column.activate()
        self.log.doItemsLayout()
        if anchor is not None:
            bar.setValue(bar.value() + self.log.visualItemRect(anchor).top() - offset)
        else:
            self.scroll_end()
            self.follow.start(0)
        self.schedule_scan()

    def append(self, message, incoming, *, history=False):
        mid = message["message_id"]
        if mid in self.ids:
            return
        self.ids.add(mid)
        stamp = datetime.fromtimestamp(message["created_at"]).strftime("%d/%m %H:%M")
        who = self.peer if incoming else "Yo"
        row = QListWidgetItem(f"{who}   ·   {stamp}\n{message['text']}")
        if TOKEN.search(message["text"]):
            row.setData(GRAPHIC, True)
        row.setData(Qt.ItemDataRole.UserRole, mid)
        style = safe_style(message.get("style"))
        row.setFont(message_font(style))
        row.setForeground(QColor(style["color"]))
        row.setBackground(QColor("#edf6ff" if incoming else "#e6f7ed"))
        if incoming and message.get("unread", True):
            self.pending.add(mid)
        bar = self.log.verticalScrollBar()
        follow = bar.value() == bar.maximum()
        pos = self.log.count()
        while pos and mid < self.newest:
            previous = self.log.item(pos - 1).data(Qt.ItemDataRole.UserRole)
            if previous is not None and previous < mid:
                break
            pos -= 1
        self.newest = max(mid, self.newest)
        self.log.insertItem(pos, row)
        if history:
            return
        if follow or not incoming:
            self.scroll_end()
            self.follow.start(0)
        elif pos == self.log.count() - 1:
            self.latest.show()
        self.schedule_scan()

    def check_visible(self):
        if not self.isActiveWindow() or self.isMinimized() or not self.isVisible():
            return
        viewport = self.log.viewport().rect()
        ids = []
        first = self.log.indexAt(viewport.topLeft()).row()
        for index in range(max(first, 0), self.log.count()):
            row = self.log.item(index)
            rect = self.log.visualItemRect(row)
            if rect.top() > viewport.bottom():
                break
            mid = row.data(Qt.ItemDataRole.UserRole)
            if mid in self.pending and rect.intersects(viewport):
                ids.append(mid)
        if ids:
            self.visible_messages.emit(ids[:100])
