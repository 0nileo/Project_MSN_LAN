import hashlib
import secrets
import sqlite3
import time
from dataclasses import dataclass, field
from threading import Semaphore

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError

from server.invitations import consume_invitation

_hasher = PasswordHasher(type=Type.ID)
_hash_slot = Semaphore(1)
_dummy = _hasher.hash(secrets.token_urlsafe(32))


class RegistrationRejected(Exception):
    pass


class Unauthorized(Exception):
    pass


@dataclass(frozen=True)
class Session:
    token: str = field(repr=False)
    expires_at: int


def register(db: sqlite3.Connection, login: str, password: str, code: str) -> None:
    with _hash_slot:
        password_hash = _hasher.hash(password)
    with db:
        if not consume_invitation(db, code):
            raise RegistrationRejected
        result = db.execute(
            """INSERT INTO users(login, password_hash) VALUES (?, ?)
               ON CONFLICT(login) DO NOTHING""",
            (login.casefold(), password_hash),
        )
        if not result.rowcount:
            raise RegistrationRejected


def _digest(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def sign_in(
    db: sqlite3.Connection, login: str, password: str, *, lifetime: int
) -> Session:
    if lifetime <= 0:
        raise ValueError("Invalid session lifetime")
    user = db.execute(
        "SELECT id, password_hash FROM users WHERE login = ?", (login.casefold(),)
    ).fetchone()
    try:
        with _hash_slot:
            _hasher.verify(user[1] if user else _dummy, password)
    except VerifyMismatchError:
        raise Unauthorized from None
    if not user:
        raise Unauthorized

    session = Session(secrets.token_urlsafe(32), int(time.time()) + lifetime)
    with db:
        db.execute(
            """INSERT INTO sessions(user_id, token_hash, expires_at) VALUES (?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET
                   token_hash = excluded.token_hash,
                   expires_at = excluded.expires_at""",
            (user[0], _digest(session.token), session.expires_at),
        )
    return session


def current_login(db: sqlite3.Connection, token: str) -> str:
    row = db.execute(
        """SELECT login FROM users JOIN sessions ON users.id = sessions.user_id
           WHERE token_hash = ? AND expires_at > ?""",
        (_digest(token), int(time.time())),
    ).fetchone()
    if not row:
        raise Unauthorized
    return row[0]


def sign_out(db: sqlite3.Connection, token: str) -> None:
    with db:
        result = db.execute(
            "DELETE FROM sessions WHERE token_hash = ? AND expires_at > ?",
            (_digest(token), int(time.time())),
        )
        if not result.rowcount:
            raise Unauthorized
