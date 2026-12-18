import socket
import sqlite3
import ssl
import time
from unittest.mock import Mock

import httpx
import pytest
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QSystemTrayIcon,
)

from server.admin import AdminPanel
from server.admin_tasks import restore_offline
from server.backups import snapshots
from server.database import connect
from server.identity import register, sign_in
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


def test_tray_keeps_https_live_and_explicit_quit_stops_it(qtbot, tmp_path, tls_files):
    view = panel(qtbot, tmp_path, tls_files)
    tray = Mock()
    view.attach_tray(tray)
    view.create = True
    view.start_button.click()
    try:
        qtbot.waitUntil(view.stop_button.isEnabled)
        tray.show.assert_called_once()
        assert "activo" in tray.setToolTip.call_args.args[0]
        view.invite.click()
        qtbot.waitUntil(lambda: view.task is None)
        assert view.secret.text()
        view.close()
        assert not view.isVisible() and not view.secret.text()
        url = f"https://127.0.0.1:{view.port.value()}/health"
        context = ssl.create_default_context(cafile=str(tls_files[0]))
        assert httpx.get(url, verify=context, trust_env=False).status_code == 200
        view.tray_clicked(QSystemTrayIcon.ActivationReason.Trigger)
        assert view.isVisible()
        view.close()
        with qtbot.waitSignal(view.closed, timeout=5000):
            view.menu.actions()[-1].trigger()
        assert view.worker is None
        tray.hide.assert_called()
    finally:
        if view.worker:
            view.quit_server()
            qtbot.waitUntil(lambda: view.worker is None)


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


def test_panel_maintenance_and_restored_access(qtbot, tmp_path, tls_files, monkeypatch):
    view = panel(qtbot, tmp_path, tls_files)
    view.create = True
    database = view.config().database
    view.start_button.click()
    try:
        qtbot.waitUntil(view.stop_button.isEnabled)
        assert not view.restore.isEnabled()
        view.invite.click()
        qtbot.waitUntil(lambda: view.task is None)
        assert view.secret.echoMode() == QLineEdit.EchoMode.Password
        view.reveal.click()
        assert view.secret.echoMode() == QLineEdit.EchoMode.Normal
        invitation = view.secret.text()
        assert invitation
        with connect(database) as db:
            register(db, "alice", "before", invitation)
        view.expire.start(10)
        qtbot.waitUntil(lambda: not view.secret.text())
        view.backup.click()
        qtbot.waitUntil(lambda: view.task is None)
        assert "verificada" in view.result.text()
        archive = snapshots(database)[-1]
        with pytest.raises(OSError):
            restore_offline(archive, tmp_path / "blocked", database, 30)
        assert not (tmp_path / "blocked").exists()
        view.stop_button.click()
        qtbot.waitUntil(lambda: view.worker is None)
        assert view.restore.isEnabled() and not view.invite.isEnabled()
        monkeypatch.setattr(
            QFileDialog, "getOpenFileName", lambda *a: (str(archive), "")
        )
        monkeypatch.setattr(
            QFileDialog, "getExistingDirectory", lambda *a: str(tmp_path)
        )

        def select_lost(dialog):
            for button in dialog.buttons():
                if button.text() == "Sin base vigente":
                    button.click()
                    return
            pytest.fail("Missing restore option")

        monkeypatch.setattr(QMessageBox, "exec", select_lost)
        view.restore.click()
        qtbot.waitUntil(lambda: view.task is None)
        assert "alice" in view.result.text()
        restored = view.config().database
        assert restored != database and restored.exists()
        monkeypatch.setattr(
            QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes
        )
        view.start_button.click()
        qtbot.waitUntil(view.stop_button.isEnabled)
        monkeypatch.setattr(QInputDialog, "getText", lambda *a: ("alice", True))
        view.recover.click()
        qtbot.waitUntil(lambda: view.task is None)
        code = view.secret.text()
        assert code and code != invitation
        context = ssl.create_default_context(cafile=str(tls_files[0]))
        with httpx.Client(
            base_url=f"https://127.0.0.1:{view.port.value()}",
            verify=context,
            trust_env=False,
        ) as api:
            body = {"login": "alice", "password": "after", "code": code}
            assert api.post("/auth/recover", json=body).status_code == 204
        with connect(restored) as db:
            sign_in(db, "alice", "after", lifetime=60)
        with connect(database) as db:
            sign_in(db, "alice", "before", lifetime=60)
        view.settings.sync()
        settings = (tmp_path / "panel.ini").read_text()
        assert code not in settings and invitation not in settings
    finally:
        view.close()
        qtbot.waitUntil(lambda: view.worker is None and view.task is None)
    assert not view.secret.text()
