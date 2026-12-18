import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from server.database import connect
from server.identity import register, sign_in
from server.invitations import issue_invitation
from server.main import create_app
from server.messaging import Message, MessageRejected, persist
from server.retention import DAY, cleanup
from shared.formatting import DEFAULT_STYLE


@pytest.fixture
def accounts(tmp_path):
    path = tmp_path / "history.sqlite"
    tokens = {}
    with connect(path) as db:
        for name in ("alice", "bob", "carol"):
            register(db, name, "test-password", issue_invitation(db))
            tokens[name] = sign_in(db, name, "test-password", lifetime=600).token
    return path, tokens


def deliver(path, token, recipient, key):
    return persist(path, token, key, Message(recipient=recipient, text=key))[0]


def api(path, token):
    return TestClient(
        create_app(path),
        base_url="https://localhost",
        headers={"Authorization": f"Bearer {token}"},
    )


def test_style_survives_migration_and_sync(accounts):
    path, tokens = accounts
    old = deliver(path, tokens["alice"], "bob", "old")
    with sqlite3.connect(path) as db:
        db.execute("DROP TABLE recovery_codes")
        db.execute("DROP INDEX account_identity")
        db.execute("ALTER TABLE users DROP COLUMN account_key")
        db.execute("ALTER TABLE messages DROP COLUMN style")
        db.execute("PRAGMA user_version = 9")
    style = {**DEFAULT_STYLE, "underline": True}
    msg = Message(recipient="bob", text="<b>literal</b>", style=style)
    persist(path, tokens["alice"], "new", msg)
    with api(path, tokens["bob"]) as client:
        rows = client.get("/sync").json()["items"]
        assert [row["style"] for row in rows] == [None, style]
        assert rows[0]["text"] == "old"
        route = f"/conversations/{old['conversation_id']}/messages"
        assert client.get(route).json()["items"] == rows[::-1]


def test_only_reported_incoming_messages_change_private_count(accounts):
    path, tokens = accounts
    first, visible, last = [
        deliver(path, tokens["alice"], "bob", key) for key in ("a", "b", "c")
    ]
    cid = first["conversation_id"]
    other = deliver(path, tokens["carol"], "bob", "other")
    own = deliver(path, tokens["bob"], "alice", "reply")
    route = f"/conversations/{cid}"
    with api(path, tokens["alice"]) as alice:
        before = alice.get("/sync").json()
        assert all(m["sender"] != "carol" for m in before["items"])
    with api(path, tokens["bob"]) as bob:
        assert bob.get("/sync").status_code == 200
        history = bob.get(route + "/messages")
        assert history.headers["cache-control"] == "no-store"
        assert len(history.json()["items"]) == 4
        assert bob.get("/conversations").json()[0]["unread"] == 3
        ids = [m["message_id"] for m in (visible, other, own, visible)]
        for _ in range(2):
            assert (
                bob.post(route + "/read", json={"message_ids": ids}).status_code == 204
            )
        assert bob.get("/conversations").json() == [
            {"conversation_id": cid, "unread": 2},
            {"conversation_id": other["conversation_id"], "unread": 1},
        ]
        assert bob.post(route + "/read", json={"message_ids": []}).status_code == 422
    with api(path, tokens["bob"]) as restarted:
        rows = restarted.get(route + "/messages").json()["items"]
        assert [m["message_id"] for m in rows if m["unread"]] == [
            last["message_id"],
            first["message_id"],
        ]
    with api(path, tokens["alice"]) as alice:
        assert alice.get("/sync").json() == before
        assert alice.get("/conversations").json()[0]["unread"] == 1
    with api(path, tokens["carol"]) as carol:
        assert carol.get(route + "/messages").status_code == 404
        assert carol.post(route + "/read", json={"message_ids": ids}).status_code == 404


