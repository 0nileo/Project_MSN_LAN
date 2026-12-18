import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from server.auth_api import auth_router
from server.backups import periodic_backup
from server.database import open_wal
from server.groups import group_router
from server.history import NotParticipant
from server.history_api import history_router
from server.identity import RegistrationRejected, Unauthorized
from server.profiles import profile_router
from server.realtime import realtime_router
from server.retention import cleanup, periodic_cleanup


def create_app(database: Path) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await asyncio.to_thread(cleanup, database)
        journal = await asyncio.to_thread(open_wal, database)
        stop = asyncio.Event()
        task = asyncio.create_task(periodic_cleanup(database, stop))
        backup = asyncio.create_task(periodic_backup(database, stop))
        try:
            yield
        finally:
            stop.set()
            try:
                await asyncio.gather(task, backup)
            finally:
                if journal is not None:
                    await asyncio.to_thread(journal.close)

    app = FastAPI(title="Project MSN LAN", lifespan=lifespan)
    app.include_router(auth_router(database))
    app.include_router(group_router(database))
    app.include_router(history_router(database))
    clients = {}
    app.include_router(realtime_router(database, clients))
    app.include_router(profile_router(database, clients))

    @app.exception_handler(NotParticipant)
    async def not_found(request: Request, exc: NotParticipant):
        return JSONResponse({"detail": "not_found"}, status_code=404)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError):
        return JSONResponse({"detail": "invalid_request"}, status_code=422)

    @app.exception_handler(Unauthorized)
    async def unauthorized(request: Request, exc: Unauthorized):
        return JSONResponse(
            {"detail": "unauthorized"},
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )

    @app.exception_handler(RegistrationRejected)
    async def rejected(request: Request, exc: RegistrationRejected):
        return JSONResponse({"detail": "registration_rejected"}, status_code=400)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app(Path(os.getenv("MSN_DATABASE", "data/server.sqlite")))
