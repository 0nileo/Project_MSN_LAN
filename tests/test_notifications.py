from unittest.mock import Mock

import pytest
from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtGui import QEnterEvent
from PySide6.QtWidgets import QApplication, QPushButton

from client.chat import Chat
from client.notifications import NotificationManager
from client.windows import BUBBLE, NotificationAudio


@pytest.fixture
def manager(qtbot, tmp_path):
    button = QPushButton()
    qtbot.addWidget(button)
    settings = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    alerts = NotificationManager(settings, button, lambda: True)
    alerts.load("lan", "alice")
    alerts.status = "online"
    yield alerts
    alerts.clear(logout=True)


def test_popup_matrix_hover_preview_and_expiry(manager, qtbot):
    foreground = QPushButton("Activo")
    qtbot.addWidget(foreground)
    foreground.show()
    foreground.activateWindow()
    qtbot.waitUntil(foreground.isActiveWindow)
    manager.status = "busy"
    manager.notify("message", "eve")
    manager.status = "away"
    manager.notify("nudge", "eve")
    manager.notify("connection", "eve")
    assert not manager.popups
    manager.notify("message", "bob", text="<b>Hola</b> :)")
    popup = manager.popups["bob"]
    QApplication.processEvents()
    assert foreground.isActiveWindow()
    assert popup.preview.textFormat() == Qt.TextFormat.PlainText
    assert popup.preview.text() == "<b>Hola</b> :)"
    assert popup.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    assert popup.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert not popup.editor.isVisible()
    assert popup.expiry.interval() == 8000
    assert 0.89 <= popup.windowOpacity() <= 0.91
    point = popup.rect().center().toPointF()
    QApplication.sendEvent(popup, QEnterEvent(point, point, point))
    assert not popup.expiry.isActive()
    QApplication.sendEvent(popup, QEvent(QEvent.Type.Leave))
    assert popup.expiry.isActive()
    popup.expiry.start(10)
    qtbot.waitUntil(lambda: not manager.popups)
    manager.options["preview"].trigger()
    manager.notify("message", "bob", text="privado")
    assert manager.popups["bob"].preview.text() == "Nuevo mensaje"
    manager.options["popups"].trigger()
    manager.notify("message", "bob")
    assert not manager.popups


def test_three_active_drafts_survive_fourth_notification(manager):
    for name in ("bob", "eve", "sam"):
        manager.notify("message", name)
        popup = manager.popups[name]
        popup.reply.click()
        popup.editor.setPlainText(name)
    manager.notify("message", "dave")
    assert [p.editor.toPlainText() for p in manager.popups.values()] == [
        "bob",
        "eve",
        "sam",
    ]
    manager.clear(logout=True)
    assert not manager.popups


def test_popup_limit_draft_and_interruption(manager, qtbot):
    drafts = []
    manager.draft.connect(lambda peer, text: drafts.append((peer, text)))
    for name in ("bob", "eve", "sam"):
        manager.notify("message", name)
    popup = manager.popups["bob"]
    qtbot.mouseClick(popup.reply, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(popup.editor.hasFocus)
    assert popup.editor.isVisible() and not popup.expiry.isActive()
    popup.editor.setPlainText("x" * 4001)
    assert not popup.reply.isEnabled()
    popup.editor.setPlainText("Borrador")
    manager.notify("message", "bob", text="nuevo")
    manager.notify("message", "dave")
    assert set(manager.popups) == {"bob", "sam", "dave"}
    assert popup.editor.toPlainText() == "Borrador"
    assert not popup.expiry.isActive()
    manager.allowed = lambda: False
    manager.check_display()
    assert drafts == [("bob", "Borrador")]
    assert not manager.popups and not manager.guard.isActive()
    manager.allowed = lambda: True
    manager.notify("nudge", "eve")
    assert manager.popups
    manager.status = "away"
    assert not manager.popups
    manager.notify("message", "eve")
    manager.status = "busy"
    assert not manager.popups


def test_sounds_and_nudges_never_override_silence(manager):
    sounds, nudges = [], []
    manager.sound.connect(sounds.append)
    manager.shake.connect(nudges.append)
    for state in ("offline", "busy", "away", "online"):
        manager.status = state
        for kind in ("connection", "message", "nudge"):
            manager.notify(kind, "bob")
        manager.notify("nudge", "bob", silent=True)
    assert sounds == ["connection", "message", "nudge"]
    assert nudges == ["bob"]
    manager.options["nudges"].trigger()
    manager.notify("nudge", "bob")
    manager.options["sounds"].trigger()
    manager.notify("message", "bob")
    manager.load("lan", "eve")
    assert all(option.isChecked() for option in manager.options.values())
    manager.allowed = lambda: False
    manager.notify("nudge", "bob")
    manager.notify("connection", "bob")
    manager.load("lan", "alice")
    assert not manager.options["sounds"].isChecked()
    assert not manager.options["nudges"].isChecked()
    assert sounds == ["connection", "message", "nudge"]
    assert nudges == ["bob"]


def test_vibration_stays_inside_visible_chat(qtbot):
    chat = Chat("bob")
    qtbot.addWidget(chat)
    chat.shake()
    assert not chat.isVisible()
    chat.show()
    origin = chat.picture.pos()
    position = chat.pos()
    with qtbot.waitSignal(chat.vibration.finished, timeout=1500):
        chat.shake()
    assert chat.picture.pos() == origin
    assert chat.pos() == position


def test_windows_audio_is_async_and_tolerates_device_loss(monkeypatch, qapp):
    import wave
    import winsound

    with wave.open(str(BUBBLE)) as sound:
        assert sound.getparams()[:3] == (1, 2, 44100)
        assert 0.2 < sound.getnframes() / sound.getframerate() < 0.25
    effect = Mock()
    effect.isPlaying.side_effect = [False, True]
    monkeypatch.setattr("client.windows.QSoundEffect", lambda parent: effect)
    audio = NotificationAudio(qapp)
    assert effect.setSource.call_args.args[0].toLocalFile().endswith("bubble.wav")
    play = Mock(side_effect=RuntimeError)
    monkeypatch.setattr(winsound, "PlaySound", play)
    for kind in ("connection", "message", "message", "nudge"):
        audio.play(kind)
    effect.play.assert_called_once_with()
    assert [call.args[0] for call in play.call_args_list] == [
        "SystemAsterisk",
        "SystemExclamation",
    ]
    assert all(call.args[1] & winsound.SND_ASYNC for call in play.call_args_list)
