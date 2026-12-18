from pathlib import Path

from client.chat import Chat
from client.views import Contacts


def test_compact_layout_and_distinct_portraits(qtbot):
    theme = Path("client/theme.qss").read_text(encoding="utf-8")
    contacts = Contacts()
    chat = Chat("bob")
    for view in (contacts, chat):
        qtbot.addWidget(view)
        view.setStyleSheet(theme)
        view.show()
    assert contacts.people.height() > contacts.height() * 0.4
    assert chat.log.height() > chat.input.height() * 2
    assert chat.picture.isVisible() and chat.own_picture.isVisible()
    assert chat.picture.x() > chat.log.x()
    assert chat.own_picture.x() > chat.input.x()
    assert chat.indicator.objectName() == "typing"
    assert not chat.nudge.icon().isNull()
    assert chat.format_bar.height() < chat.input.height()
