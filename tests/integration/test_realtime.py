import json
import ssl

import httpx
import pytest
from websockets.exceptions import ConnectionClosedError, InvalidStatus
from websockets.sync.client import connect as ws_connect

from server.database import connect
from server.invitations import issue_invitation
from shared.formatting import DEFAULT_STYLE


def receive(socket):
    frame = json.loads(socket.recv(timeout=4))
    assert frame["version"] == 1 and frame["id"]
    return frame


def send(socket, kind, payload, request_id="a1"):
    command = {"version": 1, "id": request_id, "type": kind, "payload": payload}
    socket.send(json.dumps(command))
    return receive(socket)


def check_private_messages(alice, bob, path):
    style = {**DEFAULT_STYLE, "bold": True, "size": 16}
    payload = {"recipient": "bob", "text": "uno\ndos", "style": style}
    for bad in (
        {**payload, "style": {**style, "font": "url(file:///secret)"}},
        {**payload, "style": {**style, "background": "#ffffff"}},
        {**payload, "style": {**style, "bold": 1}},
        {**payload, "style": {**style, "size": 10.0}},
        {**payload, "style": {**style, "size": 900}},
        {**payload, "style": {**style, "color": "#ffffff"}},
        {**payload, "sender": "bob"},
        {**payload, "text": "x" * 4001},
        {**payload, "recipient": "missing"},
        {**payload, "recipient": "alice"},
    ):
        rejection = send(alice, "message.send", bad)
        assert rejection["type"] == "error"
        assert rejection["payload"]["request_id"] == "a1"
    ack = send(alice, "message.send", payload)
    assert ack["type"] == "message.persisted"
    with connect(path) as db:
        assert db.execute("SELECT body FROM messages").fetchall() == [("uno\ndos",)]
    incoming = receive(bob)
    assert incoming["type"] == "message"
    assert incoming["payload"]["sender"] == "alice"
    assert incoming["payload"]["text"] == payload["text"]
    assert incoming["payload"]["style"] == ack["payload"]["style"] == style
    assert incoming["payload"]["message_id"] == ack["payload"]["message_id"]
    retry = send(alice, "message.send", payload)
    assert retry["payload"] == ack["payload"]
    reordered = dict(reversed(style.items()))
    retry = send(alice, "message.send", {**payload, "style": reordered})
    assert retry["payload"] == ack["payload"]
    conflict = send(alice, "message.send", {**payload, "style": DEFAULT_STYLE})
    assert conflict["payload"]["code"] == "id_conflict"
    conflict = send(alice, "message.send", {**payload, "text": "changed"})
    assert conflict["payload"]["code"] == "id_conflict"
    response = send(bob, "message.send", {"recipient": "alice", "text": "x" * 4000})
    assert response["type"] == "message.persisted"
    assert receive(alice)["payload"]["sender"] == "bob"
    with connect(path) as db:
        assert db.execute("SELECT count(*) FROM conversations").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM messages").fetchone() == (2,)


