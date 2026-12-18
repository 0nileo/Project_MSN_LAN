"""Build separate Windows folders and check both entry points before distribution."""

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

ROOT = Path(__file__).resolve().parents[1]


def main():
    if sys.platform != "win32" or Path(sys.prefix).resolve() != ROOT / ".venv":
        sys.exit("Use the project's Windows .venv")
    work = ROOT / "build"
    dist = ROOT / "dist"
    work.mkdir(exist_ok=True)
    dist.mkdir(exist_ok=True)
    output = Path(mkdtemp(prefix="MSN-LAN-R1-preview-", dir=dist))
    print(f"Output: {output}", flush=True)
    env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(work / "cache"))
    for name, entry in (
        ("MSN-LAN-Client", "client/__main__.py"),
        ("MSN-LAN-Server", "server/admin.py"),
    ):
        args = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--onedir",
            "--windowed",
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
        print(f"Self-test passed: {exe}", flush=True)


if __name__ == "__main__":
    main()
