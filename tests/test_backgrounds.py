from pathlib import Path
from unittest.mock import Mock

from PySide6.QtCore import QSettings

from client.chat import BACKGROUNDS, Chat
from client.desktop import Desktop
from client.recovery import Recovery


def test_background_renders_and_resets(qtbot):
    chat = Chat("bob")
    qtbot.addWidget(chat)
    chat.setStyleSheet(Path("client/theme.qss").read_text(encoding="utf-8"))
    chat.show()
    colors = set()
    for action in chat.backgrounds.actions():
        action.trigger()
        assert chat.backgrounds.checkedAction() == action
        image = chat.log.viewport().grab().toImage()
        colors.add(image.pixelColor(10, 10).name())
    assert len(colors) == len(BACKGROUNDS)
    chat.load_background(["invalid"])
    assert chat.backgrounds.checkedAction().data() == "default"
    assert chat.log.viewport().grab().toImage().pixelColor(10, 10).name() == "#ffffff"


def test_background_is_local_per_account_server_and_contact(qtbot, tmp_path):
    path = str(tmp_path / "preferences.ini")

    def open_chat(login="alice", peer="bob", server="lan"):
        settings = QSettings(path, QSettings.Format.IniFormat)
        desktop = Desktop(settings, Mock())
        qtbot.addWidget(desktop.signin)
        qtbot.addWidget(desktop.contacts)
        desktop.credentials.target.return_value = server
        desktop.net = Mock()
        desktop.recovery = Recovery(login)
        chat = desktop.chat_for(peer)
        qtbot.addWidget(chat)
        return desktop, chat

    desktop, chat = open_chat()
    chat.backgrounds.actions()[1].trigger()
    desktop.settings.sync()
    desktop.net.send.assert_not_called()
    desktop.net.request.assert_not_called()
    assert desktop.recovery.compose("bob", "hola", chat.format_bar.current())[
        "payload"
    ].keys() == {"recipient", "text", "style"}
    for change in ({"login": "carol"}, {"peer": "eve"}, {"server": "other"}, {}):
        other, window = open_chat(**change)
        expected = "default" if change else "sky"
        assert window.backgrounds.checkedAction().data() == expected
        other.shutdown()
    desktop.shutdown()
