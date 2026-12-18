from concurrent.futures import ThreadPoolExecutor

import pytest

from server.database import connect
from server.identity import (
    RegistrationRejected,
    Unauthorized,
    current_login,
    register,
    session_details,
    sign_in,
    sign_out,
    update_status,
)
from server.invitations import issue_invitation


def test_upgrade_preserves_invitation_and_duplicate_rolls_back(tmp_path):
    import sqlite3

    path = tmp_path / "v1.sqlite"
    db = sqlite3.connect(path)
    try:
        db.execute(
            "CREATE TABLE invitations(code_hash BLOB PRIMARY KEY NOT NULL, "
            "expires_at INTEGER NOT NULL, used_at INTEGER)"
        )
        db.execute("PRAGMA user_version = 1")
        code = issue_invitation(db)
    finally:
        db.close()
    with connect(path) as db:
        register(db, "Alice", "test-password", code)
        assert db.execute("PRAGMA user_version").fetchone() == (11,)
        stored = db.execute("SELECT password_hash FROM users").fetchone()[0]
        assert stored.startswith("$argon2id$")
        with pytest.raises(RegistrationRejected):
            register(db, "bob", "test-password", code)
        other = issue_invitation(db)
        with pytest.raises(RegistrationRejected):
            register(db, "ALICE", "test-password", other)
        register(db, "bob", "test-password", other)


def test_replacement_failed_login_stale_logout_and_expiry(tmp_path, monkeypatch):
    with connect(tmp_path / "test.sqlite") as db:
        register(db, "alice", "test-password", issue_invitation(db))
        first = sign_in(db, "alice", "test-password", lifetime=60)
        update_status(db, first.token, "busy", "Estudiando")
        with pytest.raises(Unauthorized):
            sign_in(db, "alice", "wrong", lifetime=60)
        assert current_login(db, first.token) == "alice"
        second = sign_in(db, "ALICE", "test-password", lifetime=60)
        assert session_details(db, second.token) == ("alice", "online", None)
        with pytest.raises(Unauthorized):
            update_status(db, first.token, "away", None)
        with pytest.raises(Unauthorized):
            current_login(db, first.token)
        with pytest.raises(Unauthorized):
            sign_out(db, first.token)
        assert current_login(db, second.token) == "alice"
        assert second.token not in repr(second)
        stored = db.execute("SELECT token_hash FROM sessions").fetchone()[0]
        assert isinstance(stored, bytes) and len(stored) == 32
        monkeypatch.setattr("server.identity.time.time", lambda: second.expires_at)
        with pytest.raises(Unauthorized):
            current_login(db, second.token)


def test_concurrent_logins_leave_one_session(tmp_path):
    path = tmp_path / "test.sqlite"
    with connect(path) as db:
        register(db, "alice", "test-password", issue_invitation(db))

    def login():
        with connect(path) as db:
            return sign_in(db, "alice", "test-password", lifetime=60)

    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(login) for _ in range(2)]
        sessions = [future.result() for future in futures]
    valid = []
    with connect(path) as db:
        for session in sessions:
            try:
                valid.append(current_login(db, session.token))
            except Unauthorized:
                continue
        assert valid == ["alice"]
