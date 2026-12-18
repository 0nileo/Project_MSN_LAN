import ctypes
import sys
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QSettings

from client.credentials import Credentials, _Credential
from client.desktop import Desktop
from client.windows import Startup, WindowsShell, startup_command
from shared.windows_startup import launch_command


def test_credential_marshalling_with_simulated_windows_api(monkeypatch):
    api = Mock()
    monkeypatch.setattr(ctypes, "WinDLL", Mock(return_value=api))
    store = Credentials()
    profile = Mock(host="127.0.0.1", port=8443, fingerprint="test")
    token = "test-session"
    records = {}

    def write(ptr, flags):
        entry = ctypes.cast(ptr, ctypes.POINTER(_Credential)).contents
        assert entry.TargetName == "MSN-LAN/127.0.0.1:8443/test"
        assert entry.Type == 1 and entry.Persist == 2
        assert ctypes.string_at(entry.CredentialBlob, entry.CredentialBlobSize) == (
            token.encode()
        )
        records["blob"] = ctypes.create_string_buffer(token.encode())
        records["entry"] = _Credential(
            CredentialBlob=ctypes.addressof(records["blob"]),
            CredentialBlobSize=len(token),
        )
        return True

    def read(target, kind, flags, out):
        ptr = ctypes.cast(out, ctypes.POINTER(ctypes.POINTER(_Credential)))
        ptr[0] = ctypes.pointer(records["entry"])
        return True

    api.CredWriteW.side_effect = write
    api.CredReadW.side_effect = read
    store.write(profile, token)
    assert store.read(profile) == token
    api.CredFree.assert_called_once()
    store.forget(profile)
    api.CredDeleteW.assert_called_once_with(store.target(profile), 1, 0)


def test_startup_command_quotes_paths_in_both_modes(monkeypatch, tmp_path):
    folder = tmp_path / "MSN LAN"
    script = folder / "server" / "admin.py"
    monkeypatch.setattr(sys, "executable", str(folder / "python.exe"))
    command = launch_command(script, "--background")
    assert command == f'"{folder / "pythonw.exe"}" -I "{script}" --background'
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(folder / "Servidor.exe"))
    assert launch_command(script, "--background") == f'"{sys.executable}" --background'


def test_startup_is_opt_in_and_preserves_other_installations(tmp_path):
    fake = QSettings(str(tmp_path / "registry.ini"), QSettings.Format.IniFormat)
    startup = Startup(fake)
    assert not startup.enabled() and not fake.contains(startup.key)
    startup.change(True)
    assert startup.enabled()
    assert "pythonw.exe" in startup_command()
    startup.change(False)
    assert not fake.contains(startup.key)
    fake.setValue(startup.key, "other")
    with pytest.raises(OSError):
        startup.change(False)
    assert fake.value(startup.key) == "other"


@pytest.mark.parametrize("tray_available", [True, False])
def test_main_close_restore_and_geometry(qtbot, tmp_path, tray_available):
    settings = QSettings(str(tmp_path / "prefs.ini"), QSettings.Format.IniFormat)
    presenter = Desktop(settings, Mock())
    qtbot.addWidget(presenter.contacts)
    qtbot.addWidget(presenter.signin)
    tray = Mock() if tray_available else None
    shell = WindowsShell(presenter, Startup(settings), tray)
    presenter.start()
    presenter.signin.resize(410, 520)
    presenter.signin.close()
    if tray_available:
        assert not presenter.signin.isVisible()
        tray.show.assert_called_once()
    else:
        assert presenter.signin.isMinimized()
    shell.show_main()
    assert presenter.signin.isVisible()
    assert not presenter.signin.isMinimized()
    assert not shell.auto.isChecked()
    shell.auto.trigger()
    assert shell.startup.enabled()
    shell.auto.trigger()
    assert not shell.startup.enabled()
    presenter.shutdown()
    restored = Desktop(settings, Mock())
    qtbot.addWidget(restored.signin)
    qtbot.addWidget(restored.contacts)
    assert restored.signin.size() == presenter.signin.size()
    shell.quitting = True
