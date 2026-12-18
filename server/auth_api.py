import os
import time
from collections import deque
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from server.database import connect
from server.identity import (
    WrongPassword,
    change_password,
    current_login,
    directory,
    recover_account,
    register,
    sign_in,
    sign_out,
)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    login: str = Field(min_length=1, max_length=64, pattern=r"^\S+$")
    password: SecretStr = Field(min_length=1, max_length=256)


class Registration(Credentials):
    invitation: SecretStr = Field(min_length=1, max_length=128)


class RecoveryRequest(Credentials):
    code: SecretStr = Field(min_length=1, max_length=128)


class Login(Credentials):
    remember: bool = False


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    current_password: SecretStr = Field(min_length=1, max_length=256)
    new_password: SecretStr = Field(min_length=1, max_length=256)


Bearer = Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]


def require_tls(request: Request) -> None:
    if request.url.scheme != "https":
        raise HTTPException(403, "https_required")


def auth_router(database: Path) -> APIRouter:
    router = APIRouter(prefix="/auth", dependencies=[Depends(require_tls)])
    lifetime = int(os.getenv("MSN_SESSION_SECONDS", "43200"))
    remembered = int(os.getenv("MSN_REMEMBER_SECONDS", "2592000"))
    if min(lifetime, remembered) <= 0:
        raise ValueError("Session durations must be positive")
    attempts = deque()
    lock = Lock()

    def throttle(request: Request) -> None:
        host = request.client.host if request.client else "unknown"
        with lock:
            now = time.monotonic()
            while attempts and attempts[0][0] <= now - 60:
                attempts.popleft()
            if sum(ip == host for _, ip in attempts) >= 10:
                raise HTTPException(429, "too_many_attempts")
            attempts.append((now, host))

    @router.post("/register", status_code=201, dependencies=[Depends(throttle)])
    def create_user(body: Registration):
        with connect(database) as db:
            register(
                db,
                body.login,
                body.password.get_secret_value(),
                body.invitation.get_secret_value(),
            )
        return {"status": "created"}

    @router.post("/recover", status_code=204, dependencies=[Depends(throttle)])
    def recover(body: RecoveryRequest) -> Response:
        with connect(database) as db:
            recover_account(
                db,
                body.login,
                body.code.get_secret_value(),
                body.password.get_secret_value(),
            )
        return Response(status_code=204, headers={"Cache-Control": "no-store"})

    @router.post("/login", dependencies=[Depends(throttle)])
    def login(body: Login, response: Response):
        with connect(database) as db:
            session = sign_in(
                db,
                body.login,
                body.password.get_secret_value(),
                lifetime=remembered if body.remember else lifetime,
            )
        response.headers["Cache-Control"] = "no-store"
        return {"token": session.token, "expires_at": session.expires_at}

    @router.post("/password", dependencies=[Depends(throttle)])
    def password(auth: Bearer, body: PasswordChange, response: Response):
        if body.new_password == body.current_password:
            raise HTTPException(422, "unchanged_password")
        try:
            with connect(database) as db:
                session = change_password(
                    db,
                    auth.credentials,
                    body.current_password.get_secret_value(),
                    body.new_password.get_secret_value(),
                )
        except WrongPassword:
            raise HTTPException(403, "wrong_password") from None
        response.headers["Cache-Control"] = "no-store"
        return {"token": session.token, "expires_at": session.expires_at}

    @router.get("/me")
    def me(auth: Bearer):
        with connect(database) as db:
            return {"login": current_login(db, auth.credentials)}

    @router.get("/directory")
    def contacts(auth: Bearer, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with connect(database) as db:
            return directory(db, auth.credentials)

    @router.post("/logout", status_code=204)
    def logout(auth: Bearer) -> Response:
        with connect(database) as db:
            sign_out(db, auth.credentials)
        return Response(status_code=204)

    return router
