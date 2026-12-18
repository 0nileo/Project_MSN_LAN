import asyncio
import sqlite3
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from server.database import connect
from server.identity import Unauthorized, session_details, update_status
from server.messaging import Message, MessageRejected, persist
from server.presence import Availability, Nudge, NudgeLimiter, Typing


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=1, le=1)
    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    type: str = Field(max_length=32)
    payload: dict


def event(kind: str, payload: dict) -> dict:
    return {"version": 1, "id": uuid4().hex, "type": kind, "payload": payload}


def authenticate(database: Path, token: str) -> tuple[str, str, str | None]:
    with connect(database) as db:
        return session_details(db, token)


def set_status(database: Path, token: str, state: Availability):
    with connect(database) as db:
        update_status(db, token, state.status, state.reason)


def realtime_router(database: Path, clients: dict[str, asyncio.Queue]) -> APIRouter:
    router = APIRouter()
    states: dict[str, Availability] = {}
    limiter = NudgeLimiter()
    admission = asyncio.Lock()
    # SQLite has one writer. Queue bursts here instead of occupying the worker
    # pool with competing BEGIN IMMEDIATE calls and starving session checks.
    message_writer = asyncio.Lock()

    def broadcast(login: str):
        state = states.get(login)
        data = state.public(login) if state else {"login": login, "status": "offline"}
        for name, target in clients.items():
            if name != login and not target.full():
                target.put_nowait(event("presence", data))

    async def dispatch(command: Command, token: str, login: str) -> dict:
        request = {"request_id": command.id}
        if command.type == "ping" and not command.payload:
            return event("pong", request)
        if command.type == "presence.set":
            state = Availability.model_validate(command.payload)
            async with admission:
                await asyncio.to_thread(set_status, database, token, state)
                states[login] = state
                broadcast(login)
            return event("presence.updated", {**request, **state.public(login)})
        if command.type in ("nudge", "typing"):
            model = Nudge if command.type == "nudge" else Typing
            signal = model.model_validate(command.payload)
            recipient = signal.recipient.casefold()
            target = clients.get(recipient)
            if recipient == login or target is None or target.full():
                return event("error", {**request, "code": "unavailable"})
            if isinstance(signal, Nudge):
                if not limiter.allow(login):
                    return event("error", {**request, "code": "rate_limited"})
                payload = {
                    "sender": login,
                    "silent": states[recipient].silent_nudges,
                }
            else:
                payload = {"sender": login, "active": signal.active, "ttl_seconds": 5}
            target.put_nowait(event(command.type, payload))
            return event("accepted", request)
        if command.type == "message.send":
            try:
                message = Message.model_validate(command.payload)
            except ValidationError:
                return event("error", {**request, "code": "invalid_command"})
            try:
                async with message_writer:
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
                    del states[data["recipient"]]
                    broadcast(data["recipient"])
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
                login, status, reason = await asyncio.to_thread(
                    authenticate, database, token
                )
            except Unauthorized:
                await socket.close()
                return
            await socket.accept()
            queue = asyncio.Queue(maxsize=64)
            clients[login] = queue
            states[login] = Availability(status=status, reason=reason)
            snapshot = [state.public(name) for name, state in states.items()]
            broadcast(login)

        inbound = asyncio.create_task(socket.receive())
        outbound = asyncio.create_task(queue.get())
        try:
            await socket.send_json(
                event("ready", {"login": login, "presence": snapshot})
            )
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
                    pending = outbound.result()
                    if pending["type"] == "nudge" and states[login].silent_nudges:
                        pending["payload"]["silent"] = True
                    await socket.send_json(pending)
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
                    reply = await dispatch(command, token, login)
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
                del states[login]
                broadcast(login)
            inbound.cancel()
            outbound.cancel()
            await asyncio.gather(inbound, outbound, return_exceptions=True)

    return router
