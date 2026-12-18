"""Opt-in Windows sign-in entries. The registry is supplied by the application."""

import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QSettings


def launch_command(entry: Path, *options: str) -> str:
    if getattr(sys, "frozen", False):
        args = [sys.executable]
    else:
        args = [
            str(Path(sys.executable).with_name("pythonw.exe")),
            "-I",
            str(entry.resolve()),
        ]
    return subprocess.list2cmdline([*args, *options])


class RunEntry:
    def __init__(self, registry, key: str, command: str):
        self.registry = registry
        self.key = key
        self.command = command

    def enabled(self):
        return self.registry.value(self.key, "") == self.command

    def change(self, enable):
        self.registry.sync()
        if self.registry.status() != QSettings.Status.NoError:
            raise OSError("No se pudo consultar el inicio de Windows.")
        if self.registry.contains(self.key) and not self.enabled():
            raise OSError("La entrada pertenece a otra instalación.")
        if enable:
            self.registry.setValue(self.key, self.command)
        elif self.enabled():
            self.registry.remove(self.key)
        self.registry.sync()
        if (
            self.registry.status() != QSettings.Status.NoError
            or self.enabled() != enable
        ):
            raise OSError("Windows no pudo cambiar el inicio automático.")
