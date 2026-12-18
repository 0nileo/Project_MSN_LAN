from unittest.mock import Mock

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QMessageBox

from client.desktop import Desktop
from client.windows import Startup, WindowsShell
from server.admin import AdminPanel
from shared.version import PRODUCT, VERSION
from tools import build_windows as build


def test_about_both_apps(qtbot, tmp_path, monkeypatch):
    settings = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    about = Mock()
    monkeypatch.setattr(QMessageBox, "about", about)
    desktop = Desktop(settings, Mock())
    panel = AdminPanel(settings)
    for view in (desktop.signin, desktop.contacts, panel):
        qtbot.addWidget(view)
    shell = WindowsShell(desktop, Startup(settings), None)
    next(a for a in shell.menu.actions() if a.text() == "Acerca de").trigger()
    panel.about.click()
    assert [call.args[2] for call in about.call_args_list] == [
        f"{PRODUCT} · {role}\nVersión v{VERSION}" for role in ("Cliente", "Servidor")
    ]
    shell.quitting = True
    desktop.shutdown()


@pytest.mark.parametrize("bad", ["01.0.0", "0.1", "1.2.3-rc", "65536.0.0", "../a"])
def test_invalid_windows_release(bad):
    with pytest.raises(ValueError):
        build.windows_version(bad)


def test_changelog_tracks_current_release():
    changelog = (build.ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    releases = [
        line.split()[1] for line in changelog.splitlines() if line.startswith("## v")
    ]
    assert releases[0] == f"v{VERSION}"
    assert len(releases) == len(set(releases))


def test_release_metadata():
    assert build.windows_version("12.3.45") == (12, 3, 45, 0)
    for name in ("MSN-LAN-Client", "MSN-LAN-Server"):
        info = build.version_resource(name)
        fields = {s.name: s.val for s in info.kids[0].kids[0].kids}
        assert fields["FileVersion"] == fields["ProductVersion"] == VERSION
        assert fields["OriginalFilename"] == f"{name}.exe"


def test_publish_only_once_after_success(tmp_path, monkeypatch):
    work, dist = tmp_path / "work", tmp_path / "dist"
    final = dist / f"MSN-LAN-v{VERSION}"

    def fake_build(work, folder):
        folder.mkdir()
        (folder / "marker").write_text("original")
        assert not final.exists()

    def fail(work, folder):
        fake_build(work, folder)
        raise RuntimeError("self-test")

    monkeypatch.setattr(build, "build_apps", fail)
    with pytest.raises(RuntimeError, match="self-test"):
        build.package(work, dist)
    assert not final.exists()
    monkeypatch.setattr(build, "build_apps", fake_build)
    build.package(work, dist)
    with pytest.raises(SystemExit, match="Ya existe"):
        build.package(work, dist)
    assert (final / "marker").read_text() == "original"


@pytest.mark.parametrize("collision", [True, False])
def test_locked_bundle(tmp_path, monkeypatch, collision):
    rename = build.Path.rename
    sleep = Mock()
    monkeypatch.setattr(build.time, "sleep", sleep)
    monkeypatch.setattr(build, "build_apps", lambda work, folder: folder.mkdir())

    def locked(folder, dest):
        if not sleep.called:
            if collision:
                dest.mkdir()
            raise PermissionError
        return rename(folder, dest)

    monkeypatch.setattr(build.Path, "rename", locked)
    work, dist = tmp_path / "work", tmp_path / "dist"
    if collision:
        with pytest.raises(PermissionError):
            build.package(work, dist)
        sleep.assert_not_called()
    else:
        build.package(work, dist)
        sleep.assert_called_once()
    assert (dist / f"MSN-LAN-v{VERSION}").is_dir()
