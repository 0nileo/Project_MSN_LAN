import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from server.backups import create_backup
from server.database import connect
from server.identity import (
    Unauthorized,
    issue_recovery_code,
    recover_account,
    register,
    sign_in,
)
from server.invitations import issue_invitation
from server.main import create_app


@pytest.fixture
def locked(tmp_path):
    path = tmp_path / "locked.sqlite"
    with connect(path) as db:
        for login in ("alice", "bob"):
            register(db, login, "before", issue_invitation(db))
        with db:
            db.execute("UPDATE users SET password_hash = '' WHERE login='alice'")
    return path


def test_only_locked_account_can_use_latest_code(locked, monkeypatch):
    now = int(time.time())
    monkeypatch.setattr(time, "time", lambda: now)
    with connect(locked) as db:
        with pytest.raises(ValueError):
            issue_recovery_code(db, "bob")
        with pytest.raises(Unauthorized):
            sign_in(db, "alice", "before", lifetime=60)
        old = issue_recovery_code(db, "alice")
        code = issue_recovery_code(db, "ALICE")
        (digest,) = db.execute("SELECT code_hash FROM recovery_codes").fetchone()
        assert isinstance(digest, bytes) and len(digest) == 32
        for name, bad in (("alice", old), ("bob", code), ("missing", code)):
            with pytest.raises(Unauthorized):
                recover_account(db, name, bad, "after")
        now += 3600
        with pytest.raises(Unauthorized):
            recover_account(db, "alice", code, "after")
        sign_in(db, "bob", "before", lifetime=60)


def test_concurrent_recovery_and_rollback(locked):
    with connect(locked) as db:
        code = issue_recovery_code(db, "alice")
        db.execute("""CREATE TRIGGER fail_change BEFORE UPDATE ON users
            BEGIN SELECT RAISE(ABORT, 'simulated'); END""")
        with pytest.raises(sqlite3.IntegrityError):
            recover_account(db, "alice", code, "failed")
        db.execute("DROP TRIGGER fail_change")

    def attempt(password):
        with connect(locked) as db:
            try:
                recover_account(db, "alice", code, password)
                return password
            except Unauthorized:
                return None

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(attempt, ("first", "second")))
    assert results.count(None) == 1
    with connect(locked) as db:
        sign_in(db, "alice", next(filter(None, results)), lifetime=60)
        with pytest.raises(ValueError):
            issue_recovery_code(db, "alice")
        assert not db.execute("SELECT 1 FROM recovery_codes").fetchone()


def test_backup_excludes_passwords_and_codes(locked, tmp_path):
    with connect(locked) as db:
        issue_recovery_code(db, "alice")
    with ZipFile(create_backup(locked)) as archive:
        copied = tmp_path / "copy.sqlite"
        copied.write_bytes(archive.read("server.sqlite"))
    with connect(copied) as db:
        assert not db.execute("SELECT 1 FROM recovery_codes").fetchone()
        assert not db.execute(
            "SELECT 1 FROM users WHERE password_hash != ''"
        ).fetchone()
        assert db.execute(
            "SELECT count(DISTINCT account_key) FROM users"
        ).fetchone() == (2,)


def test_recovery_contract(locked):
    with connect(locked) as db:
        code = issue_recovery_code(db, "alice")
    app = create_app(locked)
    body = {"login": "alice", "code": code, "password": "after"}
    with TestClient(app) as http:
        assert http.post("/auth/recover", json=body).status_code == 403
    with TestClient(app, base_url="https://localhost") as client:
        route = "/auth/recover"
        bad = client.post(route, json={**body, "user_id": 1})
        assert bad.status_code == 422
        assert code not in bad.text and "after" not in bad.text
        result = client.post(route, json=body)
        assert result.status_code == 204 and not result.content
        assert result.headers["cache-control"] == "no-store"
        for _ in range(8):
            assert client.post(route, json=body).status_code == 401
        assert client.post(route, json=body).status_code == 429
