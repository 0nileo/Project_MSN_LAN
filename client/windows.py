import ctypes
import hashlib
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QSettings, Qt
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from client.views import avatar


def notifications_allowed():
    # QUNS_ACCEPTS_NOTIFICATIONS. Defer on a locked desktop, full screen or error.
    state = ctypes.c_int()
    try:
        result = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
    except AttributeError, OSError:
        return False
    return result == 0 and state.value == 5


def play_sound(kind):
    import winsound

    alias = {
        "connection": "SystemAsterisk",
        "message": "SystemNotification",
        "nudge": "SystemExclamation",
    }
    try:
        winsound.PlaySound(alias[kind], winsound.SND_ALIAS | winsound.SND_ASYNC)
    except RuntimeError:
        # Audio devices can disappear while the chat is running.
        pass


def startup_command():
    if getattr(sys, "frozen", False):
        args = [sys.executable]
    else:
        args = [
            str(Path(sys.executable).with_name("pythonw.exe")),
            "-I",
            str(Path(__file__).resolve().with_name("__main__.py")),
        ]
    return subprocess.list2cmdline(args)


class Startup:
    key = "ProjectMSNLAN"

    def __init__(self, registry):
        self.registry = registry

    def enabled(self):
        return self.registry.value(self.key, "") == startup_command()

    def change(self, enable):
        if self.registry.contains(self.key) and not self.enabled():
            raise OSError("La entrada pertenece a otra instalación.")
        if enable:
            self.registry.setValue(self.key, startup_command())
        elif self.enabled():
            self.registry.remove(self.key)
        self.registry.sync()
        if (
            self.registry.status() != QSettings.Status.NoError
            or self.enabled() != enable
        ):
            raise OSError("Windows no pudo cambiar el inicio automático.")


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
