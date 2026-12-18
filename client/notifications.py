from hashlib import sha256

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMenu


class NotificationManager(QObject):
    sound = Signal(str)
    shake = Signal(str)

    def __init__(self, settings, button, allowed):
        super().__init__(button)
        self.settings = settings
        self.allowed = allowed
        self.status = "offline"
        self.scope = ""
        self.menu = QMenu(button)
        button.setMenu(self.menu)
        self.options = {}
        for key, title in (
            ("sounds", "Sonidos"),
            ("nudges", "Zumbidos con sonido y movimiento"),
        ):
            action = self.menu.addAction(title)
            action.setCheckable(True)
            action.setData(key)
            self.options[key] = action
        self.menu.triggered.connect(self.save)

    def load(self, server, login):
        scope = sha256(f"{server}/{login}".encode()).hexdigest()
        self.scope = f"notifications/{scope}/"
        for key, action in self.options.items():
            action.setChecked(self.settings.value(self.scope + key, True, type=bool))

    def save(self, action):
        self.settings.setValue(self.scope + action.data(), action.isChecked())

    def notify(self, kind, name, silent=False):
        if self.status != "online" or silent or not self.allowed():
            return
        if kind == "nudge":
            if not self.options["nudges"].isChecked():
                return
            self.shake.emit(name)
        if self.options["sounds"].isChecked():
            self.sound.emit(kind)
