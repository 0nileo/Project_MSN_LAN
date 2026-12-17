import sqlite3
import subprocess
import sys

import pytest

from server.database import connect
from server.invitations import consume_invitation, issue_invitation


def test_cli_and_single_use_across_connections(tmp_path):
    path = tmp_path / "test.sqlite"
    result = subprocess.run(
        [sys.executable, "-m", "server.invitations", "--database", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    code = result.stdout.strip()
    assert code and not result.stderr
    assert code.encode() not in path.read_bytes()
    with connect(path) as db, db:
        assert not consume_invitation(db, "invalid")
        assert consume_invitation(db, code)
    with connect(path) as db, db:
        assert not consume_invitation(db, code)


def test_expiration_boundary(tmp_path, monkeypatch):
    now = 1000
    monkeypatch.setattr("server.invitations.time.time", lambda: now)
    with connect(tmp_path / "test.sqlite") as db:
        with pytest.raises(ValueError):
            issue_invitation(db, hours=0)
        code = issue_invitation(db, hours=1)
        now += 3600
        assert not consume_invitation(db, code)


def test_failed_registration_can_rollback(tmp_path):
    with connect(tmp_path / "test.sqlite") as db:
        code = issue_invitation(db)
        with pytest.raises(ValueError), db:
            assert consume_invitation(db, code)
            raise ValueError("Registration failed")
        with db:
            assert consume_invitation(db, code)


def test_newer_database_is_preserved(tmp_path):
    path = tmp_path / "test.sqlite"
    with connect(path) as db:
        db.execute("PRAGMA user_version = 999")
    with pytest.raises(RuntimeError, match="Unsupported"), connect(path):
        pytest.fail("Unexpected connection")
    db = sqlite3.connect(path)
    try:
        assert db.execute("PRAGMA user_version").fetchone() == (999,)
    finally:
        db.close()
