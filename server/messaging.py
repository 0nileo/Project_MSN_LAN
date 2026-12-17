import time
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from server.database import connect
from server.identity import current_login
from server.retention import cutoff, send_digest


class Message(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    recipient: str = Field(min_length=1, max_length=192)
    text: str = Field(min_length=1, max_length=4000, pattern=r"^[^\x00]+$")


class MessageRejected(Exception):
    pass


def persist(
    database: Path, token: str, client_id: str, message: Message
) -> tuple[dict, bool]:
    recipient = message.recipient.casefold()
    with connect(database) as db, db:
        db.execute("BEGIN IMMEDIATE")
        sender = current_login(db, token)
        pair = db.execute(
            """SELECT a.id, b.id FROM users a CROSS JOIN users b
               WHERE a.login = ? AND b.login = ? AND a.id != b.id""",
            (sender, recipient),
        ).fetchone()
        if not pair:
            raise MessageRejected("invalid_recipient")
        now = int(time.time())
        if db.execute(
            "SELECT 1 FROM expired_sends WHERE digest = ? AND expires_at > ?",
            (send_digest(pair[0], client_id), now),
        ).fetchone():
            raise MessageRejected("expired")
        participants = sorted(pair)
        db.execute(
            """INSERT INTO conversations(first_id, second_id) VALUES (?, ?)
               ON CONFLICT(first_id, second_id) DO NOTHING""",
            participants,
        )
        conversation = db.execute(
            "SELECT id FROM conversations WHERE first_id = ? AND second_id = ?",
            participants,
        ).fetchone()[0]
        result = db.execute(
            """INSERT INTO messages
               (conversation_id, sender_id, client_id, body, created_at)
               VALUES (?, ?, ?, ?, ?) ON CONFLICT(sender_id, client_id) DO NOTHING""",
            (conversation, pair[0], client_id, message.text, now),
        )
        row = db.execute(
            """SELECT id, created_at, conversation_id, body FROM messages
               WHERE sender_id = ? AND client_id = ?""",
            (pair[0], client_id),
        ).fetchone()
        if row[1] <= cutoff(now):
            raise MessageRejected("expired")
        if row[2:] != (conversation, message.text):
            raise MessageRejected("id_conflict")
        return {
            "message_id": row[0],
            "created_at": row[1],
            "conversation_id": conversation,
            "sender": sender,
            "recipient": recipient,
            "client_id": client_id,
            "text": message.text,
        }, bool(result.rowcount)
