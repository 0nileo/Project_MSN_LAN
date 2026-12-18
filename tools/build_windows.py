"""Build separate Windows folders and check both entry points before distribution."""

import os
import re
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shared.version import PRODUCT, VERSION

ROOT = Path(__file__).resolve().parents[1]


def windows_version(version):
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version):
        raise ValueError("Expected a final MAJOR.MINOR.PATCH release")
    parts = tuple(map(int, version.split(".")))
    if max(parts) > 65535:
        raise ValueError("Windows version components must fit in 16 bits")
    return (*parts, 0)


def version_resource(name):
    from PyInstaller.utils.win32 import versioninfo as vi

    number = windows_version(VERSION)
    fields = {
        "ProductName": PRODUCT,
        "ProductVersion": VERSION,
        "FileVersion": VERSION,
        "FileDescription": name.replace("-", " "),
        "InternalName": name,
        "OriginalFilename": f"{name}.exe",
    }
    strings = [vi.StringStruct(key, value) for key, value in fields.items()]
    return vi.VSVersionInfo(
        ffi=vi.FixedFileInfo(filevers=number, prodvers=number),
        kids=[
            vi.StringFileInfo([vi.StringTable("040904B0", strings)]),
            vi.VarFileInfo([vi.VarStruct("Translation", [0x409, 1200])]),
        ],
    )


def main():
    if sys.platform != "win32" or Path(sys.prefix).resolve() != ROOT / ".venv":
        sys.exit("Use the project's Windows .venv")
    package(ROOT / "build", ROOT / "dist")


def package(work, dist):
    work.mkdir(exist_ok=True)
    dist.mkdir(exist_ok=True)
    windows_version(VERSION)
    output = dist / f"MSN-LAN-v{VERSION}"
    if os.path.lexists(output):
        sys.exit(f"Ya existe {output}. Se conserva la compilación anterior.")
    with TemporaryDirectory(dir=work) as staging:
        bundle = Path(staging) / "bundle"
        build_apps(work, bundle)
        # Windows may briefly keep tested binaries open. Never replace a target.
        for attempt in range(11):
            try:
                bundle.rename(output)
                break
            except PermissionError:
                if attempt == 10 or os.path.lexists(output):
                    raise
                time.sleep(0.5)
    print(f"Output: {output}", flush=True)


def build_apps(work, output):
    env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(work / "cache"))
    for name, entry in (
        ("MSN-LAN-Client", "client/__main__.py"),
        ("MSN-LAN-Server", "server/admin.py"),
    ):
        metadata = output.parent / f"{name}.version.txt"
        metadata.write_text(str(version_resource(name)), encoding="utf-8")
        args = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--onedir",
            "--windowed",
            "--version-file",
            str(metadata),
            "--noupx",
            "--name",
            name,
            "--distpath",
            str(output),
            "--workpath",
            str(work),
            "--specpath",
            str(work),
            "--paths",
            str(ROOT),
            "--exclude-module",
            "pytest",
        ]
        if entry.startswith("client/"):
            args.extend(["--add-data", f"{ROOT / 'client/theme.qss'}:."])
            args.extend(["--add-data", f"{ROOT / 'client/resources'}:client/resources"])
        subprocess.run([*args, str(ROOT / entry)], cwd=ROOT, env=env, check=True)
        exe = output / name / f"{name}.exe"
        with TemporaryDirectory(dir=work) as folder:
            subprocess.run(
                [exe, "--self-test"],
                cwd=folder,
                env=dict(env, QT_QPA_PLATFORM="offscreen", TEMP=folder, TMP=folder),
                timeout=30,
                check=True,
            )
        print(f"Self-test passed: {exe.name}", flush=True)


if __name__ == "__main__":
    main()
