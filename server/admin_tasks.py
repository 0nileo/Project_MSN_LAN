"""Local maintenance runs off the Qt event loop."""

import sqlite3
from pathlib import Path
from zipfile import BadZipFile

from PySide6.QtCore import QLockFile, QThread

from server.backups import create_backup
from server.database import connect
from server.identity import issue_recovery_code
from server.invitations import issue_invitation
from server.restore import restore
from server.retention import retention_days


def restore_offline(backup: Path, destination: Path, current: Path | None, days: int):
    lock = None
    if current:
        lock = QLockFile(str(current.resolve(strict=True)) + ".lock")
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            raise OSError("Base en uso")
    try:
        with retention_days.set(days):
            return restore(backup, destination, current)
    finally:
        if lock:
            lock.unlock()


class AdminTask(QThread):
    def __init__(self, kind, database, **options):
        super().__init__()
        self.kind = kind
        self.database = database
        self.options = options
        self.error = "Operación interrumpida."
        self.message = ""
        self.code = ""

    def run(self):
        try:
            if self.kind == "restore":
                pending = restore_offline(**self.options)
                names = ", ".join(pending) or "ninguna"
                self.message = (
                    f"Copia restaurada. Cuentas pendientes de código · {names}"
                )
            elif not self.database.is_file():
                raise FileNotFoundError
            elif self.kind == "backup":
                path = create_backup(self.database)
                self.message = f"Copia verificada · {path}"
            elif self.kind == "invitation":
                with connect(self.database) as db:
                    self.code = issue_invitation(db)
                self.message = "Invitación de un uso · válida por 24 horas"
            elif self.kind == "recovery":
                with connect(self.database) as db:
                    self.code = issue_recovery_code(db, self.options["login"])
                self.message = "Código de un uso · válido por una hora"
            else:
                raise ValueError
            self.error = ""
        except OSError, sqlite3.Error, ValueError, BadZipFile, RuntimeError:
            self.error = {
                "restore": "Revisá backup, base vigente, destino y permisos.",
                "recovery": "Verificá que la cuenta esté pendiente de recuperación.",
            }.get(self.kind, "No se pudo completar la operación local.")
