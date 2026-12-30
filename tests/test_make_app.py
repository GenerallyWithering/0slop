"""The first person had to open a folder, run a file, and got a Terminal and "Python". A Mac app is an app in Applications."""

import os
import plistlib
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "project/checks"))
import make_app  # noqa: E402

ON_A_MAC = pytest.mark.skipif(sys.platform != "darwin", reason="Only a Mac can make a Mac app")


def fake_app(folder: Path, identity: str, words: str = "") -> Path:
    page = folder / "Contents/Info.plist"
    page.parent.mkdir(parents=True)
    page.write_bytes(plistlib.dumps({"CFBundleIdentifier": identity, "words": words}))
    return folder


@pytest.fixture
def tea(tmp_path) -> Path:
    root = tmp_path / "tea"
    (root / "docs").mkdir(parents=True)
    (root / "docs/app.md").write_text("# Tea Timer\n\nA Mac app, in Python with PyQt6.\n")
    shutil.copytree(KIT / "new-project/starters/mac/src/APP", root / "src/tea_timer", ignore=shutil.ignore_patterns("__pycache__"))
    for file in (root / "src").rglob("*.py"):
        file.write_text(file.read_text().replace("APP_NAME", "Tea Timer").replace("APP", "tea_timer"))
    shutil.copy(KIT / "new-project/starters/mac/requirements.txt", root)
    return root


def test_only_a_mac_app_in_python_becomes_one(tea, project) -> None:
    assert make_app.package(tea).name == "tea_timer"
    assert make_app.name_of(tea) == "Tea Timer"
    assert make_app.package(project.folder) is None


def test_someone_elses_app_is_never_replaced(their_apps) -> None:
    fake_app(their_apps / "Notes.app", "com.apple.Notes")
    with pytest.raises(make_app.NotMade, match="another app called Notes"):
        make_app.place_for("Notes")
    fake_app(their_apps / "Tea.app", "local.0slop.tea")
    assert make_app.place_for("Tea") == their_apps / "Tea.app"


def test_a_new_app_replaces_the_old_one_completely(tmp_path, their_apps) -> None:
    app = fake_app(their_apps / "Tea.app", "local.0slop.tea", "old")
    (app / "left-over").write_text("")
    make_app.swap(fake_app(tmp_path / "Tea.app", "local.0slop.tea", "new"), app, tmp_path)
    assert b"new" in (app / "Contents/Info.plist").read_bytes()
    assert [item.name for item in their_apps.iterdir()] == ["Tea.app"] and not (app / "left-over").exists()


@pytest.mark.parametrize(("does", "good"), [("sleep 60", True), ("echo no module named tea >&2; exit 1", False), ("exit 0", False)])
def test_an_app_that_stops_right_away_is_not_used(tmp_path, monkeypatch, does, good) -> None:
    monkeypatch.setattr(make_app, "STARTS_WITHIN", 1)
    program = tmp_path / "Tea.app/Contents/MacOS/Tea"
    program.parent.mkdir(parents=True)
    program.write_text(f"#!/bin/sh\n{does}\n")
    program.chmod(0o755)
    if good:
        make_app.starts(tmp_path / "Tea.app", tmp_path)
    else:
        with pytest.raises(make_app.NotMade, match="stopped right after"):
            make_app.starts(tmp_path / "Tea.app", tmp_path)


def test_the_icon_is_the_first_letter_or_his_own(tmp_path) -> None:
    from PyQt6.QtGui import QImage

    (tmp_path / "drawn").mkdir()
    command = [sys.executable, "-c", make_app.DRAW_ICON, "", "T", str(tmp_path / "drawn"), "16", "512"]
    subprocess.run(command, check=True, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    large = QImage(str(tmp_path / "drawn/icon_512x512@2x.png"))
    assert (large.width(), large.pixelColor(0, 0).alpha(), large.pixelColor(200, 200).blue() > 150) == (1024, 0, True)
    own = [*command[:3], str(tmp_path / "drawn/icon_512x512.png"), *command[4:]]
    subprocess.run(own, check=True, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})


@ON_A_MAC
def test_a_real_app_that_opens(tea, their_apps, monkeypatch) -> None:
    monkeypatch.setattr(make_app, "PYTHON", Path(sys.executable))
    organization = f"0slop-test-{os.getpid()}"
    start = tea / "src/tea_timer/__main__.py"
    keeps = f'from PyQt6.QtCore import QSettings\nQSettings("{organization}", "tea").setValue("opened", "yes")\nQSettings("{organization}", "tea").sync()\n'
    start.write_text(keeps + start.read_text())
    assert "normal Mac app" in make_app.make(tea)
    saved = subprocess.run(["defaults", "read", f"com.{organization}.tea"], capture_output=True)
    assert saved.returncode, "The hidden start wrote in their real settings"
    app = their_apps / "Tea Timer.app"
    page = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    assert (page["CFBundleName"], page["CFBundleIdentifier"]) == ("Tea Timer", "local.0slop.tea_timer")
    assert (app / "Contents/Resources" / page["CFBundleIconFile"]).exists()
    subprocess.run(["codesign", "--verify", "--deep", str(app)], check=True)
    assert "normal Mac app" in make_app.make(tea), "The next version has to go over this one"


