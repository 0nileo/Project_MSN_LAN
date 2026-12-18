import logging
import re
from pathlib import Path
from threading import Lock
from uuid import uuid4

from server.database import connect
from server.identity import current_login
from shared.avatars import decode_avatar, encode_avatar

# Versions are immutable. A snapshot needs old files until it has copied them.
avatar_cleanup = Lock()


def avatar_path(database: Path, version: str) -> Path:
    if not re.fullmatch("[a-f0-9]{32}", version):
        raise FileNotFoundError
    return database.parent / "avatars" / f"{version}.webp"


def read_avatar(database: Path, token: str, version: str) -> bytes:
    with connect(database) as db:
        current_login(db, token)
        if not db.execute(
            "SELECT 1 FROM users WHERE avatar_version = ?", (version,)
        ).fetchone():
            raise FileNotFoundError
        return avatar_path(database, version).read_bytes()


def replace_avatar(database: Path, token: str, content: bytes | None) -> dict:
    with connect(database) as db:
        current_login(db, token)
    version = None
    created = None
    try:
        if content is not None:
            with decode_avatar(content) as image:
                clean = encode_avatar(image)
            version = uuid4().hex
            path = avatar_path(database, version)
            path.parent.mkdir(exist_ok=True)
            with path.open("xb") as stream:
                created = path
                stream.write(clean)
        with connect(database) as db, db:
            db.execute("BEGIN IMMEDIATE")
            login = current_login(db, token)
            old = db.execute(
                "SELECT avatar_version FROM users WHERE login = ?", (login,)
            ).fetchone()[0]
            db.execute(
                "UPDATE users SET avatar_version = ? WHERE login = ?", (version, login)
            )
    except Exception:
        if created is not None:
            created.unlink(missing_ok=True)
        raise
    if old:
        try:
            with avatar_cleanup:
                avatar_path(database, old).unlink(missing_ok=True)
        except OSError:
            logging.getLogger(__name__).warning("Previous avatar cleanup failed")
    return {"login": login, "avatar_version": version}
