from PySide6.QtWidgets import QLineEdit

from client.views import PasswordDialog, SignIn


def test_password_actions_are_independent_and_reset(qtbot):
    login = SignIn()
    qtbot.addWidget(login)
    login.show()
    assert not login.confirm.isVisible()
    login.toggle.click()
    dialog = PasswordDialog(login)
    dialog.show()
    for field in (
        login.password,
        login.confirm,
        dialog.current,
        dialog.new,
        dialog.repeat,
    ):
        assert field.echoMode() == QLineEdit.EchoMode.Password
        assert field.eye in field.actions() and not field.eye.icon().isNull()
        field.setText("example")
        field.eye.trigger()
        assert field.echoMode() == QLineEdit.EchoMode.Normal
        field.eye.trigger()
        assert field.echoMode() == QLineEdit.EchoMode.Password
        field.eye.trigger()
        field.clear()
        assert not field.eye.isChecked()
    dialog.reject()
    login.password.setText("example")
    login.password.eye.trigger()
    assert not login.confirm.eye.isChecked()
    login.hide()
    assert not login.password.eye.isChecked()
    login.show()
    login.toggle.click()
    login.recover.click()
    assert login.confirm.isVisible() and not login.password.text()