def test_verified_wss_and_live_revocation(tmp_path, https_server):
    url, cert = https_server
    context = ssl.create_default_context(cafile=str(cert))
    endpoint = url.replace("https:", "wss:") + "/ws"

    def open_socket(token):
        return ws_connect(
            endpoint,
            ssl=context,
            additional_headers={"Authorization": f"Bearer {token}"},
            proxy=None,
            open_timeout=4,
            close_timeout=2,
        )

    with pytest.raises(ssl.SSLCertVerificationError):
        ws_connect(endpoint, proxy=None)
    with pytest.raises(InvalidStatus) as rejected:
        open_socket("invalid")
    assert rejected.value.response.status_code == 403
    with httpx.Client(base_url=url, verify=context, trust_env=False) as client:
        tokens = {}
        for name in ("alice", "bob"):
            with connect(tmp_path / "auth.sqlite") as db:
                code = issue_invitation(db)
            body = {"login": name, "password": "test-password"}
            data = {**body, "invitation": code}
            assert client.post("/auth/register", json=data).status_code == 201
            tokens[name] = client.post("/auth/login", json=body).json()["token"]
        with open_socket(tokens["alice"]) as alice, open_socket(tokens["bob"]) as bob:
            assert receive(alice)["payload"]["login"] == "alice"
            assert receive(bob)["payload"]["login"] == "bob"
            assert receive(alice)["payload"] == {"login": "bob", "status": "online"}
            alice.send("invalid")
            assert receive(alice)["payload"]["code"] == "invalid_command"
            check_private_messages(alice, bob, tmp_path / "auth.sqlite")
            assert client.post("/auth/login", json=body).status_code == 200
            assert receive(bob)["type"] == "session_ended"
            with pytest.raises(ConnectionClosedError) as closed:
                bob.recv(timeout=4)
            assert closed.value.rcvd.code == 4001
            assert receive(alice)["payload"] == {"login": "bob", "status": "offline"}
            with pytest.raises(InvalidStatus):
                open_socket(tokens["bob"])
            alice.send(
                json.dumps({"version": 1, "id": "1", "type": "ping", "payload": {}})
            )
            assert receive(alice)["type"] == "pong"
            auth = {"Authorization": "Bearer " + tokens["alice"]}
            assert client.post("/auth/logout", headers=auth).status_code == 204
            assert receive(alice)["type"] == "session_ended"
            with pytest.raises(ConnectionClosedError) as logged_out:
                alice.recv(timeout=4)
            assert logged_out.value.rcvd.code == 4001


@pytest.mark.parametrize("status", ["online", "away", "busy"])
def test_ephemeral_signals(tmp_path, https_server, status):
    url, cert = https_server
    context = ssl.create_default_context(cafile=str(cert))
    path = tmp_path / "auth.sqlite"
    tokens = {}
    with httpx.Client(base_url=url, verify=context, trust_env=False) as client:
        for name in ("alice", "bob"):
            with connect(path) as db:
                invitation = issue_invitation(db)
            body = {"login": name, "password": "test-password"}
            data = {**body, "invitation": invitation}
            assert client.post("/auth/register", json=data).status_code == 201
            tokens[name] = client.post("/auth/login", json=body).json()["token"]

    def open_socket(name):
        return ws_connect(
            url.replace("https:", "wss:") + "/ws",
            ssl=context,
            additional_headers={"Authorization": "Bearer " + tokens[name]},
            proxy=None,
            close_timeout=2,
        )

    with open_socket("alice") as alice:
        assert receive(alice)["type"] == "ready"
        with open_socket("bob") as bob:
            assert receive(bob)["type"] == "ready"
            assert receive(alice)["type"] == "presence"
            for invalid in (
                {"status": "offline"},
                {"status": "away", "reason": "hidden"},
                {"status": "busy", "reason": "x" * 101},
            ):
                assert send(bob, "presence.set", invalid)["type"] == "error"
            state = {"status": status}
            if status == "busy":
                state["reason"] = "Estudiando"
            assert send(bob, "presence.set", state)["type"] == "presence.updated"
            assert receive(alice)["payload"] == {"login": "bob", **state}
            target = {"recipient": "bob"}
            typing = {**target, "active": True}
            assert send(alice, "typing", typing)["type"] == "accepted"
            assert receive(bob)["payload"] == {
                "sender": "alice",
                "active": True,
                "ttl_seconds": 5,
            }
            forged = {**target, "silent": False}
            assert send(alice, "nudge", forged)["type"] == "error"
            assert send(alice, "nudge", target)["type"] == "accepted"
            notice = receive(bob)
            assert notice["type"] == "nudge"
            assert notice["payload"] == {
                "sender": "alice",
                "silent": status != "online",
            }
            assert send(alice, "nudge", target)["payload"]["code"] == "rate_limited"
        assert receive(alice)["payload"]["status"] == "offline"
        assert send(alice, "nudge", target)["payload"]["code"] == "unavailable"
        with open_socket("bob") as again:
            assert {"login": "bob", **state} in receive(again)["payload"]["presence"]
            assert send(again, "ping", {})["type"] == "pong"
    with connect(path) as db:
        assert db.execute("SELECT count(*) FROM messages").fetchone() == (0,)
