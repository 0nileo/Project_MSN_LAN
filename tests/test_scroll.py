from client.chat import Chat


def row(mid):
    return dict(
        message_id=mid,
        text=f"message {mid}\nsecond line",
        sender="bob",
        created_at=12345,
    )


def test_chat_preserves_position_and_follows_live_messages(qtbot):
    chat = Chat("bob")
    qtbot.addWidget(chat)
    chat.show()
    chat.history(dict(items=[row(i) for i in range(80, 40, -1)], has_more=True))
    bar = chat.log.verticalScrollBar()
    qtbot.waitUntil(lambda: bar.maximum() > 0 and bar.value() == bar.maximum())
    chat.append(row(81), True)
    qtbot.waitUntil(lambda: bar.value() == bar.maximum())
    bar.setValue(100)
    item = chat.log.item(3)
    before = chat.log.visualItemRect(item).top()
    chat.append(row(82), True)
    qtbot.waitUntil(chat.latest.isVisible)
    assert bar.value() == 100
    chat.history(dict(items=[row(i) for i in range(40, 0, -1)], has_more=False))
    qtbot.wait(25)
    assert chat.log.visualItemRect(item).top() == before
    assert chat.latest.isVisible()
    chat.latest.click()
    qtbot.waitUntil(
        lambda: not chat.latest.isVisible() and bar.value() == bar.maximum()
    )
    bar.setValue(0)
    chat.append(row(83), False)
    qtbot.waitUntil(lambda: bar.value() == bar.maximum())
