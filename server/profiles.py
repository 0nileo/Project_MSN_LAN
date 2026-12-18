import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from server.auth_api import Bearer, require_tls
from server.avatars import read_avatar, replace_avatar
from server.database import connect
from server.identity import current_login
from server.realtime import event
from shared.avatars import AVATAR_BYTES, InvalidAvatar


class ProfileEdit(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    display_name: str = Field(min_length=1, max_length=64, pattern=r"^[^\p{Cc}]+$")
    personal_message: str = Field(max_length=160, pattern=r"^[^\p{Cc}]*$")


def save_profile(database: Path, token: str, edit: ProfileEdit) -> dict:
    with connect(database) as db, db:
        db.execute("BEGIN IMMEDIATE")
        login = current_login(db, token)
        db.execute(
            "UPDATE users SET display_name = ?, personal_message = ? WHERE login = ?",
            (edit.display_name, edit.personal_message, login),
        )
    return {"login": login, **edit.model_dump()}


def profile_router(database: Path, clients: dict[str, asyncio.Queue]) -> APIRouter:
    router = APIRouter(dependencies=[Depends(require_tls)])
    processing = asyncio.Semaphore(1)

    def notify(kind: str, data: dict):
        for name, queue in clients.items():
            if name != data["login"] and not queue.full():
                queue.put_nowait(event(kind, data))

    @router.get("/avatars/{version}")
    def avatar(auth: Bearer, version: str):
        try:
            data = read_avatar(database, auth.credentials, version)
        except FileNotFoundError:
            raise HTTPException(404, "not_found") from None
        return Response(
            data, media_type="image/webp", headers={"Cache-Control": "no-store"}
        )

    def verify_session(auth: Bearer):
        with connect(database) as db:
            current_login(db, auth.credentials)

    @router.post("/profile/avatar", dependencies=[Depends(verify_session)])
    async def upload(auth: Bearer, request: Request):
        if request.headers.get("content-type") != "image/webp":
            raise HTTPException(415, "webp_required")
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > AVATAR_BYTES:
                raise HTTPException(413, "avatar_too_large")
            data.extend(chunk)
        try:
            async with processing:
                result = await asyncio.to_thread(
                    replace_avatar, database, auth.credentials, bytes(data)
                )
        except InvalidAvatar:
            raise HTTPException(422, "invalid_avatar") from None
        notify("avatar.updated", result)
        return result

    @router.post("/profile/avatar/remove")
    async def remove(auth: Bearer):
        async with processing:
            result = await asyncio.to_thread(
                replace_avatar, database, auth.credentials, None
            )
        notify("avatar.updated", result)
        return result

    @router.get("/profiles")
    def profiles(auth: Bearer, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with connect(database) as db:
            current_login(db, auth.credentials)
            rows = db.execute(
                """SELECT login, coalesce(display_name, login),
                          personal_message, avatar_version
                   FROM users ORDER BY login"""
            )
            return [
                {
                    "login": login,
                    "display_name": display,
                    "personal_message": message,
                    **({"avatar_version": version} if version else {}),
                }
                for login, display, message, version in rows
            ]

    @router.post("/profile")
    async def update(auth: Bearer, edit: ProfileEdit, response: Response):
        response.headers["Cache-Control"] = "no-store"
        profile = await asyncio.to_thread(
            save_profile, database, auth.credentials, edit
        )
        notify("profile.updated", profile)
        return profile

    return router
