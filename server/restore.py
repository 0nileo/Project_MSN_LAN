"""Offline restore to a new directory. Only use trusted local snapshots."""

import argparse
import re
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from server.avatars import avatar_path
from server.backups import check_database
from server.database import SCHEMA_VERSION, connect
from server.identity import usable_password_hash
from server.retention import cleanup
from shared.avatars import AVATAR_BYTES, decode_avatar


def schema(db: sqlite3.Connection) -> dict:
    return dict(
        db.execute(
            "SELECT name, sql FROM sqlite_schema "
            "WHERE sql IS NOT NULL AND name NOT GLOB 'sqlite_*'"
        )
    )


def verify_database(db: sqlite3.Connection):
    db.execute("PRAGMA trusted_schema = OFF")
    if db.execute("PRAGMA user_version").fetchone() != (SCHEMA_VERSION,):
        raise ValueError("Versión de base incompatible.")
    with connect(Path(":memory:")) as reference:
        if schema(db) != schema(reference):
            raise ValueError("Esquema de base inesperado.")
    check_database(db)


def current_passwords(current: Path | None) -> dict:
    if current is None:
        return {}
    uri = current.resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("BEGIN")
        verify_database(db)
        rows = db.execute("SELECT id, login, account_key, password_hash FROM users")
        return {
            (uid, login, key): hashed
            for uid, login, key, hashed in rows
            if isinstance(key, bytes)
            and len(key) == 16
            and usable_password_hash(hashed)
        }


def unpack(archive: ZipFile, database: Path):
    names = set()
    for member in archive.infolist():
        name = member.filename
        if (
            name != member.orig_filename
            or name in names
            or member.compress_type != ZIP_STORED
            or member.compress_size != member.file_size
            or member.flag_bits & 1
        ):
            raise ValueError("Entrada de backup no válida.")
        names.add(name)
        if name == "server.sqlite":
            with archive.open(member) as source, database.open("xb") as output:
                shutil.copyfileobj(source, output)
        elif match := re.fullmatch(r"avatars/([a-f0-9]{32})\.webp", name):
            if member.file_size > AVATAR_BYTES:
                raise ValueError("Avatar demasiado grande.")
            data = archive.read(member)
            with decode_avatar(data):
                path = avatar_path(database, match[1])
                path.parent.mkdir(mode=0o700, exist_ok=True)
                path.write_bytes(data)
        else:
            raise ValueError("Archivo inesperado en el backup.")
    if "server.sqlite" not in names:
        raise ValueError("Falta la base de datos.")
    return names - {"server.sqlite"}


def prepare(database: Path, avatars: set[str], current: Path | None) -> list[str]:
    with closing(sqlite3.connect(database)) as raw:
        raw.execute("PRAGMA trusted_schema = OFF")
        version = raw.execute("PRAGMA user_version").fetchone()[0]
        if version not in (10, SCHEMA_VERSION):
            raise ValueError("Backup de versión incompatible.")
        if raw.execute(
            "SELECT 1 FROM sqlite_schema WHERE type IN ('trigger','view')"
        ).fetchone():
            raise ValueError("Objetos inesperados en el backup.")
    passwords = current_passwords(current) if version == SCHEMA_VERSION else {}
    pending = []
    with connect(database) as db:
        verify_database(db)
        if db.execute(
            """SELECT 1 FROM users WHERE typeof(login) != 'text'
               OR typeof(account_key) != 'blob' OR length(account_key) != 16
               OR (avatar_version IS NOT NULL AND typeof(avatar_version) != 'text')"""
        ).fetchone():
            raise ValueError("Identidad de cuenta no válida.")
        expected = {
            "avatars/" + avatar_path(database, version_id).name
            for (version_id,) in db.execute(
                "SELECT avatar_version FROM users WHERE avatar_version IS NOT NULL"
            )
        }
        if expected != avatars:
            raise ValueError("Los avatares no coinciden con la base.")
        with db:
            db.execute("DELETE FROM sessions")
            db.execute("DELETE FROM invitations")
            db.execute("DELETE FROM recovery_codes")
            accounts = db.execute("SELECT id, login, account_key FROM users").fetchall()
            for uid, login, key in accounts:
                hashed = passwords.get((uid, login, key), "")
                if not hashed:
                    pending.append(login)
                db.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?", (hashed, uid)
                )
    cleanup(database)
    with connect(database) as db:
        db.execute("VACUUM")
        check_database(db)
    return sorted(pending)


def restore(backup: Path, destination: Path, current: Path | None = None) -> list[str]:
    """Return accounts needing a code. Never replace a running server's files."""
    if destination.exists() or destination.is_symlink() or destination.is_junction():
        raise FileExistsError("El destino ya existe.")
    with TemporaryDirectory(dir=destination.parent) as scratch:
        stage = Path(scratch) / "restored"
        stage.mkdir(mode=0o700)
        database = stage / "server.sqlite"
        with ZipFile(backup) as archive:
            avatars = unpack(archive, database)
        pending = prepare(database, avatars, current)
        stage.rename(destination)
    return pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--current", type=Path)
    source.add_argument("--without-current", action="store_true")
    args = parser.parse_args()
    try:
        pending = restore(args.backup, args.destination, args.current)
    except OSError, sqlite3.Error, ValueError, BadZipFile:
        parser.error("Verificá backup, base vigente, destino nuevo y permisos.")
    print("Restauración completa. Cuentas pendientes de código:", len(pending))
    for login in pending:
        print(ascii(login))


if __name__ == "__main__":
    main()
