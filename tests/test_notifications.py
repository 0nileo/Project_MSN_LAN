from unittest.mock import Mock

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QPushButton

from client.chat import Chat
from client.notifications import NotificationManager
from client.windows import play_sound


@pytest.fixture
def manager(qtbot, tmp_path):
    button = QPushButton()
    qtbot.addWidget(button)
    settings = QSettings(str(tmp_path / "local.ini"), QSettings.Format.IniFormat)
    alerts = NotificationManager(settings, button, lambda: True)
    alerts.load("lan", "alice")
    alerts.status = "online"
    yield alerts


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


def test_windows_audio_is_async_and_tolerates_device_loss(monkeypatch):
    import winsound

    play = Mock(side_effect=RuntimeError)
    monkeypatch.setattr(winsound, "PlaySound", play)
    for kind in ("connection", "message", "nudge"):
        play_sound(kind)
    assert len({call.args[0] for call in play.call_args_list}) == 3
    assert all(call.args[1] & winsound.SND_ASYNC for call in play.call_args_list)
