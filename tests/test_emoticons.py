import pytest

from client.chat import Chat
from client.emoticons import EMOTICONS, display_text


@pytest.mark.parametrize("shortcut", EMOTICONS)
def test_shortcuts_leave_surrounding_text_and_urls_alone(shortcut):
    symbol, _ = EMOTICONS[shortcut]
    assert (
        display_text(f"{shortcut}\n<b> {shortcut} </b>")
        == f"{symbol}\n<b> {symbol} </b>"
    )
    url = f"https://example.test/{shortcut}"
    assert display_text(url) == url


def test_emoticon_picker_and_history(qtbot):
    chat = Chat("bob")
    qtbot.addWidget(chat)
    chat.input.setPlainText("abc")
    cursor = chat.input.textCursor()
    cursor.setPosition(1)
    chat.input.setTextCursor(cursor)
    action = chat.emoticons.menu().actions()[0]
    action.trigger()
    assert chat.input.toPlainText() == "a🙂bc"
    chat.input.setPlainText("x" * 4000)
    action.trigger()
    assert not chat.send.isEnabled()
    assert chat.length.text() == "4001 / 4000"
    message = {"message_id": 1, "created_at": 123456, "text": "Hola :)\n(L)"}
    chat.append(message, True)
    assert chat.log.item(0).text().endswith("Hola 🙂\n❤️")
    assert message["text"] == "Hola :)\n(L)"
