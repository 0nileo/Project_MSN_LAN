from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from server.auth_api import Bearer, require_tls
from server.database import connect
from server.identity import current_login

GroupId = Annotated[int, Field(gt=0, le=2**63 - 1)]
Name = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[^\p{Cc}]+$")]


class Edit(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


class Create(Edit):
    action: Literal["create"]
    name: Name


class Rename(Edit):
    action: Literal["rename"]
    group: GroupId
    name: Name


class Organize(Edit):
    action: Literal["up", "down", "delete"]
    group: GroupId


class Membership(Edit):
    action: Literal["add", "remove"]
    group: GroupId
    login: str = Field(min_length=1, max_length=192)


class Move(Edit):
    action: Literal["move"]
    group: GroupId
    source: GroupId
    login: str = Field(min_length=1, max_length=192)


Change = Annotated[
    Create | Rename | Organize | Membership | Move, Field(discriminator="action")
]


class InvalidGroup(ValueError):
    pass


def snapshot(db, owner):
    rows = db.execute(
        """SELECT g.id, g.name, u.login FROM contact_groups g
           LEFT JOIN group_members m ON m.group_id = g.id
           LEFT JOIN users u ON u.id = m.user_id
           WHERE g.owner_id = ? ORDER BY g.position, u.login""",
        (owner,),
    )
    groups = {}
    for gid, name, login in rows:
        group = groups.setdefault(gid, {"id": gid, "name": name, "members": []})
        if login is not None:
            group["members"].append(login)
    return list(groups.values())


def change_groups(db, owner, edit):
    rows = db.execute(
        "SELECT id, name, position FROM contact_groups "
        "WHERE owner_id=? ORDER BY position",
        (owner,),
    ).fetchall()
    ids = [row[0] for row in rows]
    if not isinstance(edit, Create) and edit.group not in ids:
        raise InvalidGroup
    if isinstance(edit, Create | Rename):
        key = edit.name.casefold()
        if key == "sin agrupar" or any(
            name.casefold() == key and (isinstance(edit, Create) or gid != edit.group)
            for gid, name, _ in rows
        ):
            raise InvalidGroup
        if isinstance(edit, Create):
            position = rows[-1][2] + 1 if rows else 0
            db.execute(
                "INSERT INTO contact_groups(owner_id,name,position) VALUES(?,?,?)",
                (owner, edit.name, position),
            )
        else:
            db.execute(
                "UPDATE contact_groups SET name=? WHERE id=?", (edit.name, edit.group)
            )
        return
    if isinstance(edit, Organize):
        if edit.action == "delete":
            db.execute("DELETE FROM contact_groups WHERE id=?", (edit.group,))
            return
        index = ids.index(edit.group)
        other = index + (1 if edit.action == "down" else -1)
        if not 0 <= other < len(rows):
            raise InvalidGroup
        db.executemany(
            "UPDATE contact_groups SET position=? WHERE id=?",
            [(rows[other][2], edit.group), (rows[index][2], ids[other])],
        )
        return
    member = db.execute(
        "SELECT id FROM users WHERE login=? AND id!=?", (edit.login, owner)
    ).fetchone()
    if not member:
        raise InvalidGroup
    if isinstance(edit, Move) or edit.action == "remove":
        source = edit.group
        if isinstance(edit, Move):
            if edit.source not in ids or edit.source == edit.group:
                raise InvalidGroup
            source = edit.source
        deleted = db.execute(
            "DELETE FROM group_members WHERE group_id=? AND user_id=?",
            (source, member[0]),
        )
        if not deleted.rowcount:
            raise InvalidGroup
    if edit.action != "remove":
        db.execute(
            "INSERT INTO group_members(group_id,user_id) VALUES (?,?) "
            "ON CONFLICT DO NOTHING",
            (edit.group, member[0]),
        )


def group_router(database: Path):
    router = APIRouter(dependencies=[Depends(require_tls)])

    def directory(auth, response, edit=None):
        response.headers["Cache-Control"] = "no-store"
        with connect(database) as db, db:
            db.execute("BEGIN IMMEDIATE" if edit else "BEGIN")
            login = current_login(db, auth.credentials)
            owner = db.execute(
                "SELECT id FROM users WHERE login=?", (login,)
            ).fetchone()[0]
            if edit:
                try:
                    change_groups(db, owner, edit)
                except InvalidGroup:
                    raise HTTPException(409, "invalid_group_change") from None
            return snapshot(db, owner)

    @router.get("/groups")
    def groups(auth: Bearer, response: Response):
        return directory(auth, response)

    @router.post("/groups")
    def update(auth: Bearer, response: Response, edit: Change):
        return directory(auth, response, edit)

    return router
