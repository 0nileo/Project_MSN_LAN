"""Local-only server console for Windows."""

import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from server.control import ServerSettings, ServerThread


class AdminPanel(QWidget):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.worker = None
        self.exiting = False
        self.create = False
        self.setWindowTitle("MSN LAN · Administración local")
        self.setMinimumWidth(520)
        self.column = QVBoxLayout(self)
        self.status = QLabel("Servidor detenido")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.column.addWidget(self.status)
        self.form = QWidget()
        self.column.addWidget(self.form)
        fields = QFormLayout(self.form)
        self.host = QLineEdit(settings.value("host", "127.0.0.1"))
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(settings.value("port", 8443, type=int))
        self.days = QSpinBox()
        self.days.setRange(1, 2147483647)
        self.days.setValue(settings.value("days", 30, type=int))
        fields.addRow("IPv4 de la LAN", self.host)
        fields.addRow("Puerto HTTPS/WSS", self.port)
        fields.addRow("Retención en días", self.days)
        self.paths = {}
        for key, title in (
            ("database", "Base SQLite"),
            ("certificate", "Certificado TLS"),
            ("key", "Clave privada TLS"),
        ):
            path = QLineEdit(settings.value(key, ""))
            path.setReadOnly(True)
            self.paths[key] = path
            row = QHBoxLayout()
            row.addWidget(path)
            select = QPushButton("Elegir…")
            select.clicked.connect(lambda checked, name=key: self.choose(name))
            row.addWidget(select)
            if key == "database":
                new = QPushButton("Nueva…")
                new.clicked.connect(self.new_database)
                row.addWidget(new)
            fields.addRow(title, row)
        self.column.addWidget(QLabel("La retención también elimina mensajes sin leer."))
        self.start_button = QPushButton("Iniciar servidor")
        self.stop_button = QPushButton("Detener servidor")
        self.stop_button.setEnabled(False)
        self.start_button.clicked.connect(self.start_server)
        self.stop_button.clicked.connect(self.stop_server)
        controls = QHBoxLayout()
        controls.addWidget(self.start_button)
        controls.addWidget(self.stop_button)
        self.column.addLayout(controls)

    def choose(self, name):
        path, _ = QFileDialog.getOpenFileName(self, "Elegir archivo")
        if path:
            self.paths[name].setText(path)
            if name == "database":
                self.create = False

    def new_database(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Base nueva", "", "SQLite (*.sqlite)"
        )
        if path:
            self.paths["database"].setText(path)
            self.create = True

    def config(self):
        return ServerSettings(
            host=self.host.text().strip(),
            port=self.port.value(),
            days=self.days.value(),
            **{name: Path(view.text()) for name, view in self.paths.items()},
        )

    def start_server(self):
        if self.worker:
            return
        config = self.config()
        try:
            config.validate()
        except ValueError, OSError:
            self.status.setText(
                "Revisá la IPv4 privada, el puerto y las rutas de archivos."
            )
            return
        if not self.create and (
            str(config.database) != self.settings.value("database")
            or config.days < self.settings.value("days", 30, type=int)
        ):
            answer = QMessageBox.question(
                self,
                "Confirmar retención",
                f"Al iniciar se purgarán los mensajes con {config.days} días o más, "
                "incluidos los no leídos. ¿Continuar?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.form.setEnabled(False)
        self.start_button.setEnabled(False)
        self.status.setText("Iniciando servidor…")
        self.worker = ServerThread(config, self.create)
        self.worker.online.connect(self.online)
        self.worker.failed.connect(self.status.setText)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def online(self):
        cfg = self.worker.config
        self.create = False
        for name, value in vars(cfg).items():
            self.settings.setValue(name, str(value))
        self.settings.sync()
        self.status.setText(f"Servidor activo · https://{cfg.host}:{cfg.port}")
        if self.settings.status() != QSettings.Status.NoError:
            self.status.setText("Servidor activo. No se pudo guardar la configuración.")
        self.stop_button.setEnabled(True)

    def stop_server(self):
        if self.worker:
            self.status.setText("Deteniendo servidor…")
            self.stop_button.setEnabled(False)
            self.worker.requestInterruption()

    def finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.form.setEnabled(True)
        if self.status.text().startswith(("Deteniendo", "Servidor activo")):
            self.status.setText("Servidor detenido")
        if self.exiting:
            self.close()

    def closeEvent(self, event):
        if self.worker:
            self.exiting = True
            self.stop_server()
            event.ignore()
        else:
            super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    settings = QSettings(
        QSettings.Format.IniFormat,
        QSettings.Scope.UserScope,
        "Project MSN LAN",
        "Server",
    )
    panel = AdminPanel(settings)
    panel.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
