"""In-process HTTPS server controlled by the local Windows panel."""

import asyncio
import socket
import sqlite3
import ssl
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import uvicorn
from PySide6.QtCore import QLockFile, QThread, Signal

from server.database import connect
from server.main import create_app
from server.retention import retention_days
from shared.lan import validate_host


@dataclass(frozen=True)
class ServerSettings:
    database: Path
    certificate: Path
    key: Path
    host: str
    port: int
    days: int

    def validate(self):
        validate_host(self.host)
        if not 1 <= self.port <= 65535 or self.days < 1:
            raise ValueError("Puerto o retención inválidos.")
        if not all(
            path.is_absolute() for path in (self.database, self.certificate, self.key)
        ):
            raise ValueError("Seleccioná rutas absolutas.")
        if not self.database.parent.is_dir():
            raise ValueError("La carpeta de datos debe existir.")
        if self.database.resolve().drive.startswith("\\\\"):
            raise ValueError("SQLite requiere una carpeta local.")
        if not self.certificate.is_file() or not self.key.is_file():
            raise ValueError("Falta el certificado o la clave privada.")
        if len({p.resolve() for p in (self.database, self.certificate, self.key)}) != 3:
            raise ValueError("Los archivos deben ser diferentes.")


class ServerThread(QThread):
    online = Signal()
    failed = Signal(str)

    def __init__(self, config, create=False):
        super().__init__()
        self.config = config
        self.create = create

    async def serve(self, server, sock):
        task = asyncio.create_task(server.serve(sockets=[sock]))
        while not server.started and not task.done():
            await asyncio.sleep(0.05)
        if server.started:
            self.online.emit()
            while not task.done() and not self.isInterruptionRequested():
                await asyncio.sleep(0.1)
            server.should_exit = True
        await task
        if not server.started:
            raise RuntimeError

    def run(self):
        config = self.config
        try:
            config.validate()
            lock = QLockFile(str(config.database.resolve()) + ".lock")
            lock.setStaleLockTime(0)
            if not lock.tryLock(0):
                self.failed.emit("Base ocupada o sin permiso de escritura.")
                return
            try:
                self.start_server(config)
            finally:
                lock.unlock()
        except ssl.SSLError:
            self.failed.emit(
                "El certificado y la clave TLS no son válidos o no coinciden."
            )
        except sqlite3.Error:
            self.failed.emit("No se pudo abrir o preparar SQLite.")
        except OSError:
            self.failed.emit("Revisá la dirección, puerto, archivos y permisos.")
        except ValueError, RuntimeError, SystemExit:
            self.failed.emit("No se pudo iniciar el servidor. Revisá la configuración.")

    def start_server(self, config):
        if not self.create and not config.database.is_file():
            self.failed.emit(
                "Falta la base configurada. Revisá la ruta o restaurá una copia."
            )
            return
        if self.create and config.database.exists():
            self.failed.emit("La base ya existe. Seleccionala como base existente.")
            return
        with socket.socket() as sock:
            sock.bind((config.host, config.port))
            # Do not allow OpenSSL to prompt for an encrypted key on the GUI process.
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(config.certificate, config.key, password=lambda: "")
            if not self.create:
                uri = config.database.as_uri() + "?mode=ro"
                with closing(sqlite3.connect(uri, uri=True)) as db:
                    if not db.execute("PRAGMA user_version").fetchone()[0]:
                        raise ValueError("Base desconocida.")
                    db.execute("SELECT code_hash, used_at FROM invitations LIMIT 0")
            with connect(config.database):
                pass
            settings = uvicorn.Config(
                create_app(config.database),
                ssl_certfile=str(config.certificate),
                ssl_keyfile=str(config.key),
                proxy_headers=False,
                access_log=False,
                ws="websockets-sansio",
                ws_max_size=65536,
                log_config=None,
            )
            with retention_days.set(config.days):
                asyncio.run(
                    self.serve(uvicorn.Server(settings), sock),
                    loop_factory=asyncio.SelectorEventLoop,
                )
