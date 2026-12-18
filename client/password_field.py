from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QLineEdit


def eye_icon(visible):
    image = QPixmap(48, 48)
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#164d80"), 4))
        eye = QPainterPath()
        eye.moveTo(3, 24)
        eye.cubicTo(15, 5, 33, 5, 45, 24)
        eye.cubicTo(33, 43, 15, 43, 3, 24)
        painter.drawPath(eye)
        painter.drawEllipse(18, 18, 12, 12)
        if visible:
            painter.drawLine(6, 5, 42, 43)
    return QIcon(image)


class PasswordField(QLineEdit):
    def __init__(self):
        super().__init__()
        self.setMaxLength(256)
        self.eye = self.addAction(eye_icon(False), self.ActionPosition.TrailingPosition)
        self.eye.setCheckable(True)
        self.eye.toggled.connect(self.reveal)
        self.reveal(False)
        self.textChanged.connect(self.mask_empty)

    def mask_empty(self, text):
        if not text:
            self.eye.setChecked(False)

    def hideEvent(self, event):
        # Qt can hide the editor during teardown after removing its actions.
        if self.eye in self.actions():
            self.eye.setChecked(False)
        super().hideEvent(event)

    def reveal(self, visible):
        self.setEchoMode(self.EchoMode.Normal if visible else self.EchoMode.Password)
        self.eye.setIcon(eye_icon(visible))
        self.eye.setText("Ocultar contraseña" if visible else "Mostrar contraseña")
