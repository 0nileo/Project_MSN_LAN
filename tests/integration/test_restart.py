import json
import ssl

import httpx
from websockets.sync.client import connect as ws_connect

from client.recovery import Recovery
from server.database import connect
from server.identity import register, sign_in
from server.invitations import issue_invitation


def test_restart_after_commit_before_ack(tmp_path, restartable_server, tls_files):
    path = tmp_path / "auth.sqlite"
    context = ssl.create_default_context(cafile=str(tls_files[0]))
    headers = {}
    with connect(path) as db:
        for name in ("alice", "bob"):
            register(db, name, "test-password", issue_invitation(db))
            session = sign_in(db, name, "test-password", lifetime=600)
            headers[name] = {"Authorization": f"Bearer {session.token}"}

    def socket(url):
        return ws_connect(
            url.replace("https:", "wss:") + "/ws",
            ssl=context,
            additional_headers=headers["alice"],
            proxy=None,
            close_timeout=2,
        )

    alice = Recovery("alice")
    bob = Recovery("bob")
    first = alice.compose("bob", "confirmed")
    second = alice.compose("bob", "ack lost")
    with restartable_server() as url, socket(url) as ws:
        assert json.loads(ws.recv(timeout=4))["type"] == "ready"
        ws.send(json.dumps(first))
        confirmed = json.loads(ws.recv(timeout=4))
        assert confirmed["type"] == "message.persisted"
        assert alice.received(confirmed["payload"])
        ws.send(json.dumps(second))
        # Deliberately drop the acknowledgement before it reaches the client state.
        lost = json.loads(ws.recv(timeout=4))
        assert lost["type"] == "message.persisted"

    assert alice.disconnected() is not None
    with restartable_server() as url, socket(url) as ws:
        assert json.loads(ws.recv(timeout=4))["type"] == "ready"
        ws.send(json.dumps(alice.heartbeat()))
        pong = json.loads(ws.recv(timeout=4))
        assert pong["type"] == "pong"
        alice.pong(pong["payload"]["request_id"])
        assert alice.heartbeat() is not None
        assert alice.retries() == [second]
        ws.send(json.dumps(alice.retries()[0]))
        ack = json.loads(ws.recv(timeout=4))
        assert ack["payload"] == lost["payload"]
        assert alice.received(ack["payload"])
        assert not alice.retries()
        with httpx.Client(base_url=url, verify=context, trust_env=False) as client:
            seen = []
            for _ in range(3):
                page = client.get(
                    "/sync",
                    params={"after": bob.cursor, "limit": 1},
                    headers=headers["bob"],
                ).json()
                seen.extend(bob.synchronize(page))
            assert [m["text"] for m in seen] == ["confirmed", "ack lost"]
            assert not alice.synchronize(
                client.get("/sync", headers=headers["alice"]).json()
            )
    with connect(path) as db:
        assert db.execute("SELECT count(*) FROM messages").fetchone() == (2,)
