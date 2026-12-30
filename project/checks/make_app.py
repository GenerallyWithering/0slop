"""Makes a real app out of the project: its own icon and name, no black window, no Python. A Mac gets it in Applications, Windows in the Start menu.

    python3 checks/make_app.py

merge.py runs it after every merge that changes the app. A new app only replaces the old one after it has started once,
hidden and with a pretend home folder.
"""

from __future__ import annotations

import os
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import computer

ROOT = Path(__file__).resolve().parent.parent
PYTHON = computer.program(ROOT / ".venv", "python")
# Ours to replace. Another app with the same name is left alone.
OURS = "local.0slop."
STARTS_WITHIN = 8
NETWORK = "This app reads numbers from a server in your own network, if you gave it one."
TRY = "ZERO_SLOP_TRY"
STARTED = "0Slop started it"
ICON, MARK = "app.ico", "made-by-0slop.txt"
# Goes in the app, and only does something for the first hidden start: no saved settings of the person, and no server.
FIRST_START = f"""
import os
if os.environ.get("{TRY}"):
    no_dock_icon()
    own_settings(os.environ["{TRY}"])
    stay_on_this_computer()
"""
# A Windows app has no place to print to, and shows a message that waits for a click when it stops with an error. So this runs the app itself.
FIRST_START_ON_WINDOWS = f"""
import os, runpy, sys, traceback
if os.environ.get("{TRY}"):
    sys.stdout = sys.stderr = open(os.environ["{TRY}"] + "/said.txt", "w", encoding="utf-8", buffering=1)
    no_crash_window()
    own_settings(os.environ["{TRY}"])
    stay_on_this_computer()
    print("{STARTED}")
    code = 1
    try:
        runpy.run_module("APP", run_name="__main__")
        code = 0
    except SystemExit as end:
        code = end.code if isinstance(end.code, int) else int(end.code is not None)
    except BaseException:
        traceback.print_exc()
    sys.stdout.flush()
    os._exit(code)
from PyQt6 import QtGui, QtWidgets
class WithIcon(QtWidgets.QApplication):
    def __init__(self, *given):
        super().__init__(*given)
        self.setWindowIcon(QtGui.QIcon(os.path.join(os.path.dirname(sys.executable), "{ICON}")))
QtWidgets.QApplication = WithIcon
"""
ICON_SIZES = (16, 32, 128, 256, 512)
WINDOWS_ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)
# The first letter of the name, until the project has an icon.png of its own.
DRAW_ICON = """
import sys
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter
app = QGuiApplication([])
own, letter, folder = sys.argv[1:4]
image = QImage(1024, 1024, QImage.Format.Format_ARGB32)
image.fill(Qt.GlobalColor.transparent)
paint = QPainter(image)
paint.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
place = QRectF(100, 100, 824, 824)
if own:
    paint.drawImage(QRectF(0, 0, 1024, 1024), QImage(own))
else:
    shade = QLinearGradient(place.topLeft(), place.bottomLeft())
    shade.setColorAt(0, QColor("#4a9bff"))
    shade.setColorAt(1, QColor("#0b57c2"))
    paint.setBrush(shade)
    paint.setPen(Qt.PenStyle.NoPen)
    paint.drawRoundedRect(place, 185, 185)
    font = QFont("Helvetica Neue")
    font.setPixelSize(560)
    font.setBold(True)
    paint.setFont(font)
    paint.setPen(QColor("white"))
    paint.drawText(place, Qt.AlignmentFlag.AlignCenter, letter)
paint.end()
smooth = (Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
for size in map(int, sys.argv[4:]):
    image.scaled(size, size, *smooth).save(f"{folder}/icon_{size}x{size}.png")
    image.scaled(2 * size, 2 * size, *smooth).save(f"{folder}/icon_{size}x{size}@2x.png")
"""


class NotMade(Exception):
    pass


class StillOpen(Exception):
    """Nothing is wrong with the new app. The old one only has to be closed first."""


def run(command: list[str], what: str, **settings: object) -> str:
    ran = subprocess.run(command, capture_output=True, text=True, **settings)
    if ran.returncode:
        raise NotMade(f"{what} failed:\n{(ran.stdout + ran.stderr)[-3000:]}")
    return ran.stdout


