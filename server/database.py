import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

SCHEMA_VERSION = 11


def open_wal(path: Path) -> sqlite3.Connection | None:
    """Keep WAL open without sharing a transaction or serving queries on this handle."""
    path = path.resolve()
    if path.drive.startswith("\\\\"):
        raise ValueError("SQLite requiere una carpeta local.")
    # A health-only development instance may not have a database yet.
    if not path.is_file():
        return None
    # Only startup and shutdown touch this handle, in separate to_thread calls.
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, check_same_thread=False)
    try:
        if db.execute("PRAGMA journal_mode=WAL").fetchone() != ("wal",):
            raise sqlite3.OperationalError("WAL unavailable")
        # Touch the new journal so short-lived workers don't close the last handle.
        db.execute("PRAGMA user_version").fetchone()
        return db
    except BaseException:
        db.close()
        raise


@contextmanager
def connect(path: Path):
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        if db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION:
            yield db
            return
        with db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError("Unsupported database version")
            if version == 0:
                db.execute(
                    """
                    CREATE TABLE invitations (
                        code_hash BLOB PRIMARY KEY NOT NULL,
                        expires_at INTEGER NOT NULL,
                        used_at INTEGER
                    )
                    """
                )
                db.execute("PRAGMA user_version = 1")
            if version < 2:
                db.execute(
                    """CREATE TABLE users (
                        id INTEGER PRIMARY KEY,
                        login TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL
                    )"""
                )
                db.execute(
                    """CREATE TABLE sessions (
                        user_id INTEGER PRIMARY KEY REFERENCES users(id),
                        token_hash BLOB UNIQUE NOT NULL,
                        expires_at INTEGER NOT NULL
                    )"""
                )
                db.execute("PRAGMA user_version = 2")
            if version < 3:
                db.execute(
                    """CREATE TABLE conversations (
                        id INTEGER PRIMARY KEY,
                        first_id INTEGER NOT NULL REFERENCES users(id),
                        second_id INTEGER NOT NULL REFERENCES users(id),
                        CHECK (first_id < second_id),
                        UNIQUE(first_id, second_id)
                    )"""
                )
                db.execute(
                    """CREATE TABLE messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        conversation_id INTEGER NOT NULL REFERENCES conversations(id),
                        sender_id INTEGER NOT NULL REFERENCES users(id),
                        client_id TEXT NOT NULL,
                        body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 4000),
                        created_at INTEGER NOT NULL,
                        UNIQUE(sender_id, client_id)
                    )"""
                )
                db.execute("PRAGMA user_version = 3")
            if version < 4:
                db.execute(
                    "ALTER TABLE sessions ADD COLUMN status TEXT NOT NULL "
                    "DEFAULT 'online' CHECK(status IN ('online','away','busy'))"
                )
                db.execute("ALTER TABLE sessions ADD COLUMN reason TEXT")
                db.execute("PRAGMA user_version = 4")
            if version < 5:
                db.execute(
                    "ALTER TABLE messages ADD COLUMN is_read INTEGER NOT NULL "
                    "DEFAULT 0 CHECK(is_read IN (0, 1))"
                )
                db.execute("CREATE INDEX message_page ON messages(conversation_id, id)")
                db.execute("CREATE INDEX message_age ON messages(created_at)")
                db.execute("PRAGMA user_version = 5")
            if version < 6:
                db.execute(
                    """CREATE TABLE expired_sends (
                        digest BLOB PRIMARY KEY NOT NULL,
                        expires_at INTEGER NOT NULL
                    ) WITHOUT ROWID"""
                )
                db.execute("CREATE INDEX send_expiry ON expired_sends(expires_at)")
                db.execute("PRAGMA user_version = 6")
            if version < 7:
                db.execute("ALTER TABLE users ADD COLUMN display_name TEXT")
                db.execute(
                    "ALTER TABLE users ADD COLUMN personal_message "
                    "TEXT NOT NULL DEFAULT ''"
                )
                db.execute("PRAGMA user_version = 7")
            if version < 8:
                db.execute("ALTER TABLE users ADD COLUMN avatar_version TEXT")
                db.execute("PRAGMA user_version = 8")
            if version < 9:
                db.execute("""CREATE TABLE contact_groups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner_id INTEGER NOT NULL REFERENCES users(id),
                    name TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    UNIQUE(owner_id, name)
                )""")
                db.execute("""CREATE TABLE group_members (
                    group_id INTEGER NOT NULL REFERENCES contact_groups(id)
                        ON DELETE CASCADE,
                    user_id INTEGER NOT NULL REFERENCES users(id),
                    PRIMARY KEY(group_id, user_id)
                )""")
                db.execute("PRAGMA user_version = 9")
            if version < 10:
                db.execute("ALTER TABLE messages ADD COLUMN style TEXT")
                db.execute("PRAGMA user_version = 10")
            if version < 11:
                db.execute("ALTER TABLE users ADD COLUMN account_key BLOB")
                db.execute("UPDATE users SET account_key = randomblob(16)")
                db.execute("CREATE UNIQUE INDEX account_identity ON users(account_key)")
                db.execute("""CREATE TABLE recovery_codes (
                    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                    code_hash BLOB UNIQUE NOT NULL,
                    expires_at INTEGER NOT NULL
                )""")
                db.execute("PRAGMA user_version = 11")
        yield db
