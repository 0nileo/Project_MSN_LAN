import asyncio

import pytest

from server import retention
from server.database import connect


def test_cleanup_batches_and_exact_boundaries(tmp_path, monkeypatch):
    monkeypatch.setenv("MSN_RETENTION_DAYS", "30")
    path = tmp_path / "test.sqlite"
    now = 100 * retention.DAY
    with connect(path) as db, db:
        db.execute("INSERT INTO users(login,password_hash) VALUES ('a','x'),('b','x')")
        db.execute("INSERT INTO conversations(first_id,second_id) VALUES (1,2)")
        db.executemany(
            """INSERT INTO messages(conversation_id,sender_id,client_id,body,created_at)
               VALUES(1,1,?,'test',?)""",
            [(str(i), now - 30 * retention.DAY) for i in range(501)]
            + [("new", now - 30 * retention.DAY + 1)],
        )
    retention.cleanup(path, now=now)
    retention.cleanup(path, now=now)
    with connect(path) as db:
        assert db.execute("SELECT client_id FROM messages").fetchall() == [("new",)]
        assert db.execute("SELECT count(*) FROM expired_sends").fetchone() == (501,)
    retention.cleanup(path, now=now + 30 * retention.DAY)
    with connect(path) as db:
        assert db.execute("SELECT count(*) FROM expired_sends").fetchone() == (1,)


def test_daily_schedule_and_shutdown(tmp_path, monkeypatch):
    calls = []
    path = tmp_path / "daily.sqlite"

    async def simulate():
        stop = asyncio.Event()

        async def tick(waiter, *, timeout):
            assert timeout == 86400
            if calls:
                stop.set()
                return await waiter
            waiter.close()
            raise TimeoutError

        monkeypatch.setattr(asyncio, "wait_for", tick)
        monkeypatch.setattr(retention, "cleanup", calls.append)
        await retention.periodic_cleanup(path, stop)

    asyncio.run(simulate())
    assert calls == [path]


def test_invalid_retention_fails_before_writing(tmp_path, monkeypatch):
    monkeypatch.setenv("MSN_RETENTION_DAYS", "0")
    path = tmp_path / "unused.sqlite"
    with pytest.raises(ValueError):
        retention.cleanup(path)
    assert not path.exists()