def package(root: Path) -> Path | None:
    """The folder with the app's code, when this project is an app in Python."""
    needs = root / "requirements.txt"
    if not needs.exists() or not re.search(r"^PyQt6\b", needs.read_text(), re.MULTILINE):
        return None
    return next((file.parent for file in sorted((root / "src").glob("*/__main__.py"))), None)


def name_of(root: Path) -> str:
    """The first line of docs/app.md."""
    page = root / "docs/app.md"
    title = page.read_text().partition("\n")[0].removeprefix("# ").strip() if page.exists() else ""
    return computer.file_name(re.sub(r"[/:]", " ", title)) or package(root).name.replace("_", " ").title()


def identity(app: Path) -> str:
    if computer.WINDOWS:
        return (app / MARK).read_text().strip() if (app / MARK).exists() else ""
    page = app / "Contents/Info.plist"
    return plistlib.loads(page.read_bytes()).get("CFBundleIdentifier", "") if page.exists() else ""


def place_for(name: str) -> Path:
    if computer.WINDOWS:
        app, entry = computer.own_programs() / name, computer.start_menu() / f"{name}.lnk"
        if not identity(app).startswith(OURS) and (app.exists() or entry.exists()):
            raise NotMade(f"There is another app called {name} on this computer, so it was left alone. Give this app another name on the first line of docs/app.md.")
        return app
    shared = Path(os.environ.get("ZERO_SLOP_APPS", "/Applications"))
    folder = shared if os.access(shared, os.W_OK) else Path.home() / "Applications"
    app = folder / f"{name}.app"
    if app.exists() and not identity(app).startswith(OURS):
        raise NotMade(f"There is another app called {name} in {folder}, so it was left alone. Give this app another name on the first line of docs/app.md.")
    return app


def icon(root: Path, name: str, work: Path) -> Path:
    drawn, own = work / "app.iconset", root / "icon.png"
    drawn.mkdir()
    hidden = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    sizes = WINDOWS_ICON_SIZES if computer.WINDOWS else ICON_SIZES
    letter = [str(own) if own.exists() else "", name[0].upper(), str(drawn)]
    run([str(PYTHON), "-c", DRAW_ICON, *letter, *map(str, sizes)], "Drawing the icon", env=hidden)
    if computer.WINDOWS:
        return windows_icon(drawn, work / ICON)
    run(["iconutil", "--convert", "icns", str(drawn), "--output", str(work / "app.icns")], "Making the icon")
    return work / "app.icns"


def windows_icon(drawn: Path, target: Path) -> Path:
    """An .ico file is a list of pictures: how large each one is, where it starts, and then the pictures themselves."""
    pictures = [(drawn / f"icon_{size}x{size}.png").read_bytes() for size in WINDOWS_ICON_SIZES]
    listed, start = struct.pack("<HHH", 0, 1, len(pictures)), 6 + 16 * len(pictures)
    for size, picture in zip(WINDOWS_ICON_SIZES, pictures):
        listed += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(picture), start)
        start += len(picture)
    target.write_bytes(listed + b"".join(pictures))
    return target


def build(root: Path, name: str, work: Path) -> Path:
    code = package(root)
    settings = ["--noconfirm", "--clean", "--windowed", "--log-level", "ERROR", "--name", name, "--icon", str(icon(root, name, work))]
    places = ["--paths", str(root / "src"), "--distpath", str(work / "dist"), "--workpath", str(work / "build"), "--specpath", str(work)]
    kind = ["--python-option", "X utf8"] if computer.WINDOWS else ["--osx-bundle-identifier", OURS + code.name]
    kind += ["--collect-all", code.name, "--runtime-hook", str(work / "first_start.py")]
    first = work / "first_start.py"
    first.write_text((ROOT / "checks/quiet.py").read_text() + (FIRST_START_ON_WINDOWS.replace("APP", code.name) if computer.WINDOWS else FIRST_START))
    paths = {**os.environ, "PYTHONPATH": str(root / "src")}
    run([str(PYTHON), "-m", "PyInstaller", *settings, *places, *kind, str(code / "__main__.py")], "Making the app", env=paths, cwd=work)
    if computer.WINDOWS:
        app = work / "dist" / name
        shutil.copyfile(work / ICON, app / ICON)
        (app / MARK).write_text(OURS + code.name)
        return app
    app = work / "dist" / f"{name}.app"
    page = app / "Contents/Info.plist"
    version = datetime.now().strftime("%Y.%m.%d")
    more = {"NSLocalNetworkUsageDescription": NETWORK, "CFBundleShortVersionString": version, "CFBundleVersion": version}
    page.write_bytes(plistlib.dumps({**plistlib.loads(page.read_bytes()), **more}))
    run(["codesign", "--force", "--deep", "--sign", "-", str(app)], "Signing the app")
    return app


