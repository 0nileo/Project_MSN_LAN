import argparse
import hashlib
import secrets
import sqlite3
import time
from pathlib import Path

from server.database import connect


def _digest(code: str) -> bytes:
    return hashlib.sha256(code.encode()).digest()


def issue_invitation(db: sqlite3.Connection, *, hours: int = 24) -> str:
    if hours <= 0:
        raise ValueError("La vigencia debe ser positiva.")
    code = secrets.token_urlsafe(32)
    with db:
        db.execute(
            "INSERT INTO invitations (code_hash, expires_at) VALUES (?, ?)",
            (_digest(code), int(time.time()) + hours * 3600),
        )
    return code


def consume_invitation(db: sqlite3.Connection, code: str) -> bool:
    """El registro debe confirmar esta operación junto con el alta del usuario."""
    now = int(time.time())
    result = db.execute(
        """UPDATE invitations SET used_at = ?
           WHERE code_hash = ? AND used_at IS NULL AND expires_at > ?""",
        (now, _digest(code), now),
    )
    return result.rowcount == 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Crear una invitación local")
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--hours", type=int, default=24)
    args = parser.parse_args()
    if args.hours <= 0:
        parser.error("--hours debe ser positivo")
    with connect(args.database) as db:
        print(issue_invitation(db, hours=args.hours))


if __name__ == "__main__":
    main()
