from fastapi.testclient import TestClient

from server.database import connect
from server.identity import register, sign_in
from server.invitations import issue_invitation
from server.main import create_app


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
