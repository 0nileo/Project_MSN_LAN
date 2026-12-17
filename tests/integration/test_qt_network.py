import json
from urllib.parse import urlsplit

import pytest

from client.network import Network
from client.profile import Profile
from server.database import connect
from server.identity import register, sign_in
from server.invitations import issue_invitation


def test_public_profile_only(tmp_path, tls_files, qapp):
    cert, key = tls_files
    path = tmp_path / "server.json"
    profile = Profile("192.168.1.8", 8443, cert.read_text())
    profile.save(path)
    assert Profile.read(path).fingerprint == profile.fingerprint
    with pytest.raises(FileExistsError):
        profile.save(path)
    with pytest.raises(ValueError):
        Profile("192.168.1.8", 8443, key.read_text())
    with pytest.raises(ValueError):
        Profile("8.8.8.8", 443, cert.read_text())
    path.write_text(json.dumps({**json.loads(path.read_text()), "token": "fake"}))
    with pytest.raises(ValueError):
        Profile.read(path)


def test_qt_https_and_wss(tmp_path, https_server, qtbot):
    url, cert = https_server
    with connect(tmp_path / "auth.sqlite") as db:
        register(db, "alice", "test-password", issue_invitation(db))
        token = sign_in(db, "alice", "test-password", lifetime=60).token
    net = Network(Profile("127.0.0.1", urlsplit(url).port, cert.read_text()))
    errors = []
    net.http.sslErrors.connect(
        lambda _, issues: errors.extend(issue.errorString() for issue in issues)
    )
    with qtbot.waitSignal(net.completed, timeout=6000) as result:
        net.request("/auth/me", token)
    assert result.args == ["/auth/me", 200, {"login": "alice"}], errors
    with qtbot.waitSignal(net.received, timeout=6000) as ready:
        net.open(token)
    assert ready.args[0]["type"] == "ready"
    with qtbot.waitSignal(net.disconnected, timeout=6000):
        net.socket.close()


def test_untrusted_ca_rejects_both_transports(https_server, different_ca, qtbot):
    url, _ = https_server
    net = Network(Profile("127.0.0.1", urlsplit(url).port, different_ca.read_text()))
    with qtbot.waitSignal(net.completed, timeout=6000) as result:
        with qtbot.waitSignal(net.tls_failed, timeout=6000):
            net.request("/health")
    assert result.args[1] == 0
    with qtbot.waitSignal(net.tls_failed, timeout=6000):
        net.open("test-token")
    net.socket.abort()