def test_offline_pagination_retry_and_expiration(accounts):
    path, tokens = accounts
    messages = [deliver(path, tokens["alice"], "bob", str(i)) for i in range(4)]
    route = f"/conversations/{messages[0]['conversation_id']}/messages"
    with api(path, tokens["bob"]) as bob:
        first = bob.get("/sync?limit=2").json()
        assert first["has_more"]
        assert [m["text"] for m in first["items"]] == ["0", "1"]
    assert deliver(path, tokens["alice"], "bob", "2") == messages[2]
    with api(path, tokens["bob"]) as bob:
        second = bob.get("/sync", params={"after": first["cursor"]}).json()
        assert [m["text"] for m in second["items"]] == ["2", "3"]
        assert not second["has_more"]
        newest = bob.get(route, params={"limit": 2}).json()
        older = bob.get(route, params={"before": newest["cursor"]}).json()
        assert [m["text"] for m in newest["items"] + older["items"]] == [
            "3",
            "2",
            "1",
            "0",
        ]
        with connect(path) as db, db:
            db.execute("UPDATE messages SET created_at = 0")
        assert bob.get("/sync").json()["items"] == []
        assert bob.get(route).json()["items"] == []
        assert bob.get("/conversations").json()[0]["unread"] == 0
        with pytest.raises(MessageRejected, match="expired"):
            deliver(path, tokens["alice"], "bob", "2")


def test_late_startup_cleanup_and_bounded_retry_window(accounts, monkeypatch):
    path, tokens = accounts
    monkeypatch.setenv("MSN_RETENTION_DAYS", "7")
    now = int(time.time())
    for key in ("expired", "ancient", "keep"):
        deliver(path, tokens["alice"], "bob", key)
    with connect(path) as db, db:
        db.executemany(
            "UPDATE messages SET created_at = ? WHERE client_id = ?",
            [(now - 10 * DAY, "expired"), (now - 37 * DAY, "ancient")],
        )
    with api(path, tokens["bob"]) as client:
        assert client.get("/conversations").json()[0]["unread"] == 1
        assert client.get("/sync").json()["items"][0]["text"] == "keep"
    with connect(path) as db:
        assert db.execute("SELECT body FROM messages").fetchall() == [("keep",)]
        assert db.execute("SELECT count(*) FROM conversations").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM users").fetchone() == (3,)
        rows = db.execute("SELECT * FROM expired_sends").fetchall()
        assert len(rows) == 1
        digest, expires = rows[0]
        assert isinstance(digest, bytes) and len(digest) == 32
        assert expires == now + 27 * DAY
    for target in ("bob", "carol"):
        with pytest.raises(MessageRejected, match="expired"):
            deliver(path, tokens["alice"], target, "expired")
    deliver(path, tokens["carol"], "bob", "expired")
    cleanup(path, now=expires - 1)
    with connect(path) as db:
        assert db.execute(
            "SELECT expires_at FROM expired_sends WHERE digest = ?", (digest,)
        ).fetchone() == (expires,)
    cleanup(path, now=expires)
    with connect(path) as db:
        assert (
            db.execute(
                "SELECT 1 FROM expired_sends WHERE digest = ?", (digest,)
            ).fetchone()
            is None
        )
    cleanup(path, now=now + 40 * DAY)
    with connect(path) as db:
        assert db.execute("SELECT count(*) FROM expired_sends").fetchone() == (0,)


def test_failed_cleanup_rolls_back_digest_and_message(accounts, monkeypatch):
    path, tokens = accounts
    monkeypatch.setenv("MSN_RETENTION_DAYS", "30")
    msg = deliver(path, tokens["alice"], "bob", "id-1")
    with connect(path) as db:
        db.execute(
            """CREATE TRIGGER block_delete BEFORE DELETE ON messages BEGIN
               SELECT RAISE(ABORT, 'simulated failure'); END"""
        )
    with pytest.raises(sqlite3.IntegrityError, match="simulated failure"):
        cleanup(path, now=msg["created_at"] + 30 * DAY)
    with connect(path) as db:
        assert db.execute("SELECT count(*) FROM messages").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM expired_sends").fetchone() == (0,)


def test_hash_stops_blocking_at_deadline_before_daily_cleanup(accounts, monkeypatch):
    path, tokens = accounts
    monkeypatch.setenv("MSN_RETENTION_DAYS", "30")
    now = int(time.time())
    monkeypatch.setattr(time, "time", lambda: now)
    deliver(path, tokens["alice"], "bob", "reuse")
    with connect(path) as db, db:
        db.execute("UPDATE messages SET created_at = ?", (now - 60 * DAY + 1,))
    cleanup(path)
    with pytest.raises(MessageRejected, match="expired"):
        deliver(path, tokens["alice"], "bob", "reuse")
    now += 1
    assert deliver(path, tokens["alice"], "bob", "reuse")["created_at"] == now
