from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from client.chat import Composer
from client.views import label


class Popup(QWidget):
    dismissed = Signal(str)
    submitted = Signal(str, str)
    resized = Signal()

    def __init__(self, peer):
        super().__init__(
            None,
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.peer = peer
        self.editing = False
        self.setObjectName("popup")
        self.setWindowOpacity(0.9)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setFixedWidth(320)
        self.title = label(peer)
        self.preview = label("", "hint")
        self.editor = Composer()
        self.editor.setPlaceholderText("Escribí tu respuesta…")
        self.editor.setFixedHeight(64)
        self.editor.hide()
        self.editor.textChanged.connect(self.validate)
        self.editor.submitted.connect(self.send)
        self.reply = QPushButton("Responder")
        self.reply.clicked.connect(self.begin)
        self.dismiss = QPushButton("Cerrar")
        self.dismiss.clicked.connect(self.close)
        layout = QVBoxLayout(self)
        layout.addWidget(self.title)
        layout.addWidget(self.preview)
        layout.addWidget(self.editor)
        buttons = QHBoxLayout()
        buttons.addWidget(self.dismiss)
        buttons.addWidget(self.reply)
        layout.addLayout(buttons)
        self.expiry = QTimer(self, singleShot=True, interval=8000)
        self.expiry.timeout.connect(self.close)

    def refresh(self, text):
        self.preview.setText(text)
        self.adjustSize()
        if not self.editing and not self.underMouse():
            self.expiry.start()

    def enterEvent(self, event):
        self.expiry.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self.editing:
            self.expiry.start()
        super().leaveEvent(event)

    def begin(self):
        if self.editing:
            self.send()
            return
        self.editing = True
        self.expiry.stop()
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
        self.editor.show()
        self.validate()
        self.adjustSize()
        self.resized.emit()
        self.show()
        self.activateWindow()
        self.editor.setFocus()

    def validate(self):
        text = self.editor.toPlainText()
        self.reply.setText("Enviar" if len(text) <= 4000 else "Máximo 4000")
        self.reply.setEnabled(bool(text.strip()) and len(text) <= 4000)

    def send(self):
        if self.editing and self.reply.isEnabled():
            self.submitted.emit(self.peer, self.editor.toPlainText())

    def closeEvent(self, event):
        self.expiry.stop()
        self.dismissed.emit(self.peer)
        super().closeEvent(event)


def position_popups(popups):
    area = QApplication.primaryScreen().availableGeometry()
    bottom = area.bottom() - 12
    for popup in popups:
        popup.move(area.right() - popup.width() - 12, bottom - popup.height())
        bottom -= popup.height() + 8
