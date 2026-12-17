import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


@contextmanager
def connect(path: Path):
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        if db.execute("PRAGMA user_version").fetchone()[0] == 4:
            yield db
            return
        with db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > 4:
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
        yield db
