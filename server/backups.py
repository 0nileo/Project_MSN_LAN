"""Local snapshots for the single-worker server."""

import asyncio
import logging
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from zipfile import BadZipFile, ZipFile

from server.avatars import avatar_cleanup, avatar_path
from server.database import connect
from server.retention import DAY
from shared.avatars import AVATAR_BYTES, decode_avatar

_writer = Lock()
_filename = re.compile(r"msn-[0-9]{20}\.zip")


def backup_directory(database: Path) -> Path:
    root = database.parent / "backups"
    folder = root / database.name
    for path in (root, folder):
        if path.is_symlink() or path.is_junction():
            raise OSError("Unsafe backup directory")
    return folder


def snapshots(database: Path) -> list[Path]:
    folder = backup_directory(database)
    if not folder.exists():
        return []
    return sorted(
        path
        for path in folder.iterdir()
        if _filename.fullmatch(path.name) and not path.is_symlink() and path.is_file()
    )


def check_database(db: sqlite3.Connection):
    if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
        raise ValueError("Invalid SQLite snapshot")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Broken foreign key")


def write_snapshot(database: Path, directory: Path) -> Path:
    archive = directory / "snapshot.zip"
    snapshot = directory / "server.sqlite"
    with ZipFile(archive, "x") as output:
        with closing(sqlite3.connect(snapshot)) as target:
            with avatar_cleanup:
                with connect(database) as source:
                    source.backup(target, pages=256)
                # The archive contains one standalone database, never WAL sidecars.
                mode = target.execute("PRAGMA journal_mode=DELETE").fetchone()
                if mode != ("delete",):
                    raise sqlite3.OperationalError("Cannot prepare standalone snapshot")
                for (version,) in target.execute(
                    "SELECT DISTINCT avatar_version FROM users "
                    "WHERE avatar_version IS NOT NULL"
                ):
                    path = avatar_path(database, version)
                    if (
                        path.is_symlink()
                        or path.parent.is_symlink()
                        or path.parent.is_junction()
                    ):
                        raise ValueError("Unsafe avatar")
                    with path.open("rb") as stream:
                        data = stream.read(AVATAR_BYTES + 1)
                    with decode_avatar(data):
                        output.writestr(f"avatars/{path.name}", data)
            # Never reactivate a token or an invitation after a restore.
            with target:
                target.execute("DELETE FROM sessions")
                target.execute("DELETE FROM invitations")
                target.execute("DELETE FROM recovery_codes")
                target.execute("UPDATE users SET password_hash = ''")
            target.execute("VACUUM")
            check_database(target)
        output.write(snapshot, "server.sqlite")
    with ZipFile(archive) as check:
        if check.testzip() is not None:
            raise BadZipFile("Corrupt snapshot")
    return archive


def create_backup(database: Path) -> Path:
    with _writer:
        if not database.is_file():
            raise FileNotFoundError("No server database")
        folder = backup_directory(database)
        folder.parent.mkdir(mode=0o700, exist_ok=True)
        folder.mkdir(mode=0o700, exist_ok=True)
        previous = snapshots(database)
        stamp = time.time_ns()
        if previous:
            stamp = max(stamp, int(previous[-1].stem[4:]) + 1)
        destination = folder / f"msn-{stamp:020d}.zip"
        with TemporaryDirectory(dir=folder) as temporary:
            archive = write_snapshot(database, Path(temporary))
            archive.rename(destination)
        for old in previous[:-2]:
            old.unlink()
        return destination


def backup_if_due(database: Path) -> float:
    if not database.exists():
        return 60
    with _writer:
        previous = snapshots(database)
        # Retry a rotation interrupted after a successful rename.
        for old in previous[:-3]:
            old.unlink()
    if previous:
        age = time.time() - previous[-1].stat().st_mtime
        if 0 <= age < DAY:
            return DAY - age
    create_backup(database)
    return DAY


async def periodic_backup(database: Path, stop: asyncio.Event):
    while not stop.is_set():
        try:
            delay = await asyncio.to_thread(backup_if_due, database)
        except OSError, sqlite3.Error, ValueError, BadZipFile:
            logging.getLogger(__name__).error("Backup failed. Retry in one hour.")
            delay = 3600
        try:
            await asyncio.wait_for(stop.wait(), timeout=delay)
        except TimeoutError:
            continue
