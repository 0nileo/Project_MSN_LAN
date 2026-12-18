from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtWidgets import QFileDialog, QMessageBox

from client.avatars import Avatars
from client.chat import Chat
from client.network import Network
from client.notifications import NotificationManager
from client.profile import Profile
from client.recovery import Recovery
from client.views import Contacts, PasswordDialog, ProfileDialog, SignIn, avatar
from client.windows import notifications_allowed, remember_geometry


class Desktop(QObject):
    def __init__(self, settings, credentials):
        super().__init__()
        self.settings = settings
        self.credentials = credentials
        self.signin = SignIn()
        self.contacts = Contacts()
        self.notifications = NotificationManager(
            settings, self.contacts.alerts, notifications_allowed
        )
        self.notifications.shake.connect(self.shake_chat)
        self.notifications.reply.connect(self.quick_reply)
        self.notifications.draft.connect(self.keep_reply)
        self.password = PasswordDialog(self.contacts)
        self.profile = ProfileDialog(self.contacts)
        self.avatars = Avatars(self.profile)
        self.avatars.download.connect(self.fetch_avatar)
        self.avatars.upload.connect(self.upload_avatar)
        self.avatars.remove.connect(self.remove_avatar)
        self.avatars.changed.connect(self.render)
        self.profiles = {}
        self.contacts.profile.clicked.connect(self.edit_profile)
        self.profile.save.clicked.connect(self.save_profile)
        self.changing_password = False
        self.contacts.password.clicked.connect(self.password.show)
        self.password.save.clicked.connect(self.change_password)
        remember_geometry(settings, self.signin, "login")
        remember_geometry(settings, self.contacts, "contacts")
        self.net = None
        self.token = ""
        self.recovery = None
        self.names = []
        self.presence = {}
        self.counts = {}
        self.chats = {}
        self.conversations = {}
        self.reading = {}
        self.sending = {}
        self.contacts.people.itemActivated.connect(self.open_item)
        self.contacts.people.refresh.connect(self.render)
        self.contacts.people.edit.connect(
            lambda edit: self.net.request("/groups", self.token, edit)
        )
        self.retry = QTimer(self, singleShot=True)
        self.retry.timeout.connect(self.open)
        self.heartbeat = QTimer(self, interval=20000)
        self.heartbeat.timeout.connect(self.ping)
        self.signin.choose.clicked.connect(self.choose)
        self.signin.submit.clicked.connect(self.submit)
        self.contacts.logout.clicked.connect(self.logout)
        self.contacts.status.activated.connect(self.change_status)
        self.contacts.reason.returnPressed.connect(self.change_status)

    def start(self):
        self.signin.show()
        path = self.settings.value("connection", "")
        if path:
            try:
                profile = Profile.read(Path(path))
                if self.settings.value("target") == self.credentials.target(profile):
                    self.use_profile(profile)
                    return
            except ValueError, OSError:
                pass
            self.signin.notice.setText(
                "Volvé a importar la conexión y verificá su huella."
            )

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(
            self.signin, "Importar conexión", "", "Perfil LAN (*.json)"
        )
        if not path:
            return
        try:
            profile = Profile.read(Path(path))
        except OSError, ValueError:
            self.signin.notice.setText("No se pudo leer el perfil de conexión.")
            return
        answer = QMessageBox.question(
            self.signin,
            "Verificar servidor",
            f"{profile.host}:{profile.port}\n\n"
            f"Huella SHA-256\n{profile.fingerprint}\n\n"
            "¿Coincide con la que te dio el administrador por otro medio?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.settings.setValue("connection", path)
            self.settings.setValue("target", self.credentials.target(profile))
            self.use_profile(profile)

    def use_profile(self, profile):
        if self.net:
            self.net.deleteLater()
        self.bind_network(profile)
        self.signin.server.setText(f"Servidor LAN  ·  {profile.host}:{profile.port}")
        self.signin.notice.clear()
        try:
            self.token = self.credentials.read(profile)
        except OSError, ValueError:
            self.signin.notice.setText("No se pudo consultar el almacén de Windows.")
            return
        if self.token:
            self.signin.remember.setChecked(True)
            self.signin.setEnabled(False)
            self.net.request("/auth/me", self.token)

    def bind_network(self, profile):
        self.net = Network(profile, self)
        self.net.completed.connect(self.completed)
        self.net.received.connect(self.event_received)
        self.net.disconnected.connect(self.disconnected)
        self.net.transport_error.connect(self.reconnect)
        self.net.tls_failed.connect(self.tls_failed)

    def submit(self):
        view = self.signin
        if not self.net:
            view.notice.setText("Primero importá la conexión.")
            return
        body = {"login": view.name.text().strip(), "password": view.password.text()}
        path = "/auth/login"
        if view.recover.isChecked() or view.toggle.isChecked():
            if body["password"] != view.confirm.text():
                view.notice.setText("Las contraseñas no coinciden.")
                return
        if view.recover.isChecked():
            path = "/auth/recover"
            body["code"] = view.invitation.text().strip()
        elif view.toggle.isChecked():
            path = "/auth/register"
            body["invitation"] = view.invitation.text().strip()
        if not all(body.values()):
            view.notice.setText("Completá los campos.")
            return
        if path == "/auth/login":
            body["remember"] = view.remember.isChecked()
        view.notice.setText("Conectando…")
        view.setEnabled(False)
        view.password.clear()
        view.confirm.clear()
        view.invitation.clear()
        self.net.request(path, body=body)

    def fetch_avatar(self, version):
        self.net.request(f"/avatars/{version}", self.token)

    def upload_avatar(self, data):
        self.profile.remove_avatar.setEnabled(False)
        self.net.request("/profile/avatar", self.token, data)

    def remove_avatar(self):
        self.profile.remove_avatar.setEnabled(False)
        self.profile.choose_avatar.setEnabled(False)
        self.net.request("/profile/avatar/remove", self.token, {})

    def avatar_result(self, path, status, data):
        if path.startswith("/avatars/"):
            version = path.rsplit("/", 1)[1]
            if status == 200:
                self.avatars.decoded(version, data)
            else:
                self.avatars.pending.discard(version)
            return
        self.profile.choose_avatar.setEnabled(True)
        self.profile.remove_avatar.setEnabled(True)
        if status != 200:
            self.profile.notice.setText("No se pudo actualizar el avatar.")
            return
        self.profile.notice.setText("Avatar actualizado.")
        self.avatar_updated(data)

    def avatar_updated(self, data):
        name = data["login"]
        self.profiles.setdefault(name, {}).update(data)
        self.avatars.update_version(name, data["avatar_version"])
        self.render()

    def edit_profile(self):
        login = self.recovery.login
        profile = self.profiles.get(login, {})
        self.profile.account.setText(f"Usuario · {login}")
        self.profile.display.setText(profile.get("display_name", login))
        self.profile.message.setText(profile.get("personal_message", ""))
        self.profile.notice.clear()
        self.profile.open()

    def save_profile(self):
        name = self.profile.display.text().strip()
        if not name:
            self.profile.notice.setText("Escribí un nombre visible.")
            return
        self.profile.save.setEnabled(False)
        self.net.request(
            "/profile",
            self.token,
            {
                "display_name": name,
                "personal_message": self.profile.message.text().strip(),
            },
        )

    def change_password(self):
        dialog = self.password
        if not self.heartbeat.isActive():
            dialog.notice.setText("Esperá a recuperar la conexión.")
            return
        current = dialog.current.text()
        new = dialog.new.text()
        if not current or not new:
            dialog.notice.setText("Completá los campos.")
            return
        if new != dialog.repeat.text():
            dialog.notice.setText("Las contraseñas nuevas no coinciden.")
            return
        if current == new:
            dialog.notice.setText("Elegí una contraseña distinta.")
            return
        dialog.clear()
        dialog.setEnabled(False)
        self.changing_password = True
        self.contacts.logout.setEnabled(False)
        self.net.request(
            "/auth/password",
            self.token,
            {"current_password": current, "new_password": new},
        )

    def password_result(self, status, data):
        self.changing_password = False
        self.password.setEnabled(True)
        self.contacts.logout.setEnabled(True)
        if status == 401:
            self.reset("La sesión venció. Volvé a ingresar.")
            return
        if status != 200:
            message = {
                403: "La contraseña actual es incorrecta.",
                429: "Demasiados intentos. Esperá un minuto.",
                422: "Revisá los campos ingresados.",
            }.get(status, "No se pudo confirmar el cambio. Verificá la conexión.")
            self.password.notice.setText(message)
            if not self.password.isVisible():
                self.contacts.notice.setText(message)
            if status == 0 or status >= 500:
                self.reset(
                    "No se pudo confirmar el cambio. Volvé a iniciar sesión.",
                    forget=True,
                )
            elif not self.net.socket.isValid():
                self.reconnect()
            return
        self.token = data["token"]
        self.password.accept()
        self.contacts.notice.setText("Contraseña actualizada.")
        if self.signin.remember.isChecked():
            try:
                self.credentials.write(self.net.profile, self.token)
            except OSError:
                self.contacts.notice.setText(
                    "Contraseña actualizada. Windows no pudo guardar la nueva sesión."
                )
        self.heartbeat.stop()
        self.reading.clear()
        self.replace_network()
        self.open()

    def completed(self, path, status, data):
        if self.sender() is not self.net:
            return
        if path == "/auth/password":
            self.password_result(status, data)
            return
        if status != 401 and path.startswith(("/avatars/", "/profile/avatar")):
            self.avatar_result(path, status, data)
            return
        if path == "/profile":
            self.profile.save.setEnabled(True)
            if status not in (200, 401):
                self.profile.notice.setText("No se pudo guardar el perfil.")
                return
        if self.changing_password and status == 401:
            return
        if not self.contacts.isEnabled() and path != "/auth/logout":
            return
        if path == "/groups" and status != 401:
            if status == 200:
                self.contacts.people.loaded(data)
                if self.contacts.notice.text().startswith("Grupos ·"):
                    self.contacts.notice.clear()
            else:
                self.contacts.people.busy = False
                self.contacts.notice.setText(
                    "Grupos · No se pudo aplicar el cambio. Revisá nombre y selección."
                )
                if status == 0 or status >= 500:
                    self.reconnect()
            return
        view = self.signin
        if path == "/auth/logout":
            self.reset(
                "Sesión cerrada."
                if status in (204, 401)
                else "Sesión local cerrada. No se pudo confirmar la revocación."
            )
            return
        if not 200 <= status < 300:
            if status == 401 and self.token:
                self.reset("Tu sesión terminó. Volvé a ingresar.")
                return
            if self.recovery:
                self.reconnect()
                return
            view.setEnabled(True)
            self.token = ""
            view.notice.setText(
                {
                    400: "Revisá el usuario y la invitación.",
                    401: "Usuario o código inválido o vencido."
                    if path == "/auth/recover"
                    else "Usuario o contraseña incorrectos.",
                    422: "Revisá los campos ingresados.",
                    429: "Demasiados intentos. Esperá un minuto.",
                }.get(
                    status,
                    "No se pudo conectar. Revisá la conexión y el certificado.",
                )
            )
            return
        if path == "/auth/recover":
            view.setEnabled(True)
            view.recover.setChecked(False)
            view.notice.setText("Contraseña actualizada. Iniciá sesión.")
        elif path == "/auth/register":
            view.setEnabled(True)
            view.toggle.setChecked(False)
            view.notice.setText("Cuenta creada. Iniciá sesión.")
        elif path == "/auth/login":
            self.token = data["token"]
            try:
                if view.remember.isChecked():
                    self.credentials.write(self.net.profile, self.token)
                else:
                    self.credentials.forget(self.net.profile)
            except OSError:
                self.contacts.notice.setText(
                    "Windows no pudo actualizar la sesión guardada."
                )
            self.net.request("/auth/me", self.token)
        elif path == "/auth/me":
            login = data["login"]
            self.recovery = Recovery(login)
            self.notifications.load(self.credentials.target(self.net.profile), login)
            self.contacts.title.setText(login)
            self.signin.closing.emit()
            self.contacts.show()
            view.hide()
            view.setEnabled(True)
            view.notice.clear()
            self.open()
        elif path == "/profiles":
            self.profiles = {profile["login"]: profile for profile in data}
            for profile in data:
                self.avatars.update_version(
                    profile["login"], profile.get("avatar_version")
                )
            self.names = [name for name in self.profiles if name != self.recovery.login]
            self.render()
        elif path == "/profile":
            self.profiles.setdefault(data["login"], {}).update(data)
            self.profile.accept()
            self.render()
        elif path.endswith("/read"):
            name, ids = self.reading.pop(path)
            self.counts[name] = max(0, self.counts.get(name, 0) - len(ids))
            chat = self.chats[name]
            chat.pending.difference_update(ids)
            chat.schedule_scan()
            self.render()
        elif path.startswith("/conversations/"):
            cid = int(path.split("/")[2])
            for name, chat in self.chats.items():
                if self.conversations.get(name) == cid:
                    chat.history(data)
                    break
        elif path.startswith("/sync?"):
            for message in self.recovery.synchronize(data):
                self.message(message)
            if data["has_more"]:
                self.sync()
            else:
                for key in self.recovery.expired_attempts():
                    self.contacts.notice.setText("Un envío pendiente venció.")
                    self.failed_send(key)
                for command in self.recovery.retries():
                    self.net.send(command)
                for chat in self.chats.values():
                    if chat.notice.text().startswith("Sin conexión"):
                        chat.notice.clear()
                    if not chat.older.isEnabled():
                        self.load_history(chat)
                    chat.schedule_scan()

    def open(self):
        if self.recovery:
            self.net.open(self.token)

    def sync(self):
        self.net.request(f"/sync?after={self.recovery.cursor}", self.token)

    def failed_send(self, key):
        name = self.sending.pop(key, None)
        payload = self.recovery.take_failed(key)
        if payload:
            chat = self.chat_for(payload["recipient"])
            chat.keep_failed(payload["text"], payload.get("style"))
            if not chat.isVisible() or chat.isMinimized():
                self.contacts.notice.setText(
                    f"Envío fallido. Recuperá el texto en el chat de {chat.peer}."
                )
            return chat
        return self.chats.get(name, self.contacts)

    def event_received(self, event):
        if self.sender() is not self.net or not self.recovery:
            return
        kind, data = event["type"], event["payload"]
        if kind == "ready":
            self.retry.stop()
            if self.contacts.notice.text().startswith("Sin conexión"):
                self.contacts.notice.clear()
            self.heartbeat.start()
            self.presence = {s["login"]: s for s in data["presence"]}
            me = self.presence[self.recovery.login]
            self.notifications.status = me["status"]
            self.contacts.status.setCurrentIndex(
                self.contacts.status.findData(me["status"])
            )
            self.contacts.picture.setPixmap(avatar(me["status"]).pixmap(50, 50))
            self.contacts.reason.setVisible(me["status"] == "busy")
            self.contacts.reason.setText(me.get("reason", ""))
            self.net.request("/profiles", self.token)
            self.contacts.people.busy = True
            self.net.request("/groups", self.token)
            self.sync()
        elif kind == "presence.updated":
            self.presence[self.recovery.login] = data
            self.update_alert_status()
        elif kind == "session_ended" and not self.changing_password:
            self.reset("Tu sesión terminó o se inició en otro equipo.")
        elif kind == "pong":
            self.recovery.pong(data["request_id"])
        elif kind == "accepted":
            self.sending.pop(data["request_id"], None)
        elif kind in ("typing", "nudge"):
            name = data["sender"]
            chat = self.chats.get(name)
            if kind == "nudge":
                chat = self.chat_for(name)
                bar = chat.log.verticalScrollBar()
                follow = bar.value() == bar.maximum()
                chat.log.addItem("• " + name + " te envió un zumbido.")
                if chat.isVisible() and follow:
                    chat.log.scrollToBottom()
                self.notifications.notify("nudge", name, data.get("silent", True))
            elif chat:
                chat.indicator.setText(
                    f"{name} está escribiendo…" if data["active"] else ""
                )
                chat.typing_timeout.start()
        elif kind == "error":
            key = data.get("request_id", "")
            view = self.failed_send(key)
            view.notice.setText(
                {
                    "unavailable": "El contacto no está disponible.",
                    "rate_limited": "Esperá antes de enviar otro zumbido.",
                    "expired": "El envío venció.",
                }.get(data["code"], "No se pudo completar el envío.")
            )
        elif kind == "avatar.updated":
            self.avatar_updated(data)
        elif kind == "profile.updated":
            self.profiles.setdefault(data["login"], {}).update(data)
            self.render()
        elif kind == "presence":
            name = data["login"]
            if data["status"] == "offline":
                self.presence.pop(name, None)
            else:
                if name not in self.presence:
                    self.notifications.notify("connection", name)
                self.presence[name] = data
                if name not in self.names:
                    self.net.request("/profiles", self.token)
            self.render()
        elif kind in ("message", "message.persisted") and self.recovery.received(data):
            self.message(data)
            if kind == "message":
                self.notifications.notify("message", data["sender"], text=data["text"])

    def shake_chat(self, name):
        if name in self.chats:
            self.chats[name].shake()

    def message(self, data):
        incoming = data["sender"] != self.recovery.login
        name = data["sender"] if incoming else data["recipient"]
        self.conversations[name] = data["conversation_id"]
        if not incoming:
            self.sending.pop(data["client_id"], None)
        if name in self.chats:
            chat = self.chats[name]
            chat.append(data, incoming)
            if not incoming and name not in self.sending.values():
                chat.notice.clear()
        if incoming and data.get("unread", True):
            self.counts[name] = self.counts.get(name, 0) + 1
            self.render()

    def open_item(self, item):
        name = item.data(Qt.ItemDataRole.UserRole)
        if name is None:
            return
        chat = self.chat_for(name)
        chat.showNormal()
        chat.scroll_end()
        chat.follow.start(0)
        chat.raise_()
        chat.activateWindow()
        chat.input.setFocus()
        self.load_history(chat)

    def chat_for(self, name):
        if name not in self.chats:
            chat = Chat(name)
            server = self.credentials.target(self.net.profile)
            scope = sha256(
                f"{server}/{self.recovery.login}/{name}".encode()
            ).hexdigest()
            key = f"chat/{scope}"
            chat.format_bar.load(self.settings.value(f"{key}/style"))
            chat.format_bar.changed.connect(
                lambda style: self.settings.setValue(f"{key}/style", style)
            )
            chat.load_background(self.settings.value(f"{key}/background"))
            chat.background_changed.connect(
                lambda value: self.settings.setValue(f"{key}/background", value)
            )
            remember_geometry(self.settings, chat, f"{self.recovery.login}/{name}")
            self.chats[name] = chat
            self.update_chat_title(name, chat)
            chat.send.clicked.connect(lambda: self.send_message(chat))
            chat.nudge.clicked.connect(lambda: self.signal_peer(chat, "nudge"))
            chat.input.textChanged.connect(lambda: self.typing(chat))
            chat.older.clicked.connect(lambda: self.load_history(chat, True))
            chat.visible_messages.connect(lambda ids: self.mark_visible(chat, ids))
        return self.chats[name]

    def load_history(self, chat, older=False):
        cid = self.conversations.get(chat.peer)
        if cid and self.heartbeat.isActive():
            chat.older.setEnabled(False)
            path = f"/conversations/{cid}/messages"
            if older and chat.ids:
                path += f"?before={min(chat.ids)}"
            self.net.request(path, self.token)

    def mark_visible(self, chat, ids):
        if not self.heartbeat.isActive():
            return
        path = f"/conversations/{self.conversations[chat.peer]}/read"
        if path not in self.reading:
            self.reading[path] = (chat.peer, ids)
            self.net.request(path, self.token, {"message_ids": ids})

    def keep_reply(self, peer, text):
        chat = self.chat_for(peer)
        chat.keep_failed(text, chat.format_bar.current())
        self.contacts.notice.setText(f"Respuesta guardada en el chat de {peer}.")

    def quick_reply(self, peer, text):
        self.send_message(self.chat_for(peer), text)

    def send_message(self, chat, reply=None):
        text = chat.input.toPlainText() if reply is None else reply
        if not text.strip() or len(text) > 4000 or not self.recovery:
            return
        command = self.recovery.compose(chat.peer, text, chat.format_bar.current())
        self.sending[command["id"]] = chat.peer
        if reply is None:
            chat.input.clear()
            chat.scroll_end()
        if self.heartbeat.isActive():
            chat.notice.setText("Enviando…")
            self.net.send(command)
        else:
            chat.notice.setText("Pendiente de reconexión.")

    def signal_peer(self, chat, kind, **fields):
        if not self.heartbeat.isActive() or chat.peer not in self.presence:
            if kind == "nudge":
                chat.notice.setText("El contacto no está disponible.")
            return
        key = uuid4().hex
        if kind == "nudge":
            self.sending[key] = chat.peer
        self.net.send(
            {
                "version": 1,
                "id": key,
                "type": kind,
                "payload": {"recipient": chat.peer, **fields},
            }
        )

    def typing(self, chat):
        active = bool(chat.input.toPlainText())
        if not active or not chat.typing_pause.isActive():
            self.signal_peer(chat, "typing", active=active)
            if active:
                chat.typing_pause.start()
            else:
                chat.typing_pause.stop()

    def update_chat_title(self, name, chat):
        icon = self.avatars.icons.get(name) or avatar(
            self.presence.get(name, {}).get("status", "offline")
        )
        chat.picture.setPixmap(icon.pixmap(72, 72))
        me = self.recovery.login
        own = self.avatars.icons.get(me) or avatar(self.contacts.status.currentData())
        chat.own_picture.setPixmap(own.pixmap(72, 72))
        chat.own_picture.setToolTip("Tu avatar")
        display = self.profiles.get(name, {}).get("display_name", name)
        chat.title.setText(display)
        chat.setWindowTitle(f"{display} ({name}) · MSN LAN")

    def render(self):
        if self.recovery:
            login = self.recovery.login
            own = self.profiles.get(login, {})
            icon = self.avatars.icons.get(login) or avatar(
                self.contacts.status.currentData()
            )
            self.contacts.picture.setPixmap(icon.pixmap(50, 50))
            self.profile.photo.setPixmap(icon.pixmap(80, 80))
            self.contacts.title.setText(own.get("display_name", login))
            self.contacts.personal.setText(own.get("personal_message", ""))
            self.contacts.personal.setVisible(bool(self.contacts.personal.text()))
        for name, chat in self.chats.items():
            self.update_chat_title(name, chat)
        self.contacts.render(
            self.names, self.presence, self.counts, self.profiles, self.avatars.icons
        )

    def update_alert_status(self):
        if not self.heartbeat.isActive() or not self.recovery:
            self.notifications.status = "offline"
            return
        confirmed = self.presence[self.recovery.login]["status"]
        selected = self.contacts.status.currentData()
        if "busy" in (confirmed, selected):
            self.notifications.status = "busy"
        elif "away" in (confirmed, selected):
            self.notifications.status = "away"
        else:
            self.notifications.status = "online"

    def change_status(self):
        status = self.contacts.status.currentData()
        self.update_alert_status()
        self.contacts.reason.setVisible(status == "busy")
        self.render()
        data = {"status": status}
        if status == "busy":
            data["reason"] = self.contacts.reason.text()
        self.net.send(
            {"version": 1, "id": uuid4().hex, "type": "presence.set", "payload": data}
        )

    def ping(self):
        ping = self.recovery.heartbeat()
        if ping:
            self.net.send(ping)
        else:
            self.reconnect()

    def disconnected(self, code):
        if self.sender() is not self.net or not self.recovery or self.changing_password:
            return
        if code == 4001:
            self.reset("Sesión reemplazada. Volvé a ingresar.")
        else:
            self.reconnect()

    def reconnect(self):
        if not self.recovery or self.retry.isActive() or self.changing_password:
            return
        self.heartbeat.stop()
        self.notifications.status = "offline"
        self.reading.clear()
        self.contacts.notice.setText("Sin conexión. Reintentando…")
        for chat in self.chats.values():
            chat.notice.setText("Sin conexión. Reintentando…")
        self.retry.start(self.recovery.disconnected())
        self.replace_network()

    def replace_network(self):
        self.avatars.pending.clear()
        self.profile.choose_avatar.setEnabled(True)
        self.profile.remove_avatar.setEnabled(True)
        self.profile.save.setEnabled(True)
        old = self.net
        self.bind_network(old.profile)
        old.socket.abort()
        old.deleteLater()

    def tls_failed(self):
        if self.sender() is self.net:
            self.reset("No se pudo verificar el certificado.", forget=False)

    def logout(self):
        self.stop()
        self.contacts.setEnabled(False)
        self.net.request("/auth/logout", self.token, {})

    def stop(self):
        self.notifications.clear(logout=True)
        self.notifications.status = "offline"
        self.contacts.people.reset_groups()
        self.avatars.clear()
        self.profile.photo.clear()
        self.contacts.picture.setPixmap(avatar().pixmap(50, 50))
        self.profile.reject()
        self.profiles.clear()
        self.contacts.personal.clear()
        self.changing_password = False
        self.password.reject()
        self.password.setEnabled(True)
        self.contacts.logout.setEnabled(True)
        self.heartbeat.stop()
        self.retry.stop()
        for chat in self.chats.values():
            chat.close()
            chat.deleteLater()
        self.chats.clear()
        self.conversations.clear()
        self.reading.clear()
        self.sending.clear()
        self.counts.clear()
        if self.recovery:
            self.recovery.close()
            self.recovery = None
        if self.net:
            self.net.socket.close()

    def shutdown(self):
        self.signin.closing.emit()
        self.contacts.closing.emit()
        self.stop()
        self.settings.sync()

    def reset(self, notice, forget=True):
        self.stop()
        if forget:
            try:
                self.credentials.forget(self.net.profile)
            except OSError:
                notice += " No se pudo limpiar la sesión de Windows."
        self.token = ""
        self.replace_network()
        self.names.clear()
        self.presence.clear()
        self.counts.clear()
        self.render()
        self.contacts.notice.clear()
        self.contacts.reason.clear()
        self.contacts.setEnabled(True)
        self.signin.setEnabled(True)
        self.signin.notice.setText(notice)
        self.signin.show()
        self.contacts.hide()
