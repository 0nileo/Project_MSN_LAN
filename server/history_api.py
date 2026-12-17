from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from server.auth_api import Bearer, require_tls
from server.database import connect
from server.history import mark_read, page, unread_counts

Identifier = Annotated[int, Field(gt=0, le=2**63 - 1)]
Limit = Annotated[int, Query(ge=1, le=100)]


class VisibleMessages(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    message_ids: list[Identifier] = Field(min_length=1, max_length=100)


def private_response(response: Response):
    response.headers["Cache-Control"] = "no-store"


def history_router(database: Path) -> APIRouter:
    router = APIRouter(dependencies=[Depends(require_tls), Depends(private_response)])

    @router.get("/conversations")
    def conversations(auth: Bearer):
        with connect(database) as db:
            return unread_counts(db, auth.credentials)

    @router.get("/conversations/{conversation}/messages")
    def messages(
        conversation: Identifier,
        auth: Bearer,
        before: Identifier | None = None,
        limit: Limit = 50,
    ):
        with connect(database) as db:
            return page(db, auth.credentials, conversation, before, limit)

    @router.get("/sync")
    def sync(
        auth: Bearer, after: int = Query(0, ge=0, le=2**63 - 1), limit: Limit = 50
    ):
        with connect(database) as db:
            return page(db, auth.credentials, None, after, limit)

    @router.post("/conversations/{conversation}/read", status_code=204)
    def read(conversation: Identifier, auth: Bearer, body: VisibleMessages) -> Response:
        with connect(database) as db:
            mark_read(db, auth.credentials, conversation, body.message_ids)
        return Response(status_code=204)

    return router
