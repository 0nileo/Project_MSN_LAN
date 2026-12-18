import sys
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from client.credentials import Credentials
from client.desktop import Desktop
from client.views import avatar
from client.windows import Startup, WindowsShell, play_sound


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("MSN LAN")
    app.setOrganizationName("Project MSN LAN")
    app.setWindowIcon(avatar())
    app.setStyleSheet(Path(__file__).with_name("theme.qss").read_text(encoding="utf-8"))
    settings = QSettings(
        QSettings.Format.IniFormat,
        QSettings.Scope.UserScope,
        "Project MSN LAN",
        "MSN LAN",
    )
    desktop = Desktop(settings, Credentials())
    desktop.notifications.sound.connect(play_sound)
    registry = QSettings(
        r"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run",
        QSettings.Format.NativeFormat,
    )
    tray = QSystemTrayIcon(app) if QSystemTrayIcon.isSystemTrayAvailable() else None
    app.setQuitOnLastWindowClosed(False)
    shell = WindowsShell(desktop, Startup(registry), tray)
    app.aboutToQuit.connect(desktop.shutdown)
    desktop.start()
    result = app.exec()
    shell.menu.close()
    return result


if __name__ == "__main__":
    sys.exit(main())
