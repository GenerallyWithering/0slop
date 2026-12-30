"""Python stays out of sight: no icon in the Dock, and no message that Python quit."""

import os
import subprocess
import sys

import pytest

from conftest import KIT

CHECKS = KIT / "project/checks"
CRASH = "import os, quiet; quiet.no_crash_window(); os.{how}"
ON_SCREEN = """
import ctypes, os, quiet
quiet.no_dock_icon()
os.environ["QT_QPA_PLATFORM"] = "cocoa"
os.environ["QT_MAC_DISABLE_FOREGROUND_APPLICATION_TRANSFORM"] = "1"
from PyQt6.QtWidgets import QApplication
app = QApplication([])
objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
objc.objc_getClass.restype = objc.sel_registerName.restype = ctypes.c_void_p
ask = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(("objc_msgSend", objc))
me = ask(objc.objc_getClass(b"NSApplication"), objc.sel_registerName(b"sharedApplication"))
print("in the Dock" if not ask(me, objc.sel_registerName(b"activationPolicy")) else "hidden")
"""


def run(code: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", code], cwd=CHECKS, capture_output=True, text=True)


@pytest.mark.parametrize("how", ["abort()", "kill(os.getpid(), 11)"])
def test_a_crash_ends_quietly_and_says_where(how) -> None:
    ran = run(CRASH.format(how=how))
    # Below zero means that the computer saw the crash. A Mac then shows a message.
    assert ran.returncode > 0
    assert "Fatal Python error" in ran.stderr and "<string>" in ran.stderr


@pytest.mark.skipif(sys.platform != "darwin", reason="Only a Mac has a Dock")
def test_drawing_screens_shows_no_icon() -> None:
    assert run(ON_SCREEN).stdout.strip() == "hidden"
    assert run(ON_SCREEN.replace("quiet.no_dock_icon()", "")).stdout.strip() == "in the Dock"


def test_an_error_while_a_button_is_clicked_ends_quietly() -> None:
    """PyQt stops all of Python when a clicked button runs into an error."""
    code = """
import quiet
quiet.no_crash_window()
from PyQt6.QtWidgets import QApplication, QPushButton
app = QApplication([])
button = QPushButton("Save")
button.clicked.connect(lambda: 1 / 0)
button.click()
"""
    ran = subprocess.run([sys.executable, "-c", code], cwd=CHECKS, capture_output=True, text=True, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    assert ran.returncode > 0 and "ZeroDivisionError" in ran.stderr


def test_typing_works_with_every_letter() -> None:
    code = """
import quiet
quiet.type_every_letter()
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QLineEdit
app = QApplication([])
field = QLineEdit()
QTest.keyClicks(field, "Zoë 🍵 1,5")
QTest.keyClick(field, "€")
print(ascii(field.text()))
"""
    ran = subprocess.run([sys.executable, "-c", code], cwd=CHECKS, capture_output=True, text=True, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    assert ran.stdout.strip() == ascii("Zoë 🍵 1,5€"), ran.stderr


SAVES = """from PyQt6.QtCore import QCoreApplication, QSettings

QCoreApplication.setOrganizationName("0slop-settings-test")
QCoreApplication.setApplicationName("0slop-settings-test")
name = "0slop-settings-test"
kinds = [
    lambda: QSettings(),
    lambda: QSettings(name, name),
    lambda: QSettings(QSettings.Scope.UserScope, name, name),
    lambda: QSettings(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, name, name),
]
"""


def test_tests_never_touch_the_real_settings(mac_like_project, tmp_path) -> None:
    """A Mac ignores the pretend home here, so tests of an app erased what the person had chosen in it."""
    real = SAVES + "[(kind().setValue('look', 'theirs'), kind().sync()) for kind in kinds]"
    look = SAVES + "print([kind().value('look') for kind in kinds])"
    clear = SAVES + "[(kind().clear(), kind().sync()) for kind in kinds]"
    try:
        run(real)
        test = SAVES + """

def test_it():
    for kind in kinds:
        assert kind().value("look") is None
        assert kind().fileName().startswith(FOLDER)
        kind().setValue("look", "test")
        kind().sync()
        kind().clear()
""".replace("FOLDER", repr(str(tmp_path)))
        ran = mac_like_project(test)
        assert ran.returncode == 0, ran.stdout
        assert run(look).stdout.strip() == str(["theirs"] * 4)
    finally:
        run(clear)


def test_a_crash_in_a_project_test_is_a_failed_test(mac_like_project) -> None:
    ran = mac_like_project("import os\n\n\ndef test_it():\n    os.abort()\n")
    assert ran.returncode > 0
    # This is what an agent gets to see of it.
    sys.path.insert(0, str(CHECKS))
    from go import worth_reading

    shown = worth_reading(ran.stderr + "a library\n" * 1000)
    assert "Fatal Python error" in shown and "in test_it" in shown and len(shown) <= 2000


@pytest.fixture
def mac_like_project(tmp_path):
    (tmp_path / "conftest.py").write_text((KIT / "project/conftest.py").read_text())
    (tmp_path / "checks").mkdir()
    for name in ("quiet.py", "computer.py"):
        (tmp_path / "checks" / name).write_text((CHECKS / name).read_text())

    def start(test: str) -> subprocess.CompletedProcess:
        (tmp_path / "test_it.py").write_text(test)
        home = str(tmp_path)
        safe = {"HOME": home, "G_KIT_HOME": home, "QT_QPA_PLATFORM": "offscreen"}
        return subprocess.run([sys.executable, "-m", "pytest", "-q", "test_it.py"], cwd=tmp_path, capture_output=True, text=True, env={**os.environ, **safe})

    return start


def test_a_test_cannot_reach_another_computer(project) -> None:
    (project.folder / "tests/test_net.py").write_text(
        "import socket\nimport threading\n\nimport pytest\n\n\n"
        "def test_far() -> None:\n    with pytest.raises(PermissionError, match='127.0.0.1'):\n        socket.create_connection(('1.0.0.5', 80), timeout=1)\n\n\n"
        "def test_near() -> None:\n    with socket.create_server(('127.0.0.1', 0)) as server:\n        socket.create_connection(server.getsockname(), timeout=5).close()\n"
    )
    ran = project.script("go.py", "--test", "tests/test_net.py")
    assert "2 passed" in ran.stdout, ran.stdout


def test_an_app_runs_its_tests_at_the_same_time_each_with_its_own_home(project) -> None:
    """Argus has 699 tests, and they ran one after the other on one core of ten."""
    seen = project.folder.parent / "seen"
    seen.mkdir()
    asks = "import os\nimport pathlib\n\n\ndef test_home() -> None:\n    home = os.environ['HOME']\n    pathlib.Path({!r}, os.environ['PYTEST_XDIST_WORKER']).write_text(home)\n    assert os.listdir(home) == []\n"
    for number in range(4):
        (project.folder / "tests" / f"test_home_{number}.py").write_text(asks.format(str(seen)) + f"    pathlib.Path(home, 'saved-{number}').mkdir()\n    pathlib.Path(home, 'saved-{number}').rmdir()\n")
    ran = project.script("go.py", "--test")
    homes = {file.read_text() for file in seen.iterdir()}
    assert ran.returncode == 0, ran.stdout
    assert len(homes) == len(list(seen.iterdir())) > 0
