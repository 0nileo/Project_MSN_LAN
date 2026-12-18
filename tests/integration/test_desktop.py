import sqlite3
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import urlsplit

from PIL import Image
from PySide6.QtCore import QPointF, QSettings, Qt

from client.credentials import Credentials
from client.desktop import Desktop
from client.profile import Profile
from server.database import connect
from server.identity import issue_recovery_code, register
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
    assert view.confirm.isVisible()
    view.confirm.setText("different")
    view.submit.click()
    assert "no coinciden" in view.notice.text() and view.isEnabled()
    view.confirm.setText("test-password")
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


def test_recovery_form_over_https(qtbot, tmp_path, https_server):
    url, ca = https_server
    profile = Profile("127.0.0.1", urlsplit(url).port, ca.read_text())
    user = make_desktop(tmp_path, qtbot, "alice", profile)
    with connect(tmp_path / "auth.sqlite") as db:
        register(db, "alice", "before", issue_invitation(db))
        with db:
            db.execute("UPDATE users SET password_hash = ''")
        code = issue_recovery_code(db, "alice")
    view = user.signin
    view.recover.click()
    assert not view.remember.isVisible() and view.confirm.isVisible()
    view.name.setText("alice")
    view.password.setText("after")
    view.invitation.setText(code)
    view.submit.click()
    assert "no coinciden" in view.notice.text()
    view.confirm.setText("after")
    view.submit.click()
    qtbot.waitUntil(lambda: not view.recover.isChecked())
    assert not user.token and not view.password.text() and not view.confirm.text()
    assert not view.invitation.text()
    view.password.setText("after")
    view.submit.click()
    qtbot.waitUntil(user.heartbeat.isActive)
    user.contacts.logout.click()
    qtbot.waitUntil(view.isVisible)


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
    chat.format_bar.buttons["italic"].click()
    with monkeypatch.context() as patch:
        patch.setattr(
            "server.realtime.persist", Mock(side_effect=sqlite3.OperationalError)
        )
        chat.input.setPlainText(original)
        chat.send.click()
        chat.format_bar.buttons["italic"].click()
        chat.input.setPlainText("Otro borrador")
        qtbot.waitUntil(chat.restore.isVisible)
        assert not chat.restore.isEnabled()
        assert chat.input.toPlainText() == "Otro borrador"
        assert alice.recovery.retries() == []
        assert not alice.sending
    chat.input.clear()
    chat.restore.click()
    assert chat.input.toPlainText() == original
    assert chat.format_bar.current()["italic"]
    assert not chat.restore.isVisible()
    chat.send.click()
    qtbot.waitUntil(lambda: bob.counts.get("alice") == 1)
    qtbot.waitUntil(lambda: chat.log.count() == 1)
    assert original in chat.log.item(0).text()
    for user in (bob, alice):
        user.contacts.logout.click()
        qtbot.waitUntil(user.signin.isVisible)


def test_quick_reply_uses_chat_without_reading_or_overwriting(
    qtbot, tmp_path, https_server
):
    url, ca = https_server
    profile = Profile("127.0.0.1", urlsplit(url).port, ca.read_text())
    alice = make_desktop(tmp_path, qtbot, "alice", profile)
    bob = make_desktop(tmp_path, qtbot, "bob", profile)
    alice.notifications.allowed = lambda: False
    bob.notifications.allowed = lambda: True
    sign_up(alice, tmp_path, "alice", qtbot)
    sign_up(bob, tmp_path, "bob", qtbot)
    qtbot.waitUntil(lambda: alice.names == ["bob"] and bob.names == ["alice"])
    source = alice.chat_for("bob")
    target = bob.chat_for("alice")
    target.input.setPlainText("Otro borrador")
    target.format_bar.buttons["bold"].click()
    source.input.setPlainText("Pregunta")
    source.send.click()
    qtbot.waitUntil(lambda: "alice" in bob.notifications.popups)
    popup = bob.notifications.popups["alice"]
    assert not target.isVisible()
    assert bob.counts["alice"] == 1
    popup.reply.click()
    popup.editor.setPlainText("Respuesta rápida")
    qtbot.keyClick(popup.editor, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: source.log.count() == 2)
    assert source.log.item(1).text().endswith("Respuesta rápida")
    assert source.log.item(1).font().bold()
    assert target.input.toPlainText() == "Otro borrador"
    assert not bob.notifications.popups and not target.isVisible()
    assert bob.counts["alice"] == 1 and not bob.reading
    source.input.setPlainText("Otra pregunta")
    source.send.click()
    qtbot.waitUntil(lambda: "alice" in bob.notifications.popups)
    popup = bob.notifications.popups["alice"]
    popup.reply.click()
    popup.editor.setPlainText("Conservar")
    bob.contacts.status.setCurrentIndex(bob.contacts.status.findData("busy"))
    bob.change_status()
    assert not bob.notifications.popups
    assert target.input.toPlainText() == "Otro borrador"
    target.input.clear()
    target.restore.click()
    assert target.input.toPlainText() == "Conservar"
    for user in (bob, alice):
        user.contacts.logout.click()
        qtbot.waitUntil(user.signin.isVisible)


