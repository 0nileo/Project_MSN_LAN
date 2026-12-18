"""Local-only server console for Windows."""

import sys
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QSettings, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

if __package__ in (None, "") and not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server.admin_tasks import AdminTask
from server.control import ServerSettings, ServerThread
from shared.version import PRODUCT, VERSION
from shared.windows_startup import RunEntry, launch_command


class AdminPanel(QWidget):
    closed = Signal()

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.worker = None
        self.task = None
        self.exiting = False
        self.tray = None
        self.auto = None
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
        self.about = QPushButton("Acerca de")
        self.about.clicked.connect(
            lambda: QMessageBox.about(
                self, "Acerca de", f"{PRODUCT} · Servidor\nVersión v{VERSION}"
            )
        )
        controls.addWidget(self.about)
        self.column.addLayout(controls)
        self.invite = QPushButton("Crear invitación")
        self.recover = QPushButton("Emitir código…")
        self.backup = QPushButton("Crear backup")
        self.restore = QPushButton("Restaurar…")
        self.invite.clicked.connect(lambda: self.run_task("invitation"))
        self.recover.clicked.connect(self.issue_code)
        self.backup.clicked.connect(lambda: self.run_task("backup"))
        self.restore.clicked.connect(self.choose_restore)
        actions = QHBoxLayout()
        for button in (self.invite, self.recover, self.backup, self.restore):
            actions.addWidget(button)
        self.column.addLayout(actions)
        self.result = QLabel()
        self.result.setTextFormat(Qt.TextFormat.PlainText)
        self.result.setWordWrap(True)
        self.result.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.column.addWidget(self.result)
        self.secret = QLineEdit()
        self.secret.setReadOnly(True)
        self.reveal = QPushButton("Mostrar")
        self.reveal.setCheckable(True)
        self.reveal.toggled.connect(self.toggle_secret)
        code_row = QHBoxLayout()
        code_row.addWidget(self.secret)
        code_row.addWidget(self.reveal)
        self.column.addLayout(code_row)
        self.expire = QTimer(self, interval=60000, singleShot=True)
        self.expire.timeout.connect(self.clear_secret)
        self.clear_secret()
        self.update_actions()

    def attach_startup(self, registry):
        self.startup = RunEntry(
            registry,
            "ProjectMSNLANServer",
            launch_command(Path(__file__), "--background"),
        )
        self.auto = QCheckBox("Iniciar el servidor al entrar en Windows")
        self.auto.setToolTip("Usa la última configuración iniciada correctamente.")
        self.auto.setChecked(self.startup.enabled())
        self.auto.setEnabled(self.auto.isChecked() or self.has_saved_config())
        self.auto.clicked.connect(self.toggle_startup)
        self.column.addWidget(self.auto)

    def has_saved_config(self):
        try:
            port = int(self.settings.value("port", ""))
            days = int(self.settings.value("days", ""))
        except TypeError, ValueError:
            return False
        return (
            self.settings.status() == QSettings.Status.NoError
            and 1 <= port <= self.port.maximum()
            and 1 <= days <= self.days.maximum()
            and all(self.settings.value(name) for name in (*self.paths, "host"))
        )

    def toggle_startup(self, enabled):
        try:
            self.startup.change(enabled)
        except OSError as error:
            self.auto.setChecked(self.startup.enabled())
            self.result.setText(str(error))
        else:
            self.result.setText(
                "Se iniciará con la última configuración guardada."
                if enabled
                else "Inicio automático desactivado."
            )
        self.auto.setEnabled(self.auto.isChecked() or self.has_saved_config())

    def launch(self, background):
        if background and self.auto is not None and self.auto.isChecked():
            if self.has_saved_config():
                self.start_server()
            else:
                self.status.setText("Configuración incompleta. Revisá el servidor.")
        if not self.worker or not self.tray:
            self.show()

    def attach_tray(self, tray):
        self.tray = tray
        self.menu = QMenu(self)
        self.menu.addAction("Abrir administración", self.show_panel)
        self.menu.addAction("Detener y salir", self.quit_server)
        button = QPushButton("Opciones del servidor")
        button.setMenu(self.menu)
        self.column.addWidget(button)
        self.setWindowIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        )
        tray.setIcon(self.windowIcon())
        tray.setContextMenu(self.menu)
        tray.setToolTip(self.status.text())
        tray.activated.connect(self.tray_clicked)
        tray.show()

    def tray_clicked(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_panel()

    def show_panel(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_server(self):
        self.exiting = True
        self.close()

    def toggle_secret(self, visible):
        self.reveal.setText("Ocultar" if visible else "Mostrar")
        self.secret.setEchoMode(
            QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
        )

    def clear_secret(self):
        self.expire.stop()
        self.secret.clear()
        self.reveal.setChecked(False)
        self.toggle_secret(False)
        self.secret.hide()
        self.reveal.hide()

    def update_actions(self):
        online = self.stop_button.isEnabled() and self.task is None
        for button in (self.invite, self.recover, self.backup):
            button.setEnabled(online)
        self.restore.setEnabled(self.worker is None and self.task is None)

    def issue_code(self):
        login, ok = QInputDialog.getText(
            self,
            "Recuperación tras restaurar",
            "Usuario verificado por el administrador",
        )
        if ok and login.strip():
            self.run_task("recovery", login=login.strip())

    def choose_restore(self):
        backup, _ = QFileDialog.getOpenFileName(
            self, "Backup local confiable", "", "Backup (*.zip)"
        )
        if not backup:
            return
        parent = QFileDialog.getExistingDirectory(self, "Carpeta privada de destino")
        if not parent:
            return
        dest = Path(parent) / datetime.now().strftime("restaurado-%Y%m%d-%H%M%S")
        cfg = self.config()
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Restaurar en carpeta nueva")
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(
            f"Destino · {dest}\nRetención · {cfg.days} días, incluidos no leídos.\n"
            f"Base actual · {cfg.database}\n\n"
            "Usá la base actual solo si está vigente y detenida. Sin ella, todas "
            "las cuentas requerirán código. La base original quedará intacta."
        )
        use = dialog.addButton("Usar base vigente", QMessageBox.ButtonRole.AcceptRole)
        use.setEnabled(not self.create and cfg.database.is_file())
        lost = dialog.addButton("Sin base vigente", QMessageBox.ButtonRole.ActionRole)
        cancel = dialog.addButton(QMessageBox.StandardButton.Cancel)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        if dialog.clickedButton() in (use, lost):
            self.run_task(
                "restore",
                backup=Path(backup),
                destination=dest,
                current=cfg.database if dialog.clickedButton() == use else None,
                days=cfg.days,
            )

    def run_task(self, kind, **options):
        if self.task or self.exiting:
            return
        if kind == "restore":
            if self.worker:
                return
        elif not self.stop_button.isEnabled():
            return
        self.clear_secret()
        self.result.setText("Procesando…")
        self.task = AdminTask(kind, self.config().database, **options)
        self.task.finished.connect(self.task_finished)
        self.form.setEnabled(False)
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(False)
        self.update_actions()
        self.task.start()

    def task_finished(self):
        task = self.task
        self.task = None
        self.result.setText(task.error or task.message)
        if not task.error and task.kind == "restore":
            self.paths["database"].setText(
                str(task.options["destination"] / "server.sqlite")
            )
            self.create = False
        if task.code and self.isVisible() and not self.exiting:
            self.secret.setText(task.code)
            self.secret.show()
            self.reveal.show()
            self.expire.start()
        task.code = ""
        task.deleteLater()
        self.form.setEnabled(self.worker is None)
        self.start_button.setEnabled(self.worker is None)
        self.stop_button.setEnabled(self.worker is not None)
        self.update_actions()
        if self.exiting:
            self.close()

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
        if self.worker or self.task:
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
        self.update_actions()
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
        elif self.auto is not None:
            self.auto.setEnabled(True)
        if self.tray:
            self.tray.setToolTip(self.status.text())
        self.stop_button.setEnabled(True)
        self.update_actions()

    def stop_server(self):
        self.clear_secret()
        if self.worker:
            self.status.setText("Deteniendo servidor…")
            self.stop_button.setEnabled(False)
            self.update_actions()
            self.worker.requestInterruption()

    def finished(self):
        self.clear_secret()
        self.worker.deleteLater()
        self.worker = None
        self.start_button.setEnabled(self.task is None)
        self.stop_button.setEnabled(False)
        self.form.setEnabled(self.task is None)
        self.update_actions()
        if self.status.text().startswith(("Deteniendo", "Servidor activo")):
            self.status.setText("Servidor detenido")
        elif not self.exiting:
            self.show()
        if self.tray:
            self.tray.setToolTip(self.status.text())
        if self.exiting:
            self.close()

    def closeEvent(self, event):
        self.clear_secret()
        if self.tray and not self.exiting:
            self.hide()
            event.ignore()
        elif self.task:
            self.exiting = True
            event.ignore()
        elif self.worker:
            self.exiting = True
            self.stop_server()
            event.ignore()
        else:
            if self.tray:
                self.tray.hide()
            super().closeEvent(event)
            self.closed.emit()


def main():
    app = QApplication(sys.argv)
    app.setApplicationVersion(VERSION)
    if "--self-test" in sys.argv:
        import uvicorn

        from server.main import create_app

        with TemporaryDirectory() as folder:
            settings = QSettings(
                str(Path(folder) / "server.ini"), QSettings.Format.IniFormat
            )
            panel = AdminPanel(settings)
            panel.show()
            config = uvicorn.Config(
                create_app(Path(folder) / "test.sqlite"),
                ws="websockets-sansio",
                log_config=None,
            )
            config.load()
            if not panel.isVisible() or not config.ws_protocol_class:
                sys.exit(1)
            QTimer.singleShot(0, app.quit)
            sys.exit(app.exec())
    settings = QSettings(
        QSettings.Format.IniFormat,
        QSettings.Scope.UserScope,
        "Project MSN LAN",
        "Server",
    )
    panel = AdminPanel(settings)
    app.setQuitOnLastWindowClosed(False)
    panel.closed.connect(app.quit)
    registry = QSettings(
        r"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run",
        QSettings.Format.NativeFormat,
    )
    registry.setFallbacksEnabled(False)
    panel.attach_startup(registry)
    if QSystemTrayIcon.isSystemTrayAvailable():
        panel.attach_tray(QSystemTrayIcon(panel))
    panel.launch("--background" in sys.argv)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
