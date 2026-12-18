import pytest

from client.recovery import Recovery


def test_heartbeat_jitter_and_cancellation():
    recovery = Recovery("alice")
    ping = recovery.heartbeat()
    recovery.pong("stale")
    assert recovery.heartbeat() is None
    for maximum in (1000, 2000, 4000, 8000, 16000, 30000, 30000):
        assert maximum // 2 <= recovery.disconnected() <= maximum
    recovery.synchronize({"items": [], "cursor": 0, "has_more": False})
    assert recovery.disconnected() <= 1000
    recovery.compose("bob", "test")
    recovery.close()
    recovery.pong(ping["id"])
    assert recovery.heartbeat() is None
    assert recovery.disconnected() is None
    assert recovery.retries() == []


def test_sync_does_not_skip_gaps_or_duplicate_live_messages():
    recovery = Recovery("bob")
    pending = recovery.compose("alice", "hi")
    live = {"message_id": 8, "sender": "alice", "client_id": pending["id"]}
    assert recovery.received(live)
    assert recovery.cursor == 0
    assert recovery.retries() == [pending]
    earlier = {**live, "message_id": 3}
    own = {**live, "message_id": 6, "sender": "bob"}
    page = {"items": [earlier, own, live], "cursor": 8, "has_more": False}
    assert recovery.synchronize(page) == [earlier, own]
    assert recovery.cursor == 8
    assert recovery.retries() == []
    assert not recovery.received(live)
    assert not recovery.synchronize(page)


def test_no_automatic_replay_after_retry_window(monkeypatch):
    now = 0
    monkeypatch.setattr("client.recovery.time.monotonic", lambda: now)
    recovery = Recovery("alice")
    old = recovery.compose("bob", "old")
    now += 30 * 86400
    recent = recovery.compose("bob", "recent")
    with pytest.raises(TimeoutError):
        recovery.retries()
    assert recovery.expired_attempts() == [old["id"]]
    assert recovery.take_failed(old["id"]) == old["payload"]
    assert recovery.take_failed(old["id"]) is None
    assert recovery.retries() == [recent]
