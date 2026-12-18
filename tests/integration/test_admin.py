import socket
import sqlite3
import ssl
import time

import httpx
import pytest
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QMessageBox

from server.admin import AdminPanel
from server.database import connect
from server.retention import DAY


def panel(qtbot, tmp_path, tls_files):
    ca, key = tls_files
    settings = QSettings(str(tmp_path / "panel.ini"), QSettings.Format.IniFormat)
    view = AdminPanel(settings)
    qtbot.addWidget(view)
    view.paths["database"].setText(str(tmp_path / "admin.sqlite"))
    view.paths["certificate"].setText(str(ca.with_name("cert.pem")))
    view.paths["key"].setText(str(key))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        view.port.setValue(sock.getsockname()[1])
    view.show()
    return view


def test_panel_starts_tls_and_locks_database(qtbot, tmp_path, tls_files):
    view = panel(qtbot, tmp_path, tls_files)
    view.create = True
    view.days.setValue(7)
    cfg = view.config()
    ticks = []
    QTimer.singleShot(1, lambda: ticks.append(True))
    view.start_button.click()
    try:
        qtbot.waitUntil(view.stop_button.isEnabled)
        assert ticks and not view.form.isEnabled()
        assert view.settings.value("days", type=int) == 7
        url = f"https://127.0.0.1:{cfg.port}/health"
        context = ssl.create_default_context(cafile=str(tls_files[0]))
        assert httpx.get(url, verify=context, trust_env=False).json() == {
            "status": "ok"
        }
        with pytest.raises(httpx.ConnectError):
            httpx.get(url, trust_env=False)
        second = panel(qtbot, tmp_path, tls_files)
        second.start_button.click()
        qtbot.waitUntil(lambda: second.worker is None)
        assert "ocupada" in second.status.text()
    finally:
        view.stop_server()
        qtbot.waitUntil(lambda: view.worker is None)
    assert view.form.isEnabled()
    assert "detenido" in view.status.text()
    assert cfg.database.exists()
    assert not cfg.database.with_suffix(".sqlite.lock").exists()


def test_panel_rejects_wan_missing_database_and_wrong_key(qtbot, tmp_path, tls_files):
    view = panel(qtbot, tmp_path, tls_files)
    view.create = True
    for host in ("0.0.0.0", "8.8.8.8", "localhost", "::"):
        view.host.setText(host)
        view.start_button.click()
        assert view.worker is None and "IPv4" in view.status.text()
    view.host.setText("127.0.0.1")
    view.paths["key"].setText(str(tls_files[0].with_name("ca.key")))
    view.start_button.click()
    qtbot.waitUntil(lambda: view.worker is None)
    assert "TLS" in view.status.text()
    view.create = False
    view.settings.setValue("database", str(view.config().database))
    view.start_button.click()
    qtbot.waitUntil(lambda: view.worker is None)
    assert "Falta" in view.status.text()
    assert not view.config().database.exists()
    with sqlite3.connect(view.config().database) as other:
        other.execute("CREATE TABLE unrelated (data TEXT)")
    view.start_button.click()
    qtbot.waitUntil(lambda: view.worker is None)
    with sqlite3.connect(view.config().database) as other:
        assert other.execute("PRAGMA user_version").fetchone() == (0,)
        assert other.execute("SELECT name FROM sqlite_schema").fetchall() == [
            ("unrelated",)
        ]


def test_retention_change_requires_confirmation(
    qtbot, tmp_path, tls_files, monkeypatch
):
    view = panel(qtbot, tmp_path, tls_files)
    path = view.config().database
    with connect(path) as db, db:
        db.execute("INSERT INTO users(login,password_hash) VALUES ('a','x'),('b','x')")
        db.execute("INSERT INTO conversations(first_id,second_id) VALUES (1,2)")
        db.execute(
            """INSERT INTO messages
            (conversation_id,sender_id,client_id,body,created_at)
            VALUES (1,1,'old','old',?)""",
            (int(time.time()) - 8 * DAY,),
        )
    view.days.setValue(7)
    decisions = iter([QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes])
    monkeypatch.setattr(QMessageBox, "question", lambda *a: next(decisions))
    view.start_button.click()
    assert view.worker is None
    with connect(path) as db:
        assert db.execute("SELECT 1 FROM messages").fetchone()
    view.start_button.click()
    try:
        qtbot.waitUntil(view.stop_button.isEnabled)
        with connect(path) as db:
            assert not db.execute("SELECT 1 FROM messages").fetchone()
    finally:
        view.close()
        qtbot.waitUntil(lambda: view.worker is None)
    assert not view.isVisible()
