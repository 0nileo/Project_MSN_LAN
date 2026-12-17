import asyncio
import sqlite3
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from server.database import connect
from server.identity import Unauthorized, current_login
from server.messaging import Message, MessageRejected, persist


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=1, le=1)
    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    type: str = Field(max_length=32)
    payload: dict


def event(kind: str, payload: dict) -> dict:
    return {"version": 1, "id": uuid4().hex, "type": kind, "payload": payload}


def authenticate(database: Path, token: str) -> str:
    with connect(database) as db:
        return current_login(db, token)


def realtime_router(database: Path) -> APIRouter:
    router = APIRouter()
    clients: dict[str, asyncio.Queue] = {}
    admission = asyncio.Lock()

    async def dispatch(command: Command, token: str) -> dict:
        request = {"request_id": command.id}
        if command.type == "ping" and not command.payload:
            return event("pong", request)
        if command.type == "message.send":
            message = Message.model_validate(command.payload)
            try:
                data, created = await asyncio.to_thread(
                    persist, database, token, command.id, message
                )
            except MessageRejected as exc:
                return event("error", {**request, "code": str(exc)})
            except sqlite3.OperationalError:
                return event("error", {**request, "code": "storage_unavailable"})
            target = clients.get(data["recipient"])
            if created and target is not None:
                if target.full():
                    del clients[data["recipient"]]
                else:
                    target.put_nowait(event("message", data))
            return event("message.persisted", {**request, **data})
        return event("error", {**request, "code": "unsupported"})

    @router.websocket("/ws")
    async def websocket(socket: WebSocket):
        scheme, _, token = socket.headers.get("authorization", "").partition(" ")
        if (
            socket.url.scheme != "wss"
            or socket.scope["query_string"]
            or scheme.lower() != "bearer"
            or not token
        ):
            await socket.close()
            return
        async with admission:
            try:
                login = await asyncio.to_thread(authenticate, database, token)
            except Unauthorized:
                await socket.close()
                return
            await socket.accept()
            queue = asyncio.Queue(maxsize=64)
            clients[login] = queue

        inbound = asyncio.create_task(socket.receive())
        outbound = asyncio.create_task(queue.get())
        try:
            await socket.send_json(event("ready", {"login": login}))
            while True:
                done, _ = await asyncio.wait(
                    [inbound, outbound], timeout=1, return_when=asyncio.FIRST_COMPLETED
                )
                frame = inbound.result() if inbound in done else None
                if frame and frame["type"] == "websocket.disconnect":
                    return
                await asyncio.to_thread(authenticate, database, token)
                if clients.get(login) is not queue:
                    await socket.close(code=4001, reason="connection_replaced")
                    return
                if outbound in done:
                    await socket.send_json(outbound.result())
                    outbound = asyncio.create_task(queue.get())
                if not frame:
                    continue
                inbound = asyncio.create_task(socket.receive())
                text = frame.get("text") or ""
                if len(text.encode()) > 65536:
                    await socket.close(code=1009)
                    return
                try:
                    command = Command.model_validate_json(text)
                    reply = await dispatch(command, token)
                except ValidationError:
                    reply = event("error", {"code": "invalid_command"})
                await socket.send_json(reply)
        except Unauthorized:
            await socket.send_json(event("session_ended", {}))
            await socket.close(code=4001, reason="session_ended")
        except WebSocketDisconnect:
            pass
        finally:
            if clients.get(login) is queue:
                del clients[login]
            inbound.cancel()
            outbound.cancel()
            await asyncio.gather(inbound, outbound, return_exceptions=True)

    return router
