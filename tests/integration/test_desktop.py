import sqlite3
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import urlsplit

from PIL import Image
from PySide6.QtCore import QSettings, Qt

from client.credentials import Credentials
from client.desktop import Desktop
from client.profile import Profile
from server.database import connect
from server.invitations import issue_invitation


def make_desktop(tmp_path, qtbot, name, profile):
    settings = QSettings(str(tmp_path / f"{name}.ini"), QSettings.Format.IniFormat)
    store = Mock(spec=Credentials)
    store.read.return_value = ""
    store.target = Credentials.target
    desktop = Desktop(settings, store)
    qtbot.addWidget(desktop.signin)
    qtbot.addWidget(desktop.contacts)
    desktop.start()
    desktop.use_profile(profile)
    return desktop


def sign_up(desktop, tmp_path, name, qtbot):
    view = desktop.signin
    with connect(tmp_path / "auth.sqlite") as db:
        code = issue_invitation(db)
    view.toggle.click()
    view.name.setText(name)
    view.password.setText("test-password")
    view.invitation.setText(code)
    view.submit.click()
    qtbot.waitUntil(lambda: not view.toggle.isChecked(), timeout=6000)
    view.password.setText("test-password")
    view.remember.setChecked(True)
    view.submit.click()
    qtbot.waitUntil(desktop.heartbeat.isActive, timeout=6000)
    assert desktop.contacts.isVisible()
    assert not view.password.text()
    desktop.credentials.write.assert_called_once_with(
        desktop.net.profile, desktop.token
    )


def test_password_rotation_keeps_chat_and_session(qtbot, tmp_path, https_server):
    url, ca = https_server
    profile = Profile("127.0.0.1", urlsplit(url).port, ca.read_text())
    alice = make_desktop(tmp_path, qtbot, "alice", profile)
    sign_up(alice, tmp_path, "alice", qtbot)
    old = alice.token
    recovery = alice.recovery
    chat = alice.chat_for("bob")
    chat.input.setPlainText("Borrador")
    alice.contacts.password.click()
    dialog = alice.password
    for current in ("wrong", "test-password"):
        dialog.current.setText(current)
        dialog.new.setText("changed-password")
        dialog.repeat.setText("changed-password")
        dialog.save.click()
        qtbot.waitUntil(lambda: not alice.changing_password)
        assert not dialog.current.text() and not dialog.new.text()
        if current == "wrong":
            assert dialog.isVisible()
            assert alice.token == old
            assert alice.heartbeat.isActive()
    qtbot.waitUntil(alice.heartbeat.isActive)
    assert alice.token and alice.token != old
    assert alice.recovery is recovery
    assert alice.chats["bob"].input.toPlainText() == "Borrador"
    assert not dialog.isVisible() and alice.contacts.isVisible()
    alice.credentials.write.assert_called_with(profile, alice.token)
    alice.contacts.logout.click()
    qtbot.waitUntil(alice.signin.isVisible)


def test_recover_failed_send_without_losing_new_draft(
    qtbot, tmp_path, https_server, monkeypatch
):
    url, ca = https_server
    profile = Profile("127.0.0.1", urlsplit(url).port, ca.read_text())
    alice = make_desktop(tmp_path, qtbot, "alice", profile)
    bob = make_desktop(tmp_path, qtbot, "bob", profile)
    sign_up(alice, tmp_path, "alice", qtbot)
    sign_up(bob, tmp_path, "bob", qtbot)
    qtbot.waitUntil(lambda: alice.names == ["bob"])
    alice.contacts.people.itemActivated.emit(alice.contacts.people.item(0))
    chat = alice.chats["bob"]
    original = "Hola <b>Bob</b>\n¿Estás?"
    with monkeypatch.context() as patch:
        patch.setattr(
            "server.realtime.persist", Mock(side_effect=sqlite3.OperationalError)
        )
        chat.input.setPlainText(original)
        chat.send.click()
        chat.input.setPlainText("Otro borrador")
        qtbot.waitUntil(chat.restore.isVisible)
        assert not chat.restore.isEnabled()
        assert chat.input.toPlainText() == "Otro borrador"
        assert alice.recovery.retries() == []
        assert not alice.sending
    chat.input.clear()
    chat.restore.click()
    assert chat.input.toPlainText() == original
    assert not chat.restore.isVisible()
    chat.send.click()
    qtbot.waitUntil(lambda: bob.counts.get("alice") == 1)
    qtbot.waitUntil(lambda: chat.log.count() == 1)
    assert original in chat.log.item(0).text()
    for user in (bob, alice):
        user.contacts.logout.click()
        qtbot.waitUntil(user.signin.isVisible)


