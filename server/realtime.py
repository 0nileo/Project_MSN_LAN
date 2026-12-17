import asyncio
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from server.database import connect
from server.identity import Unauthorized, current_login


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
    clients: dict[str, WebSocket] = {}
    admission = asyncio.Lock()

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
            clients[login] = socket

        try:
            await socket.send_json(event("ready", {"login": login}))
            while True:
                try:
                    frame = await asyncio.wait_for(socket.receive(), timeout=1)
                except TimeoutError:
                    frame = None
                if frame and frame["type"] == "websocket.disconnect":
                    return
                if clients.get(login) is not socket:
                    await socket.close(code=4001, reason="connection_replaced")
                    return
                await asyncio.to_thread(authenticate, database, token)
                if not frame:
                    continue
                text = frame.get("text") or ""
                if len(text.encode()) > 65536:
                    await socket.close(code=1009)
                    return
                try:
                    command = Command.model_validate_json(text)
                except ValidationError:
                    reply = event("error", {"code": "invalid_command"})
                else:
                    if command.type == "ping" and not command.payload:
                        reply = event("pong", {"request_id": command.id})
                    else:
                        reply = event(
                            "error", {"code": "unsupported", "request_id": command.id}
                        )
                await socket.send_json(reply)
        except Unauthorized:
            await socket.send_json(event("session_ended", {}))
            await socket.close(code=4001, reason="session_ended")
        except WebSocketDisconnect:
            pass
        finally:
            if clients.get(login) is socket:
                del clients[login]

    return router
