from hashlib import sha256

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QMenu

from client.emoticons import display_text
from client.popups import Popup, position_popups


class NotificationManager(QObject):
    sound = Signal(str)
    shake = Signal(str)
    reply = Signal(str, str)
    draft = Signal(str, str)

    def __init__(self, settings, button, allowed):
        super().__init__(button)
        self.settings = settings
        self.allowed = allowed
        self._status = "offline"
        self.popups = {}
        self.guard = QTimer(self, interval=500)
        self.guard.timeout.connect(self.check_display)
        self.scope = ""
        self.menu = QMenu(button)
        button.setMenu(self.menu)
        self.options = {}
        for key, title in (
            ("sounds", "Sonidos"),
            ("nudges", "Zumbidos con sonido y movimiento"),
            ("popups", "Mostrar avisos emergentes"),
            ("preview", "Vista previa de mensajes"),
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
        if action.data() in ("preview", "popups", "nudges") and not action.isChecked():
            self.clear()

    @property
    def status(self):
        return self._status

    @status.setter
    def status(self, value):
        self._status = value
        if value not in ("online", "away"):
            self.clear()
        elif value == "away":
            for popup in list(self.popups.values()):
                if popup.kind == "nudge":
                    self.retire(popup)

    def check_display(self):
        if not self.allowed():
            self.clear()

    def retire(self, popup):
        text = popup.editor.toPlainText()
        if text:
            self.draft.emit(popup.peer, text)
        popup.close()

    def clear(self, logout=False):
        for popup in list(self.popups.values()):
            if logout:
                popup.close()
            else:
                self.retire(popup)

    def removed(self, peer):
        self.popups.pop(peer, None)
        position_popups(self.popups.values())
        if not self.popups:
            self.guard.stop()

    def submit(self, peer, text):
        if peer in self.popups and self.status in ("online", "away"):
            self.popups[peer].close()
            self.reply.emit(peer, text)

    def show_popup(self, kind, peer, text):
        if not self.options["popups"].isChecked():
            return
        popup = self.popups.get(peer)
        if not popup:
            if len(self.popups) == 3:
                oldest = next((p for p in self.popups.values() if not p.editing), None)
                if oldest is None:
                    return
                oldest.close()
            popup = Popup(peer)
            self.popups[peer] = popup
            popup.dismissed.connect(self.removed)
            popup.submitted.connect(self.submit)
            popup.resized.connect(lambda: position_popups(self.popups.values()))
        popup.kind = kind
        preview = "Te envió un zumbido."
        if kind == "message":
            preview = "Nuevo mensaje"
            if self.options["preview"].isChecked():
                preview = display_text(" ".join(text.split())[:100])
        popup.refresh(preview)
        position_popups(self.popups.values())
        if not popup.isVisible():
            popup.show()
        self.guard.start()

    def notify(self, kind, name, silent=False, text=""):
        if self.status not in ("online", "away") or silent or not self.allowed():
            return
        if kind == "nudge":
            if self.status != "online" or not self.options["nudges"].isChecked():
                return
            self.shake.emit(name)
        if self.status == "online" and self.options["sounds"].isChecked():
            self.sound.emit(kind)
        if kind in ("message", "nudge"):
            self.show_popup(kind, name, text)
