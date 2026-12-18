import pytest
from PySide6.QtWidgets import QToolButton

from client.chat import Chat
from client.emoticons import PACK, SHORTCUTS, image, transcript


@pytest.mark.parametrize("shortcut", SHORTCUTS)
def test_shortcuts_leave_surrounding_text_and_urls_alone(shortcut, qapp):
    body = f"<img src='file:///private'> https://example.test/{shortcut} (Y) (F)"
    doc = transcript(
        f"{shortcut}\n{body}\n{shortcut} <b> {shortcut} </b>", qapp.font(), 320, 2
    )
    assert doc.toPlainText() == f"{shortcut}\n{body}\n\ufffc <b> \ufffc </b>"
    assert doc.toHtml().count("<img ") == 2
    assert "anime:" + SHORTCUTS[shortcut] in doc.toHtml()


def test_pack():
    assert len(PACK) == len(set(SHORTCUTS.values())) == 16
    assert len(SHORTCUTS) == sum(len(entry["triggers"]) for entry in PACK)
    for name in SHORTCUTS.values():
        for size in (19, 32, 128):
            png = image(name, size)
            assert png.width() == png.height() == size and png.hasAlphaChannel()


def test_emoticon_picker_and_history(qtbot):
    chat = Chat("bob")
    qtbot.addWidget(chat)
    chat.input.setPlainText("abc")
    cursor = chat.input.textCursor()
    cursor.setPosition(1)
    chat.input.setTextCursor(cursor)
    cells = chat.emoticons.menu().actions()[0].defaultWidget().findChildren(QToolButton)
    assert len(cells) == 16 and all(cell.iconSize().width() == 32 for cell in cells)
    cells[0].click()
    assert chat.input.toPlainText() == "a :) bc"
    chat.input.setPlainText("x" * 4000)
    cells[0].click()
    assert not chat.send.isEnabled()
    assert chat.length.text() == "4003 / 4000"
    message = {"message_id": 1, "created_at": 123456, "text": "Hola :)\n(L)"}
    chat.append(message, True)
    assert chat.log.item(0).text().endswith("Hola :)\n(L)")
    chat.show()
    chat.grab()
    doc = chat.log.itemDelegate().document(chat.log.model().index(0, 0))
    assert doc.toPlainText().endswith("Hola \ufffc\n\ufffc")
    assert doc.toHtml().count('width="19" height="19"') == 2
    assert message["text"] == "Hola :)\n(L)"