def starts(app: Path, work: Path) -> None:
    """Really starts it, without a window, the person's saved settings or the network. A pretend home alone doesn't hide a Mac's settings."""
    home = work / "home"
    home.mkdir()
    hidden = {**os.environ, "QT_QPA_PLATFORM": "offscreen", **computer.pretend_home(str(home)), TRY: str(home)}
    program = next(app.glob("*.exe")) if computer.WINDOWS else next((app / "Contents/MacOS").iterdir())
    own_words = home / "said.txt"
    with (work / "said").open("w+") as said:
        started = subprocess.Popen([str(program)], env=hidden, cwd=home, stdout=said, stderr=said)
        try:
            code = started.wait(STARTS_WITHIN)
        except subprocess.TimeoutExpired:
            computer.stop(started)
            started.wait()
            if computer.WINDOWS and STARTED not in words_in(own_words):
                raise NotMade("The app didn't really start: Windows couldn't open its files.")
            return
        said.seek(0)
        raise NotMade(f"The app stopped right after it started (code {code}):\n{(said.read() + words_in(own_words))[-3000:]}")


def words_in(file: Path) -> str:
    return file.read_text(errors="replace") if file.exists() else ""


def is_open(app: Path) -> bool:
    """Windows keeps the file of a program that runs closed for others."""
    try:
        for program in app.glob("*.exe"):
            program.open("r+b").close()
    except PermissionError:
        return True
    return False


def swap(new: Path, app: Path, work: Path) -> None:
    app.parent.mkdir(parents=True, exist_ok=True)
    old = work / "old.app"
    # A copy next to it first, so there is never a moment with half an app.
    fresh = app.with_name(f".{app.name}.new")
    shutil.rmtree(fresh, ignore_errors=True)
    shutil.copytree(new, fresh, symlinks=True)
    if computer.WINDOWS:
        swap_on_windows(fresh, app)
        return
    if app.exists():
        shutil.move(app, old)
    fresh.rename(app)


def swap_on_windows(fresh: Path, app: Path) -> None:
    """When one file of the old app is still in use, Windows moves nothing. Then the old one stays whole."""
    if is_open(app):
        shutil.rmtree(fresh, ignore_errors=True)
        raise StillOpen
    old = app.with_name(f".{app.name}.old")
    shutil.rmtree(old, ignore_errors=True)
    try:
        if app.exists():
            app.rename(old)
        try:
            fresh.rename(app)
        except OSError:
            if old.exists():
                old.rename(app)
            raise
    except PermissionError:
        shutil.rmtree(fresh, ignore_errors=True)
        raise StillOpen from None
    shutil.rmtree(old, ignore_errors=True)
    computer.start_menu_entry(app.name, app / f"{app.name}.exe", app / ICON)


def make(root: Path) -> str:
    """What the person hears about it, or nothing when this isn't an app for this computer."""
    if sys.platform not in ("darwin", "win32") or not package(root):
        return ""
    name = name_of(root)
    app = place_for(name)
    try:
        if computer.WINDOWS and is_open(app):
            raise StillOpen
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            work = Path(folder).resolve()
            new = build(root, name, work)
            starts(new, work)
            swap(new, app, work)
    except StillOpen:
        return f"NOT INSTALLED YET, because {name} is open, and Windows can't replace an open program. The old one still works. Ask the person to close it, then run: python3 checks/make_app.py"
    if computer.WINDOWS:
        return f"{name} is a normal Windows app: it is in the Start menu, and Windows finds it when you type its name there. To keep it on the taskbar, right-click it and pick Pin to taskbar."
    return f"{name} is a normal Mac app: it is in {app.parent}, and it opens from Spotlight and Launchpad too. If it is open now, quit it and open it again. The first time it uses a server at home, the Mac asks if it may find devices on the local network: the person has to click Allow, so tell them."


if __name__ == "__main__":
    try:
        print(make(ROOT) or "This project isn't an app in Python for this computer, so there is nothing to make.")
    except NotMade as reason:
        sys.exit(f"NO NEW APP. The old one, if there is one, is still there. {reason}")
