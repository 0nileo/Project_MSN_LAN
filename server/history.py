import os
import sqlite3
import time

from server.identity import current_login


class NotParticipant(Exception):
    pass


def cutoff() -> int:
    days = int(os.getenv("MSN_RETENTION_DAYS", "30"))
    if not 1 <= days <= (2**63 - 1) // 86400:
        raise ValueError("Invalid message retention")
    return int(time.time()) - days * 86400


def viewer(db: sqlite3.Connection, token: str) -> int:
    login = current_login(db, token)
    return db.execute("SELECT id FROM users WHERE login = ?", (login,)).fetchone()[0]


def check_access(db: sqlite3.Connection, user: int, conversation: int) -> None:
    if not db.execute(
        "SELECT 1 FROM conversations WHERE id = ? AND ? IN (first_id, second_id)",
        (conversation, user),
    ).fetchone():
        raise NotParticipant


def unread_counts(db: sqlite3.Connection, token: str) -> list[dict]:
    user = viewer(db, token)
    rows = db.execute(
        """SELECT c.id, count(m.id)
           FROM conversations c LEFT JOIN messages m
             ON m.conversation_id = c.id AND m.sender_id != ?
             AND m.is_read = 0 AND m.created_at > ?
           WHERE ? IN (c.first_id, c.second_id)
           GROUP BY c.id ORDER BY c.id""",
        (user, cutoff(), user),
    )
    return [{"conversation_id": cid, "unread": count} for cid, count in rows]


def mark_read(
    db: sqlite3.Connection, token: str, conversation: int, ids: list[int]
) -> None:
    with db:
        db.execute("BEGIN IMMEDIATE")
        user = viewer(db, token)
        check_access(db, user, conversation)
        threshold = cutoff()
        db.executemany(
            """UPDATE messages SET is_read = 1
               WHERE conversation_id = ? AND sender_id != ? AND created_at > ?
               AND id = ? AND is_read = 0""",
            [(conversation, user, threshold, mid) for mid in ids],
        )


def page(
    db: sqlite3.Connection,
    token: str,
    conversation: int | None,
    cursor: int | None,
    limit: int,
) -> dict:
    user = viewer(db, token)
    if conversation is not None:
        check_access(db, user, conversation)
        order = "m.conversation_id = ? AND m.id < ? ORDER BY m.id DESC"
        params = (conversation, cursor if cursor is not None else 2**63 - 1)
    else:
        order = "? IN (c.first_id, c.second_id) AND m.id > ? ORDER BY m.id"
        params = (user, cursor or 0)
    rows = db.execute(
        """SELECT m.id, c.id, sender.login, recipient.login, m.body, m.created_at,
                  m.client_id, m.sender_id != ? AND m.is_read = 0
           FROM messages m JOIN conversations c ON c.id = m.conversation_id
           JOIN users sender ON sender.id = m.sender_id
           JOIN users recipient ON recipient.id =
              CASE WHEN c.first_id = m.sender_id THEN c.second_id ELSE c.first_id END
           WHERE m.created_at > ? AND """
        + order
        + " LIMIT ?",
        (user, cutoff(), *params, limit + 1),
    ).fetchall()
    items = [
        {
            "message_id": row[0],
            "conversation_id": row[1],
            "sender": row[2],
            "recipient": row[3],
            "text": row[4],
            "created_at": row[5],
            "client_id": row[6],
            "unread": bool(row[7]),
        }
        for row in rows[:limit]
    ]
    return {
        "items": items,
        "cursor": items[-1]["message_id"] if items else cursor,
        "has_more": len(rows) > limit,
    }
