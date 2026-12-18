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

from client.emoticons import EMOTICONS, display_text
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
        super().__init__(name)
        self.resize(480, 535)
        self.peer = name
        self.vibration = QPropertyAnimation(self.picture, b"pos", self)
        self.vibration.setDuration(360)
        self.older = QPushButton("Ver mensajes anteriores")
        self.older.hide()
        self.log = QListWidget()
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
        self.indicator = label("", "hint")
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
        self.length = label("0 / 4000", "hint")
        self.input.textChanged.connect(self.update_length)
        buttons = QHBoxLayout()
        self.emoticons = QPushButton("Emoticones")
        picker = QMenu(self.emoticons)
        for shortcut, (symbol, title) in EMOTICONS.items():
            action = picker.addAction(f"{symbol}   {title}   {shortcut}")
            action.setData(symbol)
        picker.triggered.connect(self.insert_emoticon)
        self.emoticons.setMenu(picker)
        buttons.addWidget(self.emoticons)
        buttons.addWidget(self.nudge)
        buttons.addStretch()
        buttons.addWidget(self.length)
        buttons.addWidget(self.send)
        for item in (
            self.older,
            self.log,
            self.indicator,
            self.notice,
            self.format_bar,
            self.input,
        ):
            self.column.addWidget(item, int(item is self.log))
        self.column.addLayout(buttons)
        self.ids = set()
        self.newest = 0
        self.pending = set()
        self.scan = QTimer(self, interval=80, singleShot=True)
        self.scan.timeout.connect(self.check_visible)
        self.log.verticalScrollBar().valueChanged.connect(self.schedule_scan)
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

    def insert_emoticon(self, action):
        self.input.insertPlainText(action.data())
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

    def append(self, message, incoming):
        mid = message["message_id"]
        if mid in self.ids:
            return
        self.ids.add(mid)
        stamp = datetime.fromtimestamp(message["created_at"]).strftime("%d/%m %H:%M")
        who = self.peer if incoming else "Yo"
        row = QListWidgetItem(f"{who}   ·   {stamp}\n{display_text(message['text'])}")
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
        if follow:
            self.log.scrollToBottom()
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