def test_group_directory(qtbot, tmp_path, https_server, monkeypatch):
    url, ca = https_server
    profile = Profile("127.0.0.1", urlsplit(url).port, ca.read_text())
    alice = make_desktop(tmp_path, qtbot, "alice", profile)
    bob = make_desktop(tmp_path, qtbot, "bob", profile)
    sign_up(alice, tmp_path, "alice", qtbot)
    sign_up(bob, tmp_path, "bob", qtbot)
    people = alice.contacts.people
    qtbot.waitUntil(lambda: alice.names == ["bob"] and not people.busy)

    def choose(index):
        people.menu.actions()[index].trigger()
        people.menu.close()
        qtbot.waitUntil(lambda: not people.busy)

    names = iter(["Casa", "Club"])
    monkeypatch.setattr(
        "client.groups.QInputDialog.getText", lambda *a, **kw: (next(names), True)
    )
    for _ in range(2):
        alice.contacts.groups.click()
        choose(0)
    assert "Sin agrupar" in people.item(2).text()
    assert "bob" in people.item(3).text()
    people.setCurrentRow(3)
    alice.contacts.groups.click()
    choose(1)
    assert "bob" in people.item(1).text()
    a, b = [group["id"] for group in people.groups]
    people.dragged = ("bob", a)
    drop = Mock()
    drop.position.return_value = QPointF(people.visualItemRect(people.item(2)).center())
    drop.source.return_value = bob.contacts.people
    people.dropEvent(drop)
    drop.ignore.assert_called_once()
    drop.acceptProposedAction.assert_not_called()
    drop.source.return_value = people
    people.dropEvent(drop)
    drop.acceptProposedAction.assert_called_once()
    people.dragged = None
    choose(0)
    assert [g["members"] for g in people.groups] == [["bob"], ["bob"]]
    people.offer_drop("bob", a, b, people.pos())
    choose(1)
    assert [g["members"] for g in people.groups] == [[], ["bob"]]
    assert "1/1" in people.item(1).text()
    people.itemClicked.emit(people.item(1))
    assert people.count() == 3
    people.itemClicked.emit(people.item(1))
    assert people.count() == 4
    people.itemActivated.emit(people.item(2))
    assert "bob" in alice.chats
    assert not bob.contacts.people.groups
    for user in (bob, alice):
        user.contacts.logout.click()
        qtbot.waitUntil(user.signin.isVisible)
        assert not user.contacts.people.groups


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
    own = bob.chat_for("alice").own_picture.pixmap().toImage()
    assert own == picture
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
    sounds = []
    alice.notifications.allowed = lambda: True
    alice.notifications.sound.connect(sounds.append)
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
    bar = outgoing.format_bar
    bar.family.setCurrentText("Georgia")
    bar.size_box.setCurrentText("14")
    bar.color.setCurrentIndex(2)
    for button in bar.buttons.values():
        button.click()
    alice.settings.sync()
    assert outgoing.input.font().pointSize() == 14
    outgoing.input.setPlainText("<b>Prueba</b>\nSegunda línea")
    qtbot.keyClick(outgoing.input, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: bob.counts.get("alice") == 1)
    qtbot.waitUntil(lambda: outgoing.log.count() == 1)
    assert not bob.chats
    bob.contacts.people.itemActivated.emit(bob.contacts.people.item(0))
    incoming = bob.chats["alice"]
    qtbot.waitUntil(lambda: incoming.log.count() == 1)
    assert "<b>Prueba</b>\nSegunda línea" in incoming.log.item(0).text()
    for chat in (outgoing, incoming):
        row = chat.log.item(0)
        assert row.font().pointSize() == 14
        assert row.font().bold() and row.font().italic() and row.font().underline()
        assert row.foreground().color().name() == "#1949aa"
    assert not incoming.format_bar.current()["bold"]
    style = bar.current()
    qtbot.waitUntil(lambda: bob.counts.get("alice") == 0)
    incoming.input.setPlainText("Respuesta")
    incoming.send.click()
    qtbot.waitUntil(lambda: outgoing.log.count() == 2)
    assert "Respuesta" in outgoing.log.item(1).text()
    assert sounds == ["connection", "message"]
    incoming.showMinimized()
    outgoing.input.setPlainText("Pendiente")
    outgoing.send.click()
    qtbot.waitUntil(lambda: bob.counts.get("alice") == 1)
    incoming.check_visible()
    assert not bob.reading
    assert bob.counts["alice"] == 1
    bob.contacts.status.setCurrentIndex(bob.contacts.status.findData("away"))
    bob.change_status()
    assert bob.notifications.status == "away"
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
    assert alice.chat_for("bob").format_bar.current() == style
    qtbot.waitUntil(lambda: alice.recovery.cursor >= 3)
    assert sounds == ["connection", "message"]
    for user in (bob, alice):
        user.contacts.logout.click()
        qtbot.waitUntil(user.signin.isVisible)
        assert not user.token
        user.credentials.forget.assert_called_once_with(profile)
