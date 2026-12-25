"""Build a standalone RpyCraft-Flash from the editor source and a clean Ren'Py SDK."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from studio import valid_sdk
from version import DISPLAY_NAME, PRODUCT, VERSION

ROOT = Path(__file__).resolve().parent
NAME = DISPLAY_NAME


def copy_engine(sdk, dest):
    # Only copy engine components. A user's projects can live beside renpy.py.
    ignore = shutil.ignore_patterns(
        "saves",
        "cache",
        "__pycache__",
        "tmp",
        ".*",
        "*.log",
        "log.txt",
        "traceback.txt",
        "errors.txt",
        "*.bak",
        "*.save",
        "persistent",
        "Atom.edit.py",
        "Visual Studio Code*.edit.py",
        "*.rpyoc",
        "*.rpylite",
        "*.pfx",
        "*.p12",
        "*.jks",
        "*.part",
        "*.tmp",
        "Thumbs.db",
        "desktop.ini",
        "*.key",
        "*.keystore",
    )

    # The SDK includes its own package tests and sample signing keys. Keep
    # runtime modules such as renpy.test, but leave these fixtures behind.
    def exclude(folder, names):
        skip = set(ignore(folder, names))
        path = Path(folder).relative_to(sdk).as_posix()
        if path == "lib/python3.12/ecdsa":
            skip.update(n for n in names if n.startswith("test_"))
        if path == "lib/python3.12/future":
            skip.add("tests")
        if path in ("launcher/game", "gui/game"):
            skip.update(("testcases.rpy", "testcases.rpyc"))
        return skip

    for part in ("renpy", "launcher", "gui", "sdk-fonts", "lib/python3.12", "lib/py3-windows-x86_64"):
        shutil.copytree(sdk / part, dest / part, ignore=exclude)
    # Ren'Py reads these two small launcher stubs even for --package win.
    for part in (
        "renpy.py",
        "renpy.exe",
        "renpy.sh",
        "LICENSE.txt",
        "lib/py3-linux-x86_64/renpy",
        "lib/py3-mac-universal/renpy",
    ):
        (dest / part).parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(sdk / part, dest / part)


def extras(bundle):
    shutil.copy2(ROOT / "QUICKSTART.txt", bundle / "快速入门.txt")
    notices = bundle / "licenses"
    notices.mkdir()
    shutil.copy2(ROOT / "THIRD_PARTY.md", notices)
    shutil.copy2(ROOT / "LICENSE", notices / "RpyCraft-Flash.txt")
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.exists():
        shutil.copy2(python_license, notices / "Python.txt")
    for package in ("Pillow", "PyInstaller"):
        dist = metadata.distribution(package)
        for entry in dist.files or ():
            if entry.name in ("LICENSE", "COPYING.txt"):
                shutil.copy2(dist.locate_file(entry), notices / (package + ".txt"))
                break


def windows_info(path):
    # Windows also requires numeric VS_FIXEDFILEINFO alongside the public version string.
    major, stamp = VERSION.removeprefix("R").split("-")
    number = (int(major), 0, int(stamp), 0)
    fields = {
        "ProductName": PRODUCT,
        "FileDescription": DISPLAY_NAME,
        "OriginalFilename": NAME + ".exe",
        "InternalName": PRODUCT,
        "FileVersion": VERSION,
        "ProductVersion": VERSION,
    }
    strings = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in fields.items())
    path.write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={number!r}, prodvers={number!r}, "
        "mask=63, flags=0, OS=262148, fileType=1, subtype=0, date=(0,0)), "
        f"kids=[StringFileInfo([StringTable('080404B0', [{strings}])]), "
        "VarFileInfo([VarStruct('Translation', [2052,1200])])])",
        encoding="utf-8",
    )
    return str(path)


def build(destination, sdk, portable):
    if destination.exists() or (portable and destination.with_suffix(".zip").exists()):
        raise SystemExit("Output exists. Choose a fresh directory.")
    if not valid_sdk(sdk):
        raise SystemExit("Select the root of a clean Ren'Py 8.5.2 SDK for Windows.")
    if destination.is_relative_to(sdk):
        raise SystemExit("Place build output outside the SDK.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="flash-", dir=destination.parent) as work:
        tmp = Path(work)
        cmd = [
            sys.executable,
            "-B",
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--onedir",
            "--windowed",
            "--clean",
            "--name",
            NAME,
            "--distpath",
            work,
            "--workpath",
            str(tmp / "build"),
            "--specpath",
            work,
            "--version-file",
            windows_info(tmp / "win-version.txt"),
            "--icon",
            str(ROOT / "rpycraft.ico"),
            "--add-data",
            str(ROOT / "illustrations") + os.pathsep + "illustrations",
            "--add-data",
            str(ROOT / "rpycraft.ico") + os.pathsep + ".",
        ]
        for module in (
            "numpy",
            "tkinter",
            "matplotlib",
            "PyQt5",
            "PyQt6",
            "IPython",
            "pandas",
            "scipy",
            "cv2",
            "torch",
            "pytest",
            "PIL.ImageQt",
        ):
            cmd.extend(["--exclude-module", module])
        subprocess.run(
            [*cmd, str(ROOT / "main.py")],
            cwd=ROOT,
            check=True,
            env=dict(os.environ, PYINSTALLER_CONFIG_DIR=str(tmp / "pyinstaller")),
        )
        bundle = tmp / NAME
        for path in (bundle / "_internal" / "PySide6" / "translations").glob("*.qm"):
            if path.name not in ("qtbase_zh_CN.qm", "qt_zh_CN.qm"):
                path.unlink()
        copy_engine(sdk, bundle / "engine")
        extras(bundle)
        bundle.rename(destination)
    if portable:
        archive = destination.with_suffix(".zip")
        with ZipFile(archive, "x", ZIP_DEFLATED, compresslevel=6) as z:
            for f in sorted(destination.rglob("*")):
                if f.is_file():
                    z.write(f, Path(NAME) / f.relative_to(destination))
        with ZipFile(archive) as z:
            if z.testzip() is not None:
                raise RuntimeError("Damaged release zip.")
        print(archive)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    cli.add_argument("sdk", type=Path)
    cli.add_argument("--zip", action="store_true", help="create a portable ZIP beside the output folder")
    args = cli.parse_args()
    build(args.destination.resolve(), args.sdk.resolve(), args.zip)
