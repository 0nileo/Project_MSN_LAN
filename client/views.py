from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from client.groups import GroupList

STATES = {
    "online": "Online",
    "away": "Ausente",
    "busy": "No disponible",
    "offline": "Desconectado",
}
COLORS = {
    "online": "#279542",
    "away": "#db8613",
    "busy": "#cc424d",
    "offline": "#8297ac",
}


def avatar(status="online") -> QIcon:
    image = QPixmap(64, 64)
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(2, 2, 60, 60)
        painter.setBrush(QColor(COLORS[status]))
        painter.drawRoundedRect(12, 34, 40, 21, 10, 10)
        painter.drawEllipse(20, 8, 24, 24)
    return QIcon(image)


def label(text="", name=""):
    view = QLabel(text)
    view.setTextFormat(Qt.TextFormat.PlainText)
    view.setObjectName(name)
    view.setWordWrap(True)
    return view


class Shell(QWidget):
    closing = Signal()

    def __init__(self, title):
        super().__init__()
        self.setWindowTitle(title + " · MSN LAN")
        self.setWindowIcon(avatar())
        self.setObjectName("shell")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(18, 18, 18, 16)
        self.column.setSpacing(9)
        header = QHBoxLayout()
        self.picture = label()
        self.picture.setPixmap(avatar().pixmap(50, 50))
        self.title = label(title, "brand")
        header.addWidget(self.picture)
        header.addWidget(self.title, 1)
        self.options = QPushButton("Menú")
        self.options.hide()
        header.addWidget(self.options)
        self.column.addLayout(header)
        self.notice = label("", "notice")

    def closeEvent(self, event):
        self.closing.emit()
        super().closeEvent(event)


class SignIn(Shell):
    def __init__(self):
        super().__init__("MSN LAN")
        self.setMinimumWidth(340)
        self.resize(360, 450)
        self.server = label("Importá el archivo de conexión para empezar.", "hint")
        self.choose = QPushButton("Importar conexión…")
        self.name = QLineEdit()
        self.name.setMaxLength(64)
        self.password = QLineEdit()
        self.password.setMaxLength(256)
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.invitation = QLineEdit()
        self.invitation.setPlaceholderText("Código de invitación")
        self.invitation.setEchoMode(QLineEdit.EchoMode.Password)
        self.remember = QCheckBox("Recordar sesión en este equipo")
        self.submit = QPushButton("Iniciar sesión")
        self.submit.setObjectName("primary")
        self.toggle = QPushButton("Crear una cuenta")
        self.toggle.setCheckable(True)
        self.recover = QPushButton("Recuperar cuenta restaurada")
        self.recover.setCheckable(True)
        self.toggle.toggled.connect(self.update_mode)
        self.recover.toggled.connect(self.update_mode)
        self.password_title = label("Contraseña")
        self.confirm = QLineEdit()
        self.confirm.setPlaceholderText("Repetí la nueva contraseña")
        self.confirm.setMaxLength(256)
        self.confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm.returnPressed.connect(self.submit.click)
        self.password.returnPressed.connect(self.submit.click)
        self.invitation.returnPressed.connect(self.submit.click)
        for item in [
            self.server,
            self.choose,
            label("Usuario"),
            self.name,
            self.password_title,
            self.password,
            self.confirm,
            self.invitation,
            self.remember,
            self.notice,
            self.submit,
            self.toggle,
            self.recover,
        ]:
            self.column.addWidget(item)
        self.update_mode()

    def update_mode(self):
        registering = self.toggle.isChecked()
        recovering = self.recover.isChecked()
        self.invitation.setVisible(registering or recovering)
        self.invitation.setPlaceholderText(
            "Código de recuperación" if recovering else "Código de invitación"
        )
        self.password_title.setText("Nueva contraseña" if recovering else "Contraseña")
        self.confirm.setVisible(recovering)
        self.remember.setVisible(not (registering or recovering))
        self.submit.setText("Registrarme" if registering else "Iniciar sesión")
        if recovering:
            self.submit.setText("Establecer contraseña")
        self.toggle.setVisible(not recovering)
        self.toggle.setText("Volver al inicio" if registering else "Crear una cuenta")
        self.recover.setVisible(not registering)
        self.recover.setText(
            "Volver al inicio" if recovering else "Recuperar cuenta restaurada"
        )
        self.notice.clear()
        self.password.clear()
        self.confirm.clear()
        self.invitation.clear()


class ProfileDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Mi perfil")
        self.setMinimumWidth(350)
        self.account = label("", "hint")
        self.photo = label()
        self.photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.choose_avatar = QPushButton("Cambiar avatar…")
        self.remove_avatar = QPushButton("Usar avatar predeterminado")
        self.display = QLineEdit()
        self.display.setMaxLength(64)
        self.message = QLineEdit()
        self.message.setMaxLength(160)
        self.message.setPlaceholderText("Opcional")
        self.notice = label("", "notice")
        self.save = QPushButton("Guardar perfil")
        self.save.setObjectName("primary")
        self.column = QVBoxLayout(self)
        for item in (
            self.account,
            self.photo,
            self.choose_avatar,
            self.remove_avatar,
            label("El cambio de avatar se aplica al confirmar el recorte.", "hint"),
            label("Nombre visible"),
            self.display,
            label("Mensaje personal"),
            self.message,
            self.notice,
            self.save,
        ):
            self.column.addWidget(item)


class PasswordDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Cambiar contraseña")
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setMinimumWidth(340)
        column = QVBoxLayout(self)
        self.current = QLineEdit()
        self.new = QLineEdit()
        self.repeat = QLineEdit()
        for title, field in (
            ("Contraseña actual", self.current),
            ("Nueva contraseña", self.new),
            ("Repetir nueva contraseña", self.repeat),
        ):
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setMaxLength(256)
            column.addWidget(label(title))
            column.addWidget(field)
        self.notice = label("", "notice")
        self.save = QPushButton("Guardar y continuar")
        self.save.setObjectName("primary")
        column.addWidget(self.notice)
        column.addWidget(self.save)
        self.finished.connect(self.clear)

    def clear(self):
        for field in (self.current, self.new, self.repeat):
            field.clear()
        self.notice.clear()


class Contacts(Shell):
    def __init__(self):
        super().__init__("Contactos")
        self.resize(340, 500)
        self.status = QComboBox()
        for state in ("online", "away", "busy"):
            self.status.addItem(avatar(state), STATES[state], state)
        self.reason = QLineEdit()
        self.reason.setPlaceholderText("Motivo opcional · Enter para aplicar")
        self.reason.setMaxLength(100)
        self.reason.hide()
        self.counter = label("", "hint")
        self.people = GroupList()
        self.groups = QPushButton("Grupos…")
        self.groups.clicked.connect(
            lambda: self.people.show_menu(
                self.groups.mapToGlobal(self.groups.rect().bottomLeft())
            )
        )
        self.profile = QPushButton("Mi perfil…")
        self.personal = label("", "hint")
        self.password = QPushButton("Cambiar contraseña…")
        self.alerts = QPushButton("Avisos")
        self.logout = QPushButton("Cerrar sesión")
        for item in [
            self.personal,
            self.status,
            self.reason,
            self.counter,
            self.people,
            self.groups,
            self.notice,
            self.profile,
            self.alerts,
            self.password,
            self.logout,
        ]:
            self.column.addWidget(item)

    def render(self, names, presence, counts, profiles, icons):
        contacts = {}
        online = 0
        for name in sorted(names, key=lambda n: (n not in presence, n)):
            info = presence.get(name, {})
            state = info.get("status", "offline")
            online += state != "offline"
            count = counts.get(name, 0)
            profile = profiles.get(name, {})
            display = profile.get("display_name", name)
            text = name if display == name else f"{display} ({name})"
            text += f"  ({count})" if count else ""
            text += "  ·  " + STATES[state]
            if info.get("reason"):
                text += " — " + info["reason"]
            if profile.get("personal_message"):
                text += "\n" + profile["personal_message"]
            contacts[name] = (icons.get(name) or avatar(state), text)
        self.people.populate(contacts, presence)
        title = "Contactos" if self.people.groups else "Sin agrupar"
        self.counter.setText(f"{title}   {online} de {len(names)} conectados")
