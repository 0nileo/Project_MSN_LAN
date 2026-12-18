import sqlite3
import sys
import time
from contextlib import closing
from zipfile import BadZipFile, ZipFile

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from server.avatars import avatar_path, replace_avatar
from server.backups import create_backup
from server.database import connect
from server.identity import (
    Unauthorized,
    change_password,
    current_login,
    issue_recovery_code,
    recover_account,
    register,
    sign_in,
)
from server.invitations import issue_invitation
from server.main import create_app
from server.messaging import Message, persist
from server.restore import main, restore
from server.retention import DAY
from shared.avatars import SIZE, encode_avatar


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "current.sqlite"
    with connect(path) as db:
        for name in ("alice", "bob"):
            register(db, name, "first", issue_invitation(db))
        token = sign_in(db, "alice", "first", lifetime=600).token
    return path, token


def test_restore_preserves_current_credentials_and_snapshot_data(
    source, tmp_path, monkeypatch
):
    monkeypatch.setenv("MSN_RETENTION_DAYS", "30")
    path, original = source
    data = encode_avatar(Image.new("RGB", SIZE, "purple"))
    version = replace_avatar(path, original, data)["avatar_version"]
    for key in ("expired", "recent"):
        persist(path, original, key, Message(recipient="bob", text=key))
    with connect(path) as db, db:
        db.execute(
            "UPDATE messages SET created_at = ? WHERE client_id='expired'",
            (int(time.time()) - 31 * DAY,),
        )
        db.execute(
            "INSERT INTO contact_groups(owner_id, name, position) VALUES(1,'Casa',0)"
        )
        db.execute("INSERT INTO group_members VALUES(1,2)")
    archive = create_backup(path)
    replace_avatar(path, original, None)
    with connect(path) as db:
        session = change_password(db, original, "first", "latest")
        with db:
            db.execute("UPDATE users SET password_hash='invalid' WHERE login='bob'")
    destination = tmp_path / "restored"
    assert restore(archive, destination, path) == ["bob"]
    restored = destination / "server.sqlite"
    assert avatar_path(restored, version).read_bytes() == data
    with connect(restored) as db:
        assert db.execute("SELECT * FROM group_members").fetchall() == [(1, 2)]
        assert db.execute("SELECT body FROM messages").fetchall() == [("recent",)]
        assert db.execute("SELECT count(*) FROM expired_sends").fetchone() == (1,)
        for token in (original, session.token):
            with pytest.raises(Unauthorized):
                current_login(db, token)
        for name in ("alice", "bob"):
            with pytest.raises(Unauthorized):
                sign_in(db, name, "first", lifetime=60)
        sign_in(db, "alice", "latest", lifetime=60)
        code = issue_recovery_code(db, "bob")
    with TestClient(create_app(restored), base_url="https://localhost") as client:
        body = {"login": "bob", "password": "recovered"}
        assert (
            client.post("/auth/recover", json={**body, "code": code}).status_code == 204
        )
        result = client.post("/auth/login", json=body)
        headers = {"Authorization": "Bearer " + result.json()["token"]}
        rows = client.get("/sync", headers=headers).json()["items"]
        assert [row["text"] for row in rows] == ["recent"]
    with connect(path) as db:
        assert current_login(db, session.token) == "alice"
        assert db.execute("SELECT count(*) FROM messages").fetchone() == (2,)
    with pytest.raises(FileExistsError):
        restore(archive, destination, path)


def test_cli_requires_explicit_source_and_handles_corruption(
    source, tmp_path, monkeypatch, capsys
):
    path, _ = source
    archive = create_backup(path)
    target = tmp_path / "output"
    args = ["restore", "--backup", str(archive), "--destination", str(target)]
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit, match="2"):
        main()
    path.write_bytes(b"corrupt")
    monkeypatch.setattr(sys, "argv", [*args, "--current", str(path)])
    with pytest.raises(SystemExit, match="2"):
        main()
    assert not target.exists()
    monkeypatch.setattr(sys, "argv", [*args, "--without-current"])
    main()
    assert (target / "server.sqlite").is_file()
    output = capsys.readouterr().out
    assert "alice" in output and "bob" in output