# ---------- Windows


@pytest.fixture
def windows(monkeypatch) -> list:
    """Windows for the decisions. Only the parts that really ask Windows something are left out."""
    entries = []
    monkeypatch.setattr(make_app.computer, "WINDOWS", True)
    monkeypatch.setattr(make_app.computer, "start_menu_entry", lambda name, *_: entries.append(name))
    monkeypatch.setattr(make_app.computer, "stop", lambda started: started.terminate())
    return entries


def windows_app(folder: Path, words: str, identity: str = "local.0slop.tea") -> Path:
    folder.mkdir()
    (folder / make_app.MARK).write_text(identity)
    (folder / f"{folder.name}.exe").write_text(words)
    return folder


def test_on_windows_only_our_own_app_is_replaced(their_apps, windows) -> None:
    (their_apps / "Notes").mkdir()
    (their_apps / "Paint.lnk").write_text("")
    for name in ("Notes", "Paint"):
        with pytest.raises(make_app.NotMade, match=f"another app called {name}"):
            make_app.place_for(name)
    windows_app(their_apps / "Tea", "old")
    (their_apps / "Tea.lnk").write_text("")
    assert make_app.place_for("Tea") == their_apps / "Tea"


def test_on_windows_a_new_app_gets_in_the_start_menu(tmp_path, their_apps, windows) -> None:
    app = windows_app(their_apps / "Tea", "old")
    (app / "left-over").write_text("")
    (tmp_path / "dist").mkdir()
    make_app.swap(windows_app(tmp_path / "dist/Tea", "new"), app, tmp_path)
    assert (app / "Tea.exe").read_text() == "new" and not (app / "left-over").exists()
    assert [item.name for item in their_apps.iterdir()] == ["Tea"] and windows == ["Tea"]


@pytest.mark.parametrize("closed", ["Tea", ".Tea.new"], ids=["the old one can't move", "the new one can't move"])
def test_on_windows_the_old_app_stays_whole_when_a_file_is_in_use(tmp_path, their_apps, monkeypatch, windows, closed) -> None:
    app, real = windows_app(their_apps / "Tea", "old"), Path.rename

    def rename(self: Path, target: Path) -> Path:
        if self.name == closed:
            raise PermissionError("in use")
        return real(self, target)

    monkeypatch.setattr(Path, "rename", rename)
    (tmp_path / "dist").mkdir()
    with pytest.raises(make_app.StillOpen):
        make_app.swap(windows_app(tmp_path / "dist/Tea", "new"), app, tmp_path)
    assert (app / "Tea.exe").read_text() == "old"
    assert [item.name for item in their_apps.iterdir()] == ["Tea"] and windows == []


def test_on_windows_an_open_app_has_to_be_closed_first(tea, their_apps, monkeypatch, windows) -> None:
    windows_app(their_apps / "Tea Timer", "old", "local.0slop.tea_timer")
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(make_app, "is_open", lambda app: True)
    said = make_app.make(tea)
    assert "NOT INSTALLED YET" in said and "close it" in said
    assert (their_apps / "Tea Timer/Tea Timer.exe").read_text() == "old"


def test_the_windows_icon_holds_every_size(tmp_path) -> None:
    for size in make_app.WINDOWS_ICON_SIZES:
        (tmp_path / f"icon_{size}x{size}.png").write_bytes(f"picture {size}".encode())
    whole = make_app.windows_icon(tmp_path, tmp_path / "app.ico").read_bytes()
    assert struct.unpack_from("<HHH", whole) == (0, 1, 7)
    for number, size in enumerate(make_app.WINDOWS_ICON_SIZES):
        width, *_, length, start = struct.unpack_from("<BBBBHHII", whole, 6 + 16 * number)
        assert (width or 256, whole[start : start + length]) == (size, f"picture {size}".encode())


@pytest.mark.parametrize(("does", "code", "words"), [("raise ValueError('café is gone')", 1, "ValueError: café is gone"), ("sys.exit(3)", 3, ""), ("print('hello')", 0, "hello")])
def test_the_first_start_on_windows_says_what_went_wrong(tmp_path, does, code, words) -> None:
    """A Windows app that stops with an error shows a message and waits for a click, so it looked like it kept running."""
    (tmp_path / "tea").mkdir()
    (tmp_path / "tea/__main__.py").write_text(f"import sys\n{does}\n")
    hook = tmp_path / "hook.py"
    hook.write_text((KIT / "project/checks/quiet.py").read_text() + make_app.FIRST_START_ON_WINDOWS.replace("APP", "tea"))
    ran = subprocess.run([sys.executable, str(hook)], cwd=tmp_path, env={**os.environ, make_app.TRY: str(tmp_path)})
    said = make_app.words_in(tmp_path / "said.txt")
    assert (ran.returncode, make_app.STARTED in said, words in said) == (code, True, True)
