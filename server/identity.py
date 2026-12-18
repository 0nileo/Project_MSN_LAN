import base64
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


class WrongPassword(Exception):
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
            """INSERT INTO users(login, password_hash, account_key)
               VALUES (?, ?, randomblob(16))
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
        "SELECT id, password_hash FROM users WHERE login = ? AND password_hash != ''",
        (login.casefold(),),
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
        result = db.execute(
            """INSERT INTO sessions(user_id, token_hash, expires_at)
               SELECT id, ?, ? FROM users WHERE id = ? AND password_hash = ?
               ON CONFLICT(user_id) DO UPDATE SET
                   token_hash = excluded.token_hash,
                   expires_at = excluded.expires_at,
                   status = 'online', reason = NULL""",
            (_digest(session.token), session.expires_at, user[0], user[1]),
        )
        if not result.rowcount:
            raise Unauthorized
    return session


def usable_password_hash(value: str) -> bool:
    """Only carry over the Argon2id format and cost used by this server."""
    if not isinstance(value, str) or len(value) != len(_dummy):
        return False
    try:
        parameters, salt, digest = value.rsplit("$", 2)
        if parameters != _dummy.rsplit("$", 2)[0]:
            return False
        for encoded, size in ((salt, _hasher.salt_len), (digest, _hasher.hash_len)):
            data = base64.b64decode(encoded + "=" * (-len(encoded) % 4), validate=True)
            if (
                len(data) != size
                or base64.b64encode(data).decode().rstrip("=") != encoded
            ):
                return False
        return True
    except ValueError:
        return False


def issue_recovery_code(db: sqlite3.Connection, login: str) -> str:
    """Local administration only. An empty hash marks a locked restored account."""
    code = secrets.token_urlsafe(32)
    with db:
        issued = db.execute(
            """INSERT INTO recovery_codes(user_id, code_hash, expires_at)
               SELECT id, ?, ? FROM users WHERE login = ? AND password_hash = ''
               ON CONFLICT(user_id) DO UPDATE SET
                   code_hash = excluded.code_hash, expires_at = excluded.expires_at""",
            (_digest(code), int(time.time()) + 3600, login.casefold()),
        )
        if not issued.rowcount:
            raise ValueError("La cuenta no está pendiente de recuperación.")
    return code


def recover_account(db: sqlite3.Connection, login: str, code: str, password: str):
    digest = _digest(code)
    row = db.execute(
        """SELECT user_id FROM recovery_codes JOIN users ON users.id = user_id
           WHERE login = ? AND password_hash = ''
             AND code_hash = ? AND expires_at > ?""",
        (login.casefold(), digest, int(time.time())),
    ).fetchone()
    if not row or not password:
        raise Unauthorized
    with _hash_slot:
        updated = _hasher.hash(password)
    with db:
        db.execute("BEGIN IMMEDIATE")
        consumed = db.execute(
            """DELETE FROM recovery_codes
               WHERE user_id = ? AND code_hash = ? AND expires_at > ?""",
            (row[0], digest, int(time.time())),
        )
        if not consumed.rowcount:
            raise Unauthorized
        changed = db.execute(
            "UPDATE users SET password_hash = ? WHERE id = ? AND password_hash = ''",
            (updated, row[0]),
        )
        if not changed.rowcount:
            raise Unauthorized
        db.execute("DELETE FROM sessions WHERE user_id = ?", row)


def change_password(
    db: sqlite3.Connection, token: str, current: str, new: str
) -> Session:
    digest = _digest(token)
    user = db.execute(
        """SELECT user_id, password_hash, expires_at FROM sessions
           JOIN users ON users.id = sessions.user_id
           WHERE token_hash = ? AND expires_at > ?""",
        (digest, int(time.time())),
    ).fetchone()
    if not user:
        raise Unauthorized
    user_id, previous, expires_at = user
    try:
        with _hash_slot:
            _hasher.verify(previous, current)
            updated = _hasher.hash(new)
    except VerifyMismatchError:
        raise WrongPassword from None

    replacement = Session(secrets.token_urlsafe(32), expires_at)
    with db:
        changed = db.execute(
            "UPDATE users SET password_hash = ? WHERE id = ? AND password_hash = ?",
            (updated, user_id, previous),
        )
        if not changed.rowcount:
            raise Unauthorized
        rotated = db.execute(
            """UPDATE sessions SET token_hash = ?
               WHERE user_id = ? AND token_hash = ? AND expires_at > ?""",
            (_digest(replacement.token), user_id, digest, int(time.time())),
        )
        if not rotated.rowcount:
            raise Unauthorized
    return replacement


def current_login(db: sqlite3.Connection, token: str) -> str:
    return session_details(db, token)[0]


def session_details(db: sqlite3.Connection, token: str) -> tuple[str, str, str | None]:
    row = db.execute(
        """SELECT login, status, reason FROM users
           JOIN sessions ON users.id = sessions.user_id
           WHERE token_hash = ? AND expires_at > ?""",
        (_digest(token), int(time.time())),
    ).fetchone()
    if not row:
        raise Unauthorized
    return row


def update_status(
    db: sqlite3.Connection, token: str, status: str, reason: str | None
) -> None:
    with db:
        result = db.execute(
            """UPDATE sessions SET status = ?, reason = ?
               WHERE token_hash = ? AND expires_at > ?""",
            (status, reason, _digest(token), int(time.time())),
        )
        if not result.rowcount:
            raise Unauthorized


def directory(db: sqlite3.Connection, token: str) -> list[str]:
    login = current_login(db, token)
    return [
        row[0]
        for row in db.execute(
            "SELECT login FROM users WHERE login != ? ORDER BY login", (login,)
        )
    ]


def sign_out(db: sqlite3.Connection, token: str) -> None:
    with db:
        result = db.execute(
            "DELETE FROM sessions WHERE token_hash = ? AND expires_at > ?",
            (_digest(token), int(time.time())),
        )
        if not result.rowcount:
            raise Unauthorized