def test_old_recovery_code_is_not_carried_over(source, tmp_path):
    path, _ = source
    with connect(path) as db:
        with db:
            db.execute("UPDATE users SET password_hash = '' WHERE login='bob'")
        old = issue_recovery_code(db, "bob")
    archive = create_backup(path)
    destination = tmp_path / "restored"
    assert restore(archive, destination, path) == ["bob"]
    with connect(destination / "server.sqlite") as db:
        with pytest.raises(Unauthorized):
            recover_account(db, "bob", old, "attempt")
        new = issue_recovery_code(db, "bob")
        recover_account(db, "bob", new, "recovered")
        sign_in(db, "bob", "recovered", lifetime=60)


def test_missing_or_unrelated_database_cannot_unlock_accounts(source, tmp_path):
    path, _ = source
    archive = create_backup(path)
    unrelated = tmp_path / "unrelated.sqlite"
    with connect(unrelated) as db:
        register(db, "alice", "unrelated", issue_invitation(db))
    for current, directory in [(None, "lost"), (unrelated, "other")]:
        target = tmp_path / directory
        assert restore(archive, target, current) == ["alice", "bob"]
        with connect(target / "server.sqlite") as db:
            with pytest.raises(Unauthorized):
                sign_in(db, "alice", "unrelated", lifetime=60)
            code = issue_recovery_code(db, "alice")
            recover_account(db, "alice", code, "new")
            sign_in(db, "alice", "new", lifetime=60)


def test_legacy_snapshot_never_revives_password_or_invitations(source, tmp_path):
    path, token = source
    legacy = tmp_path / "legacy.sqlite"
    with connect(path) as db, closing(sqlite3.connect(legacy)) as copy:
        issue_invitation(db)
        db.backup(copy)
        copy.execute("DROP TABLE recovery_codes")
        copy.execute("DROP INDEX account_identity")
        copy.execute("ALTER TABLE users DROP COLUMN account_key")
        copy.execute("PRAGMA user_version=10")
    archive = tmp_path / "legacy.zip"
    with ZipFile(archive, "w") as output:
        output.write(legacy, "server.sqlite")
    dest = tmp_path / "migrated"
    assert restore(archive, dest, path) == ["alice", "bob"]
    with connect(dest / "server.sqlite") as db:
        assert not db.execute("SELECT 1 FROM invitations").fetchone()
        with pytest.raises(Unauthorized):
            current_login(db, token)
        with pytest.raises(Unauthorized):
            sign_in(db, "alice", "first", lifetime=60)


def test_restore_fails_closed_and_leaves_no_partial_data(source, tmp_path):
    path, _ = source
    dest = tmp_path / "output"
    broken = tmp_path / "bad.zip"
    image = encode_avatar(Image.new("RGB", SIZE, "blue"))
    for name, data in (
        ("../outside", b"unsafe"),
        ("avatars/" + "a" * 32 + ".webp", image),
        ("avatars/" + "b" * 32 + ".webp", b"invalid"),
        ("avatars/" + "c" * 32 + ".webp", b"x" * 500001),
    ):
        with ZipFile(broken, "w") as output:
            output.write(path, "server.sqlite")
            output.writestr(name, data)
        with pytest.raises(ValueError):
            restore(broken, dest, path)
        assert not dest.exists() and not (tmp_path / "outside").exists()
    broken.write_bytes(b"not a zip")
    with pytest.raises(BadZipFile):
        restore(broken, dest)
    with ZipFile(broken, "w") as output:
        output.writestr("server.sqlite", b"invalid sqlite")
    with pytest.raises(sqlite3.DatabaseError):
        restore(broken, dest)
    with connect(path) as db:
        db.execute("CREATE VIEW unexpected AS SELECT * FROM users")
    with ZipFile(broken, "w") as output:
        output.write(path, "server.sqlite")
    with pytest.raises(ValueError):
        restore(broken, dest)
    assert not dest.exists()
