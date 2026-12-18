from fastapi.testclient import TestClient

from server.database import connect
from server.identity import register, sign_in
from server.invitations import issue_invitation
from server.main import create_app


def test_private_groups(tmp_path):
    path = tmp_path / "groups.sqlite"
    headers = {}
    with connect(path) as db:
        for login in ("alice", "bob"):
            register(db, login, "test-password", issue_invitation(db))
            token = sign_in(db, login, "test-password", lifetime=300).token
            headers[login] = {"Authorization": "Bearer " + token}

    def edit(action, status=200, **fields):
        result = client.post("/groups", json={"action": action, **fields})
        assert result.status_code == status
        return result.json()

    with TestClient(create_app(path), base_url="https://localhost") as client:
        assert client.get("/groups").status_code == 401
        edit("create", 401, name="Casa")
        client.headers.update(headers["alice"])
        edit("create", 422, name="Casa", owner="bob")
        edit("create", 422, name="  ")
        edit("create", 409, name="Sin agrupar")
        edit("create", name="Casa")
        edit("create", 409, name=" CASA ")
        edit("create", name="Trabajo")
        groups = edit("create", name="Juegos")
        a, b, c = [g["id"] for g in groups]
        edit("add", 409, group=a, login="alice")
        edit("add", 409, group=a, login="nadie")
        for gid in (a, a, b):
            edit("add", group=gid, login="bob")
        client.headers.update(headers["bob"])
        assert client.get("/groups").json() == []
        own = edit("create", name="Casa")[0]["id"]
        edit("rename", 409, group=a, name="Nueva")
        edit("delete", 409, group=b)
        edit("add", 409, group=b, login="alice")
        client.headers.update(headers["alice"])
        edit("move", 409, source=own, group=c, login="bob")
        edit("move", 409, source=a, group=own, login="bob")
        assert client.get("/groups").json()[0]["members"] == ["bob"]
        groups = edit("move", source=a, group=c, login="bob")
        assert [g["members"] for g in groups] == [[], ["bob"], ["bob"]]
        edit("rename", group=c, name="Club")
        edit("up", group=c)
        edit("down", group=a)
    with TestClient(create_app(path), base_url="https://localhost") as client:
        client.headers.update(headers["alice"])
        result = client.get("/groups")
        assert result.headers["cache-control"] == "no-store"
        assert [g["name"] for g in result.json()] == ["Club", "Casa", "Trabajo"]
        edit("remove", group=b, login="bob")
        assert all(not g["members"] for g in edit("delete", group=c))
        client.headers.update(headers["bob"])
        assert client.get("/groups").json()[0]["id"] == own
