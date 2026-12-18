import asyncio
import hashlib
import logging
import os
import sqlite3
import time
from contextvars import ContextVar
from pathlib import Path

from server.database import connect

DAY = 86400
RETRY_WINDOW = 30 * DAY
BATCH_SIZE = 500
retention_days = ContextVar("retention_days", default=None)


def cutoff(now: int | None = None) -> int:
    days = retention_days.get()
    if days is None:
        days = int(os.getenv("MSN_RETENTION_DAYS", "30"))
    if not 1 <= days <= (2**63 - 1) // DAY:
        raise ValueError("Invalid message retention")
    return (int(time.time()) if now is None else now) - days * DAY


def send_digest(sender_id: int, client_id: str) -> bytes:
    return hashlib.sha256(f"{sender_id}:{client_id}".encode()).digest()


def cleanup(database: Path, *, now: int | None = None) -> None:
    now = int(time.time()) if now is None else now
    threshold = cutoff(now)
    lifetime = now - threshold
    if not database.exists():
        return
    with connect(database) as db:
        while True:
            with db:
                deleted = db.execute(
                    """DELETE FROM expired_sends WHERE digest IN (
                        SELECT digest FROM expired_sends WHERE expires_at <= ? LIMIT ?
                    )""",
                    (now, BATCH_SIZE),
                )
            if deleted.rowcount < BATCH_SIZE:
                break
        while True:
            with db:
                db.execute("BEGIN IMMEDIATE")
                rows = db.execute(
                    """SELECT id, sender_id, client_id, created_at FROM messages
                       WHERE created_at <= ? ORDER BY created_at LIMIT ?""",
                    (threshold, BATCH_SIZE),
                ).fetchall()
                if not rows:
                    break
                db.executemany(
                    "INSERT INTO expired_sends(digest, expires_at) VALUES (?, ?)",
                    (
                        (send_digest(sender, key), created + lifetime + RETRY_WINDOW)
                        for _, sender, key, created in rows
                        if created > threshold - RETRY_WINDOW
                    ),
                )
                db.executemany(
                    "DELETE FROM messages WHERE id = ?", ((row[0],) for row in rows)
                )


async def periodic_cleanup(database: Path, stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=DAY)
        except TimeoutError:
            try:
                await asyncio.to_thread(cleanup, database)
            except sqlite3.Error:
                logging.getLogger(__name__).exception("Daily message cleanup failed")
