import pytest
from fastapi.testclient import TestClient

from server.database import connect
from server.identity import register, sign_in
from server.invitations import issue_invitation
from server.main import create_app
from server.messaging import Message, MessageRejected, persist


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
