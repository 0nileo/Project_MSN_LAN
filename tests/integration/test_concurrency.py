"""Functional concurrency on loopback, independent of LAN performance targets."""

import asyncio
import json
import ssl
from contextlib import AsyncExitStack

from websockets.asyncio.client import connect as open_socket

from client.recovery import Recovery
from server.database import connect
from server.identity import register, sign_in
from server.invitations import issue_invitation


async def receive(socket):
    frame = json.loads(await asyncio.wait_for(socket.recv(), timeout=10))
    assert frame["version"] == 1
    assert frame["type"] != "error", frame["payload"]["code"]
    return frame


async def exchange(socket, command, previous_peer):
    await socket.send(json.dumps(command))
    # The server can deliver the incoming message before confirming our own.
    frames = [await receive(socket) for _ in range(2)]
    by_type = {frame["type"]: frame["payload"] for frame in frames}
    assert set(by_type) == {"message.persisted", "message"}
    ack = by_type["message.persisted"]
    assert ack["request_id"] == command["id"]
    assert by_type["message"]["sender"] == previous_peer
    return ack, by_type["message"]


async def burst(url, ca, sessions):
    context = ssl.create_default_context(cafile=str(ca))
    endpoint = url.replace("https:", "wss:") + "/ws"
    names = list(sessions)
    count = len(names)
    clients = [Recovery(name) for name in names]
    delivered = set()
    async with AsyncExitStack() as stack:
        sockets = []
        for i, name in enumerate(names):
            ws = await stack.enter_async_context(
                open_socket(
                    endpoint,
                    ssl=context,
                    additional_headers={
                        "Authorization": "Bearer " + sessions[name].token
                    },
                    proxy=None,
                    open_timeout=10,
                    close_timeout=2,
                )
            )
            ready = await receive(ws)
            assert ready["type"] == "ready"
            assert ready["payload"]["login"] == name
            assert {p["login"] for p in ready["payload"]["presence"]} == set(
                names[: i + 1]
            )
            sockets.append(ws)
        for i, ws in enumerate(sockets):
            for peer in names[i + 1 :]:
                frame = await receive(ws)
                assert frame["type"] == "presence"
                assert frame["payload"] == {"login": peer, "status": "online"}

        for step in (1, -1):
            commands = [
                client.compose(names[(i + step) % count], f"test-{step}-{i}")
                for i, client in enumerate(clients)
            ]
            results = await asyncio.gather(
                *(
                    exchange(ws, commands[i], names[(i - step) % count])
                    for i, ws in enumerate(sockets)
                )
            )
            for i, (ack, incoming) in enumerate(results):
                sender_ack = results[(i - step) % count][0]
                assert incoming == {
                    k: v for k, v in sender_ack.items() if k != "request_id"
                }
                assert incoming["recipient"] == names[i]
                assert (
                    incoming["text"] == commands[(i - step) % count]["payload"]["text"]
                )
                assert ack["message_id"] not in delivered
                delivered.add(ack["message_id"])
                assert clients[i].received(incoming)

            # Simulate the loss of all acknowledgements before the client consumes them.
            for client, ws in zip(clients, sockets, strict=True):
                (retry,) = client.retries()
                await ws.send(json.dumps(retry))
            for i, ws in enumerate(sockets):
                frame = await receive(ws)
                assert frame["type"] == "message.persisted"
                assert frame["payload"] == results[i][0]
                assert clients[i].received(frame["payload"])
                assert not clients[i].retries()
        for ws in sockets:
            await ws.send(
                json.dumps({"version": 1, "id": "done", "type": "ping", "payload": {}})
            )
        for ws in sockets:
            assert (await receive(ws))["type"] == "pong"
    return delivered


def test_twenty_authenticated_wss_connections(tmp_path, restartable_server, tls_files):
    path = tmp_path / "auth.sqlite"
    sessions = {}
    # Provision locally so all clients can share a test IP without changing throttling.
    with connect(path) as db:
        for i in range(20):
            name = f"test{i:02d}"
            register(db, name, "test-only", issue_invitation(db))
            sessions[name] = sign_in(db, name, "test-only", lifetime=600)
    with restartable_server() as url:
        with connect(path) as db:
            assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
        ids = asyncio.run(burst(url, tls_files[0], sessions))
    with connect(path) as db:
        assert len(ids) == 40
        assert {row[0] for row in db.execute("SELECT id FROM messages")} == ids
        assert db.execute("SELECT count(*) FROM conversations").fetchone() == (20,)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
