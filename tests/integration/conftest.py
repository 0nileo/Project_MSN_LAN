import asyncio
import shutil
import socket
import subprocess
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import pytest
import uvicorn

from server.main import create_app


@pytest.fixture
def tls_files(tmp_path):
    return issue_test_certificates(tmp_path)


@pytest.fixture
def different_ca(tmp_path):
    directory = tmp_path / "other"
    directory.mkdir()
    return issue_test_certificates(directory)[0]


def issue_test_certificates(tmp_path):
    openssl = shutil.which("openssl") or r"C:\Program Files\Git\usr\bin\openssl.exe"
    if not Path(openssl).is_file():
        pytest.fail("OpenSSL required for temporary TLS certificates")
    cert = tmp_path / "cert.pem"
    ca = tmp_path / "ca.pem"
    ca_key = tmp_path / "ca.key"
    csr = tmp_path / "server.csr"
    key = tmp_path / "key.pem"
    config = tmp_path / "test.cnf"
    config.write_text(
        "[req]\ndistinguished_name=dn\nx509_extensions=root\nprompt=no\n"
        "[dn]\nCN=Local Test CA\n[root]\nbasicConstraints=critical,CA:TRUE\n"
        "keyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n"
        "[ext]\nsubjectAltName=IP:127.0.0.1\n"
        "basicConstraints=critical,CA:FALSE\nextendedKeyUsage=serverAuth\n"
        "keyUsage=critical,digitalSignature,keyEncipherment\n"
        "subjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid\n",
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
            str(ca),
            "-keyout",
            str(ca_key),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            openssl,
            "req",
            "-new",
            "-nodes",
            "-newkey",
            "rsa:2048",
            "-config",
            str(config),
            "-subj",
            "/CN=127.0.0.1",
            "-out",
            str(csr),
            "-keyout",
            str(key),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            openssl,
            "x509",
            "-req",
            "-in",
            str(csr),
            "-CA",
            str(ca),
            "-CAkey",
            str(ca_key),
            "-CAcreateserial",
            "-days",
            "1",
            "-extfile",
            str(config),
            "-extensions",
            "ext",
            "-out",
            str(cert),
        ],
        check=True,
        capture_output=True,
    )
    return ca, key


@pytest.fixture
def https_server(tmp_path, tls_files):
    with serve_tls(tmp_path / "auth.sqlite", *tls_files) as url:
        yield url, tls_files[0]


@pytest.fixture
def restartable_server(tmp_path, tls_files):
    def start():
        return serve_tls(tmp_path / "auth.sqlite", *tls_files)

    return start


@contextmanager
def serve_tls(database, ca, key):
    app = create_app(database)
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            ssl_certfile=str(ca.with_name("cert.pem")),
            ssl_keyfile=str(key),
            proxy_headers=False,
            access_log=False,
            ws="websockets-sansio",
            ws_max_size=65536,
            log_config=None,
        )
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"https://127.0.0.1:{sock.getsockname()[1]}"

        def serve():
            asyncio.run(
                server.serve(sockets=[sock]), loop_factory=asyncio.SelectorEventLoop
            )

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while (
                not server.started and thread.is_alive() and time.monotonic() < deadline
            ):
                time.sleep(0.01)
            assert server.started
            yield url
        finally:
            server.should_exit = True
            thread.join(5)
            assert not thread.is_alive()
