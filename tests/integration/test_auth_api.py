import shutil
import socket
import ssl
import subprocess
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from server.database import connect
from server.invitations import issue_invitation
from server.main import create_app


def test_transport_validation_and_throttle(tmp_path):
    path = tmp_path / "auth.sqlite"
    app = create_app(path)
    with TestClient(app) as client:
        assert client.get("/auth/me").status_code == 403
    with TestClient(app, base_url="https://localhost") as client:
        assert client.get("/auth/me").status_code == 401
        bad = {"login": "alice", "password": "fake-secret", "user_id": 1}
        result = client.post("/auth/login", json=bad)
        assert result.status_code == 422
        assert "fake-secret" not in result.text
        for _ in range(9):
            assert client.post("/auth/login", json=bad).status_code == 422
        assert client.post("/auth/login", json=bad).status_code == 429
    assert not path.exists()


@pytest.fixture
def https_server(tmp_path):
    openssl = shutil.which("openssl") or r"C:\Program Files\Git\usr\bin\openssl.exe"
    if not Path(openssl).is_file():
        pytest.fail("OpenSSL required for temporary TLS certificates")
    cert = tmp_path / "cert.pem"
    key = tmp_path / "key.pem"
    config = tmp_path / "test.cnf"
    config.write_text(
        "[req]\ndistinguished_name=dn\nx509_extensions=ext\nprompt=no\n"
        "[dn]\nCN=localhost\n[ext]\nsubjectAltName=IP:127.0.0.1\n"
        "basicConstraints=critical,CA:FALSE\nextendedKeyUsage=serverAuth\n"
        "subjectKeyIdentifier=hash\n",
        encoding="ascii",
    )
    subprocess.run(
        [
            openssl,
            "req",
            "-x509",
            "-nodes",
            "-newkey",
            "rsa:2048",
            "-days",
            "1",
            "-config",
            str(config),
            "-out",
            str(cert),
            "-keyout",
            str(key),
        ],
        check=True,
        capture_output=True,
    )
    app = create_app(tmp_path / "auth.sqlite")
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            ssl_certfile=str(cert),
            ssl_keyfile=str(key),
            proxy_headers=False,
            access_log=False,
            ws="none",
            log_config=None,
        )
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"https://127.0.0.1:{sock.getsockname()[1]}"
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while (
                not server.started and thread.is_alive() and time.monotonic() < deadline
            ):
                time.sleep(0.01)
            assert server.started
            yield url, cert
        finally:
            server.should_exit = True
            thread.join(5)
            assert not thread.is_alive()


def test_two_accounts_over_verified_tls(tmp_path, https_server):
    url, cert = https_server
    with pytest.raises(httpx.ConnectError, match="CERTIFICATE_VERIFY_FAILED"):
        httpx.get(url + "/health", trust_env=False)
    context = ssl.create_default_context(cafile=str(cert))
    with httpx.Client(base_url=url, verify=context, trust_env=False) as client:
        headers = {}
        for name in ("alice", "bob"):
            with connect(tmp_path / "auth.sqlite") as db:
                code = issue_invitation(db)
            body = {"login": name, "password": "local-test-password"}
            data = {**body, "invitation": code}
            assert client.post("/auth/register", json=data).status_code == 201
            assert client.post("/auth/register", json=data).status_code == 400
            result = client.post("/auth/login", json=body)
            assert result.status_code == 200
            assert result.headers["cache-control"] == "no-store"
            token = result.json()["token"]
            headers[name] = {"Authorization": f"Bearer {token}"}
            assert client.get("/auth/me", headers=headers[name]).json() == {
                "login": name
            }
        old = headers["bob"]
        replacement = client.post("/auth/login", json={**body, "remember": True})
        assert replacement.json()["expires_at"] > result.json()["expires_at"]
        assert client.get("/auth/me", headers=old).status_code == 401
        assert client.post("/auth/logout", headers=old).status_code == 401
        token = replacement.json()["token"]
        headers["bob"] = {"Authorization": f"Bearer {token}"}
        for auth in headers.values():
            assert client.post("/auth/logout", headers=auth).status_code == 204
            assert client.get("/auth/me", headers=auth).status_code == 401
