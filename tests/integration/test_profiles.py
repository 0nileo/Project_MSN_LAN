import sqlite3
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from server.avatars import avatar_path, replace_avatar
from server.database import connect
from server.identity import register, sign_in
from server.invitations import issue_invitation
from server.main import create_app
from shared.avatars import AVATAR_BYTES, SIZE


def test_avatar_lifecycle(tmp_path):
    path = tmp_path / "profiles.sqlite"
    with connect(path) as db:
        register(db, "alice", "test-password", issue_invitation(db))
        token = sign_in(db, "alice", "test-password", lifetime=300).token
    headers = {"Authorization": "Bearer " + token, "Content-Type": "image/webp"}
    content = BytesIO()
    Image.new("RGB", SIZE, "red").save(content, "WEBP", xmp=b"private metadata")
    data = content.getvalue()
    assert b"private metadata" in data
    endpoint = "/profile/avatar"
    with TestClient(create_app(path), base_url="https://localhost") as client:
        assert client.post(endpoint, content=data).status_code == 401
        client.headers.update(headers)
        first = client.post(endpoint, content=data).json()["avatar_version"]
        url = "/avatars/" + first
        response = client.get(url)
        assert response.headers["content-type"] == "image/webp"
        assert b"private metadata" not in response.content
        assert Image.open(BytesIO(response.content)).size == SIZE
        small = BytesIO()
        Image.new("RGB", (64, 64)).save(small, "WEBP")
        for bad in (b"", b"RIFF0000WEBP", small.getvalue()):
            assert client.post(endpoint, content=bad).status_code == 422
        assert client.post(endpoint, content=bytes(AVATAR_BYTES + 1)).status_code == 413
        assert client.get(url).content == response.content
    with TestClient(create_app(path), base_url="https://localhost") as client:
        assert client.get(url).status_code == 401
        client.headers.update(headers)
        assert client.get("/profiles").json()[0]["avatar_version"] == first
        second = client.post(endpoint, content=data).json()["avatar_version"]
        assert second != first
        assert client.get(url).status_code == 404
        assert not avatar_path(path, first).exists()
        with connect(path) as db, db:
            db.execute("""CREATE TRIGGER fail BEFORE UPDATE OF avatar_version ON users
                          BEGIN SELECT RAISE(ABORT, 'test'); END""")
        with pytest.raises(sqlite3.IntegrityError):
            replace_avatar(path, token, data)
        assert list((tmp_path / "avatars").iterdir()) == [avatar_path(path, second)]
        assert client.get("/avatars/" + second).status_code == 200
        with connect(path) as db, db:
            db.execute("DROP TRIGGER fail")
        assert client.post(endpoint + "/remove").json()["avatar_version"] is None
        assert not avatar_path(path, second).exists()
    with pytest.raises(FileNotFoundError):
        avatar_path(path, "../profiles.sqlite")


def test_profile_owner_only_and_persistence(tmp_path):
    path = tmp_path / "profiles.sqlite"
    with connect(path) as db:
        for name in ("alice", "bob"):
            register(db, name, "test-password", issue_invitation(db))
        session = sign_in(db, "alice", "test-password", lifetime=300)
    headers = {"Authorization": "Bearer " + session.token}
    profile = {"display_name": "Bob", "personal_message": "Hola"}
    with TestClient(create_app(path), base_url="https://localhost") as client:
        assert client.get("/profiles").status_code == 401
        assert client.post("/profile", json=profile).status_code == 401
        for bad in (
            {"login": "bob"},
            {"display_name": "   "},
            {"personal_message": "a" * 161},
        ):
            response = client.post("/profile", json={**profile, **bad}, headers=headers)
            assert response.status_code == 422
        result = client.post("/profile", json=profile, headers=headers)
        assert result.json() == {"login": "alice", **profile}
    with TestClient(create_app(path), base_url="https://localhost") as client:
        assert client.get("/profiles", headers=headers).json() == [
            {"login": "alice", **profile},
            {"login": "bob", "display_name": "bob", "personal_message": ""},
        ]
