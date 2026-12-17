import secrets
import sqlite3

import pytest
from fastapi.testclient import TestClient

from server.database import connect
from server.identity import (
    Unauthorized,
    change_password,
    register,
    session_details,
    sign_in,
    update_status,
)
from server.invitations import issue_invitation
from server.main import create_app


def test_change_rotates_token_and_rejects_stale_access(tmp_path):
    path = tmp_path / "test.sqlite"
    with connect(path) as db:
        register(db, "alice", "old-password", issue_invitation(db))
        session = sign_in(db, "alice", "old-password", lifetime=300)
        update_status(db, session.token, "busy", "Estudiando")
    old = {"Authorization": "Bearer " + session.token}
    body = {"current_password": "old-password", "new_password": "new-password"}
    with TestClient(create_app(path), base_url="https://localhost") as client:

        def change(data):
            return client.post("/auth/password", json=data, headers=old)

        assert client.post("/auth/password", json=body).status_code == 401
        invalid = change({**body, "login": "bob"})
        assert invalid.status_code == 422 and "new-password" not in invalid.text
        assert change({**body, "new_password": "old-password"}).status_code == 422
        assert change({**body, "current_password": "incorrect"}).status_code == 403
        assert client.get("/auth/me", headers=old).status_code == 200
        response = change(body)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        replacement = response.json()
        assert replacement["expires_at"] == session.expires_at
        assert replacement["token"] != session.token
        assert client.get("/auth/me", headers=old).status_code == 401
        assert change(body).status_code == 401
        assert client.post("/auth/logout", headers=old).status_code == 401
    with connect(path) as db:
        with pytest.raises(Unauthorized):
            sign_in(db, "alice", "old-password", lifetime=300)
        assert session_details(db, replacement["token"]) == (
            "alice",
            "busy",
            "Estudiando",
        )
        sign_in(db, "alice", "new-password", lifetime=300)


def test_rotation_failure_rolls_back_password(tmp_path):
    with connect(tmp_path / "test.sqlite") as db:
        register(db, "alice", "old", issue_invitation(db))
        session = sign_in(db, "alice", "old", lifetime=60)
        db.execute(
            """CREATE TRIGGER prevent_rotation BEFORE UPDATE OF token_hash ON sessions
               BEGIN SELECT RAISE(ABORT, 'test failure'); END"""
        )
        with pytest.raises(sqlite3.IntegrityError, match="test failure"):
            change_password(db, session.token, "old", "new")
        assert session_details(db, session.token)[0] == "alice"
        db.execute("DROP TRIGGER prevent_rotation")
        sign_in(db, "alice", "old", lifetime=60)


def test_stale_login_cannot_overwrite_rotated_session(tmp_path, monkeypatch):
    path = tmp_path / "race.sqlite"
    with connect(path) as db:
        register(db, "alice", "old", issue_invitation(db))
        original = sign_in(db, "alice", "old", lifetime=60)
        replacement = None
        generate = secrets.token_urlsafe

        def rotate_after_verification(size):
            nonlocal replacement
            monkeypatch.setattr("server.identity.secrets.token_urlsafe", generate)
            with connect(path) as parallel:
                replacement = change_password(parallel, original.token, "old", "new")
            return generate(size)

        monkeypatch.setattr(
            "server.identity.secrets.token_urlsafe", rotate_after_verification
        )
        with pytest.raises(Unauthorized):
            sign_in(db, "alice", "old", lifetime=60)
        assert session_details(db, replacement.token)[0] == "alice"