def test_avatar_live_cache(qtbot, tmp_path, https_server):
    url, ca = https_server
    profile = Profile("127.0.0.1", urlsplit(url).port, ca.read_text())
    alice = make_desktop(tmp_path, qtbot, "alice", profile)
    bob = make_desktop(tmp_path, qtbot, "bob", profile)
    sign_up(alice, tmp_path, "alice", qtbot)
    sign_up(bob, tmp_path, "bob", qtbot)
    qtbot.waitUntil(lambda: alice.names == ["bob"] and bob.names == ["alice"])
    alice.contacts.people.itemActivated.emit(alice.contacts.people.item(0))
    bob.contacts.profile.click()
    path = tmp_path / "avatar.png"
    Image.new("RGBA", (1200, 600), "red").save(path)
    bob.avatars.select(path)
    crop = bob.avatars.crop
    qtbot.waitUntil(crop.isVisible)
    crop.sliders[0].setValue(20)
    assert crop.box() == (352, 96, 672, 416)
    crop.accept()
    for user in (bob, alice):
        qtbot.waitUntil(lambda: "bob" in user.avatars.icons)
    picture = alice.chats["bob"].picture.pixmap().toImage()
    assert picture.pixelColor(10, 10).red() > 240
    bob.profile.remove_avatar.click()
    for user in (bob, alice):
        qtbot.waitUntil(lambda: "bob" not in user.avatars.icons)
    bob.profile.reject()
    for user in (bob, alice):
        user.contacts.logout.click()
        qtbot.waitUntil(user.signin.isVisible)


def test_desktop_registration_directory_and_logout(qtbot, tmp_path, https_server):
    url, ca = https_server
    profile = Profile("127.0.0.1", urlsplit(url).port, ca.read_text())
    alice = make_desktop(tmp_path, qtbot, "alice", profile)
    bob = make_desktop(tmp_path, qtbot, "bob", profile)
    stylesheet = Path("client/theme.qss").read_text(encoding="utf-8")
    alice.signin.setStyleSheet(stylesheet)
    alice.contacts.setStyleSheet(stylesheet)
    sign_up(alice, tmp_path, "alice", qtbot)
    sign_up(bob, tmp_path, "bob", qtbot)
    qtbot.waitUntil(lambda: alice.names == ["bob"] and bob.names == ["alice"])
    assert alice.contacts.people.count() == 1
    assert "bob" in alice.contacts.people.item(0).text()
    bob.contacts.profile.click()
    bob.profile.display.setText("Roberto")
    bob.profile.message.setText("Un <b>mensaje</b> personal")
    bob.profile.save.click()
    qtbot.waitUntil(lambda: "Roberto (bob)" in alice.contacts.people.item(0).text())
    assert "<b>mensaje</b>" in alice.contacts.people.item(0).text()
    alice.contacts.people.itemActivated.emit(alice.contacts.people.item(0))
    outgoing = alice.chats["bob"]
    assert outgoing.title.text() == "Roberto"
    outgoing.input.setPlainText("<b>Prueba</b>\nSegunda línea")
    qtbot.keyClick(outgoing.input, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: bob.counts.get("alice") == 1)
    qtbot.waitUntil(lambda: outgoing.log.count() == 1)
    assert not bob.chats
    bob.contacts.people.itemActivated.emit(bob.contacts.people.item(0))
    incoming = bob.chats["alice"]
    qtbot.waitUntil(lambda: incoming.log.count() == 1)
    assert "<b>Prueba</b>\nSegunda línea" in incoming.log.item(0).text()
    qtbot.waitUntil(lambda: bob.counts.get("alice") == 0)
    incoming.input.setPlainText("Respuesta")
    incoming.send.click()
    qtbot.waitUntil(lambda: outgoing.log.count() == 2)
    assert "Respuesta" in outgoing.log.item(1).text()
    incoming.showMinimized()
    outgoing.input.setPlainText("Pendiente")
    outgoing.send.click()
    qtbot.waitUntil(lambda: bob.counts.get("alice") == 1)
    incoming.check_visible()
    assert not bob.reading
    assert bob.counts["alice"] == 1
    bob.contacts.status.setCurrentIndex(bob.contacts.status.findData("away"))
    bob.change_status()
    qtbot.waitUntil(lambda: alice.presence["bob"]["status"] == "away")
    outgoing.nudge.click()
    qtbot.waitUntil(lambda: incoming.log.count() == 4)
    assert incoming.isMinimized()
    assert "zumbido" in incoming.log.item(3).text()
    alice.credentials.read.return_value = alice.token
    alice.stop()
    alice.contacts.hide()
    alice.use_profile(profile)
    qtbot.waitUntil(alice.heartbeat.isActive)
    assert alice.recovery.login == "alice"
    for user in (bob, alice):
        user.contacts.logout.click()
        qtbot.waitUntil(user.signin.isVisible)
        assert not user.token
        user.credentials.forget.assert_called_once_with(profile)
