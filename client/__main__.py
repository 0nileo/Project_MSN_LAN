import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

if __package__ in (None, "") and not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from client.credentials import Credentials
from client.desktop import Desktop
from client.views import avatar
from client.windows import BUBBLE, NotificationAudio, Startup, WindowsShell
from shared.version import VERSION


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("MSN LAN")
    app.setApplicationVersion(VERSION)
    app.setOrganizationName("Project MSN LAN")
    app.setWindowIcon(avatar())
    app.setStyleSheet(Path(__file__).with_name("theme.qss").read_text(encoding="utf-8"))
    if "--self-test" in sys.argv:
        import wave

        from PySide6.QtNetwork import QSslSocket

        from client.emoticons import PACK, image

        if any(
            image(entry["id"], size).isNull()
            for entry in PACK
            for size in (19, 32, 128)
        ):
            return 1

        with wave.open(str(BUBBLE)) as sound:
            if not sound.getnframes():
                return 1

        with TemporaryDirectory() as folder:
            settings = QSettings(
                str(Path(folder) / "client.ini"), QSettings.Format.IniFormat
            )
            desktop = Desktop(settings, Credentials())
            desktop.start()
            if not QSslSocket.supportsSsl() or not desktop.signin.isVisible():
                return 1
            QTimer.singleShot(0, app.quit)
            return app.exec()
    settings = QSettings(
        QSettings.Format.IniFormat,
        QSettings.Scope.UserScope,
        "Project MSN LAN",
        "MSN LAN",
    )
    desktop = Desktop(settings, Credentials())
    audio = NotificationAudio(app)
    desktop.notifications.sound.connect(audio.play)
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
