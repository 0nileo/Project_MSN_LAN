import ctypes
import hashlib
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QUrl
from PySide6.QtMultimedia import QSoundEffect
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from client.views import avatar
from shared.version import PRODUCT, VERSION
from shared.windows_startup import RunEntry, launch_command


def notifications_allowed():
    # QUNS_ACCEPTS_NOTIFICATIONS. Defer on a locked desktop, full screen or error.
    state = ctypes.c_int()
    try:
        result = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
    except AttributeError, OSError:
        return False
    return result == 0 and state.value == 5


BUBBLE = Path(__file__).with_name("resources") / "bubble.wav"


class NotificationAudio(QObject):
    def __init__(self, parent):
        super().__init__(parent)
        self.bubble = QSoundEffect(self)
        self.bubble.setSource(QUrl.fromLocalFile(str(BUBBLE)))

    def play(self, kind):
        if kind == "message":
            if not self.bubble.isPlaying():
                self.bubble.play()
            return
        play_sound(kind)


def play_sound(kind):
    import winsound

    alias = {
        "connection": "SystemAsterisk",
        "nudge": "SystemExclamation",
    }
    try:
        winsound.PlaySound(alias[kind], winsound.SND_ALIAS | winsound.SND_ASYNC)
    except RuntimeError:
        # Audio devices can disappear while the chat is running.
        pass


def startup_command():
    return launch_command(Path(__file__).with_name("__main__.py"))


class Startup(RunEntry):
    def __init__(self, registry):
        super().__init__(registry, "ProjectMSNLAN", startup_command())


class WindowsShell(QObject):
    def __init__(self, desktop, startup, tray):
        super().__init__(desktop)
        self.desktop = desktop
        self.startup = startup
        self.tray = tray
        self.quitting = False
        self.menu = QMenu()
        self.menu.addAction("Abrir MSN LAN", self.show_main)
        self.auto = self.menu.addAction("Iniciar con Windows")
        self.auto.setCheckable(True)
        self.auto.setChecked(startup.enabled())
        self.auto.triggered.connect(self.toggle_startup)
        self.menu.addAction("Acerca de", self.about)
        self.menu.addSeparator()
        self.menu.addAction("Salir", self.quit)
        for main in (desktop.signin, desktop.contacts):
            main.installEventFilter(self)
            main.options.setMenu(self.menu)
            main.options.show()
        if tray:
            tray.setIcon(avatar())
            tray.setToolTip("MSN LAN")
            tray.setContextMenu(self.menu)
            tray.activated.connect(self.activated)
            tray.show()

    def about(self):
        parent = self.desktop.contacts
        if not parent.isVisible():
            parent = self.desktop.signin
        QMessageBox.about(
            parent, "Acerca de", f"{PRODUCT} · Cliente\nVersión v{VERSION}"
        )

    def toggle_startup(self, enabled):
        try:
            self.startup.change(enabled)
        except OSError as error:
            self.auto.setChecked(self.startup.enabled())
            QMessageBox.warning(None, "Inicio automático", str(error))

    def activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_main()

    def show_main(self):
        view = self.desktop.contacts if self.desktop.recovery else self.desktop.signin
        view.showNormal()
        view.raise_()
        view.activateWindow()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Close and not self.quitting:
            event.ignore()
            watched.closing.emit()
            if self.tray:
                watched.hide()
            else:
                watched.showMinimized()
            return True
        return False

    def quit(self):
        self.quitting = True
        if self.tray:
            self.tray.hide()
        QApplication.quit()


def remember_geometry(settings, view, key):
    name = "geometry/" + hashlib.sha256(key.encode()).hexdigest()
    saved = settings.value(name)
    if saved:
        view.restoreGeometry(saved)
        view.setWindowState(view.windowState() & ~Qt.WindowState.WindowMinimized)
        if not any(
            screen.availableGeometry().contains(view.frameGeometry().center())
            for screen in QApplication.screens()
        ):
            area = QApplication.primaryScreen().availableGeometry()
            view.resize(view.size().boundedTo(area.size()))
            view.move(area.center() - view.rect().center())

    def save():
        settings.setValue(name, view.saveGeometry())

    view.closing.connect(save)
