import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field

from server.auth_api import Bearer, require_tls
from server.database import connect
from server.identity import current_login
from server.realtime import event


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

    @router.get("/profiles")
    def profiles(auth: Bearer, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with connect(database) as db:
            current_login(db, auth.credentials)
            rows = db.execute(
                """SELECT login, coalesce(display_name, login), personal_message
                   FROM users ORDER BY login"""
            )
            return [
                {"login": login, "display_name": display, "personal_message": message}
                for login, display, message in rows
            ]

    @router.post("/profile")
    async def update(auth: Bearer, edit: ProfileEdit, response: Response):
        response.headers["Cache-Control"] = "no-store"
        profile = await asyncio.to_thread(
            save_profile, database, auth.credentials, edit
        )
        for name, queue in clients.items():
            if name != profile["login"] and not queue.full():
                queue.put_nowait(event("profile.updated", profile))
        return profile

    return router
