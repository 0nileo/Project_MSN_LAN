import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Event
from zipfile import ZipFile

import pytest
from PIL import Image

from server import backups
from server.avatars import avatar_path, replace_avatar
from server.database import connect, open_wal
from server.identity import register, sign_in
from server.invitations import issue_invitation
from server.retention import DAY
from shared.avatars import SIZE, encode_avatar


@pytest.fixture
def account(tmp_path):
    path = tmp_path / "test.sqlite"
    with connect(path) as db:
        register(db, "alice", "test-password", issue_invitation(db))
        issue_invitation(db)
        token = sign_in(db, "alice", "test-password", lifetime=600).token
    data = encode_avatar(Image.new("RGB", SIZE, "red"))
    version = replace_avatar(path, token, data)["avatar_version"]
    return path, token, version


def test_live_wal_snapshot_is_standalone_and_sanitized(account, tmp_path):
    database, _, _ = account
    snapshot = tmp_path / "snapshot.sqlite"
    with closing(open_wal(database)):
        with connect(database) as db, db:
            db.execute("UPDATE users SET display_name = 'Current'")
        with ZipFile(backups.create_backup(database)) as archive:
            snapshot.write_bytes(archive.read("server.sqlite"))
        with connect(snapshot) as db:
            assert db.execute("PRAGMA journal_mode").fetchone() == ("delete",)
            assert db.execute(
                "SELECT display_name, password_hash FROM users"
            ).fetchone() == ("Current", "")
            assert not db.execute("SELECT 1 FROM sessions").fetchone()
            assert not db.execute("SELECT 1 FROM invitations").fetchone()
            backups.check_database(db)
    with closing(open_wal(database)), connect(database) as db:
        assert db.execute("SELECT display_name FROM users").fetchone() == ("Current",)
        assert db.execute("SELECT 1 FROM sessions").fetchone()


def test_snapshot_rotation_and_failed_copy(account, tmp_path):
    database, _, version = account
    media = avatar_path(database, version)
    media.with_name("orphan.webp").write_bytes(b"unreferenced")
    first = backups.create_backup(database)
    other = first.with_name("other.zip")
    other.write_bytes(b"unrelated")
    saved = [backups.create_backup(database) for _ in range(3)]
    assert backups.snapshots(database) == saved
    assert not first.exists() and other.exists()
    with ZipFile(saved[0]) as archive:
        assert set(archive.namelist()) == {"server.sqlite", f"avatars/{media.name}"}
        assert archive.read(f"avatars/{media.name}") == media.read_bytes()
        snapshot = tmp_path / "copied.sqlite"
        snapshot.write_bytes(archive.read("server.sqlite"))
    with connect(snapshot) as db:
        backups.check_database(db)
        assert db.execute("SELECT avatar_version FROM users").fetchone() == (version,)
        assert not db.execute("SELECT 1 FROM sessions").fetchone()
        assert not db.execute("SELECT 1 FROM invitations").fetchone()
    with connect(database) as db:
        assert db.execute("SELECT 1 FROM sessions").fetchone()
        assert db.execute("SELECT 1 FROM invitations").fetchone()
    media.unlink()
    with pytest.raises(FileNotFoundError):
        backups.create_backup(database)
    assert set(first.parent.iterdir()) == {*saved, other}


def test_avatar_deleted_during_backup_is_still_in_snapshot(account, monkeypatch):
    path, token, version = account
    ready, resume = Event(), Event()
    media = avatar_path(path, version)

    def pause(*args):
        ready.set()
        assert resume.wait(5)
        return avatar_path(*args)

    monkeypatch.setattr(backups, "avatar_path", pause)
    with ThreadPoolExecutor(max_workers=2) as pool:
        copy = pool.submit(backups.create_backup, path)
        assert ready.wait(5)
        update = pool.submit(replace_avatar, path, token, None)
        try:
            deadline = time.monotonic() + 4
            with connect(path) as db:
                while db.execute("SELECT avatar_version FROM users").fetchone()[0]:
                    assert time.monotonic() < deadline
                    time.sleep(0.01)
            assert media.exists()
        finally:
            resume.set()
        assert update.result()["avatar_version"] is None
        with ZipFile(copy.result()) as archive:
            assert f"avatars/{media.name}" in archive.namelist()
    assert not media.exists()


def test_backup_due_after_restart_and_shutdown(account, monkeypatch):
    path, _, _ = account
    assert backups.backup_if_due(path) == DAY
    (first,) = backups.snapshots(path)
    stamp = first.stat().st_mtime
    monkeypatch.setattr(backups.time, "time", lambda: stamp + DAY - 1)
    assert backups.backup_if_due(path) == 1
    monkeypatch.setattr(backups.time, "time", lambda: stamp + DAY)
    assert backups.backup_if_due(path) == DAY
    assert len(backups.snapshots(path)) == 2

    async def simulate():
        stop = asyncio.Event()

        def fail(_):
            raise OSError("private details")

        async def tick(waiter, *, timeout):
            assert timeout == 3600
            stop.set()
            await waiter

        monkeypatch.setattr(backups, "backup_if_due", fail)
        monkeypatch.setattr(asyncio, "wait_for", tick)
        await backups.periodic_backup(path, stop)

    asyncio.run(simulate())


def test_interrupted_rotation_retries_without_a_new_copy(account, monkeypatch):
    path, _, _ = account
    saved = [backups.create_backup(path) for _ in range(3)]
    file_type = type(path)
    unlink = file_type.unlink

    def blocked(file, *args, **kwargs):
        if file == saved[0]:
            raise PermissionError
        return unlink(file, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(file_type, "unlink", blocked)
        with pytest.raises(PermissionError):
            backups.create_backup(path)
    all_files = backups.snapshots(path)
    assert len(all_files) == 4
    assert 0 < backups.backup_if_due(path) <= DAY
    assert backups.snapshots(path) == all_files[1:]
