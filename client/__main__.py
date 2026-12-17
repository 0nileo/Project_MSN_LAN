import sys
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from client.credentials import Credentials
from client.desktop import Desktop
from client.views import avatar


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
    desktop.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
