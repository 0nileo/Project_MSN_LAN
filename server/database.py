import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


@contextmanager
def connect(path: Path):
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        if db.execute("PRAGMA user_version").fetchone()[0] == 2:
            yield db
            return
        with db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > 2:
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
        yield db
