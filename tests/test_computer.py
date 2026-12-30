"""0Slop was made on a Mac. On Windows every hook stopped at its first line, because Python has no fcntl there."""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
CHECKS = KIT / "project/checks"
sys.path.insert(0, str(CHECKS))
import computer

# A Python that says it is on Windows, and misses what isn't there. It runs the script it gets.
LOADED = "import ctypes, multiprocessing, os, runpy, shutil, signal, socket, subprocess, sys, sysconfig, tempfile\n"
LIKE_WINDOWS = LOADED + ("" if computer.WINDOWS else """
class Missing:
    def find_spec(self, name, path=None, target=None):
        if name in ("fcntl", "pwd", "grp", "termios", "resource", "pty"):
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
for name in ("fcntl", "pwd", "grp", "termios", "resource", "pty"):
    sys.modules.pop(name, None)
sys.meta_path.insert(0, Missing())
for name in ("SIGKILL", "SIGBUS", "SIGHUP"):
    delattr(signal, name)
for name in ("killpg", "getpgid", "geteuid", "getuid", "setsid"):
    delattr(os, name)
subprocess.Popen.stays_hidden = True
sysconfig.get_config_vars()
sys.platform = "win32"
""") + "sys.argv = sys.argv[1:]; sys.path.insert(0, os.path.dirname(sys.argv[0]))\n"
RUN = LIKE_WINDOWS + 'runpy.run_path(sys.argv[0], run_name="__main__")'
IMPORT = LIKE_WINDOWS + "import importlib; importlib.import_module(os.path.basename(sys.argv[0])[:-3]); print('fine')"
SCRIPTS = [*CHECKS.glob("*.py"), KIT / "new-project/setup.py", KIT / "update-project/update.py", *(KIT / "project/.claude/hooks" / name for name in ("kit.py", "jobs.py"))]
EVENTS = {
    "load_context": {}, "on_prompt": {"prompt": "hello"}, "at_finish": {},
    "protect_checks": {"tool_name": "Bash", "tool_input": {"command": "git status"}},
    "on_agent": {"tool_input": {"subagent_type": "qa", "prompt": "Look"}},
    "after_edit": {"tool_input": {"file_path": "C:/nowhere/at/all.py"}},
}


@pytest.fixture
def windows(monkeypatch) -> None:
    monkeypatch.setattr(computer, "WINDOWS", True)


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda script: script.stem)
def test_every_script_can_be_loaded_on_windows(script) -> None:
    ran = subprocess.run([sys.executable, "-c", IMPORT, str(script)], capture_output=True, text=True, env={**os.environ, "PYTHONUTF8": "1"})
    assert ran.stdout == "fine\n", ran.stderr


@pytest.mark.parametrize("hook", EVENTS)
def test_every_hook_runs_on_windows(project, hook) -> None:
    event = {"cwd": str(project.folder), "session_id": "s1", "hook_event_name": "Test", **EVENTS[hook]}
    script = str(project.folder / ".claude/hooks" / f"{hook}.py")
    ran = subprocess.run([sys.executable, "-c", RUN, script], input=json.dumps(event), capture_output=True, text=True, env={**os.environ, "PYTHONUTF8": "1"})
    assert (ran.returncode, ran.stderr) == (0, "")


def test_only_one_file_knows_the_computer() -> None:
    """A line that only works on a Mac came back with every new script."""
    for script in [*SCRIPTS, CHECKS / "python/look.py", *(KIT / "project/.claude/hooks").glob("*.py")]:
        if script.name != "computer.py":
            found = [word for word in ("fcntl", ".venv/bin", "os.kill", "symlink_to", '["npm"', '["npx"', '"/dev/null"') if word in script.read_text()]
            assert not found, f"{script.name} uses {found}. Use computer.py"


def test_old_python_on_windows_reads_every_letter(tmp_path) -> None:
    """Python before 3.15 reads files on Windows with an old alphabet. The hooks run on whatever Python is there."""
    script = tmp_path / "hook.py"
    script.write_text(
        f"import shutil, subprocess, sys\nsys.platform = 'win32'\nsubprocess.Popen.stays_hidden = True\nsys.path.insert(0, {str(CHECKS)!r})\n"
        "import computer\nprint(sys.flags.utf8_mode, sys.argv[1:], sys.stdin.read())\nsys.exit(2)\n"
    )
    before = {name: value for name, value in os.environ.items() if name != "PYTHONUTF8"}
    ran = subprocess.run([sys.executable, str(script), "a b"], input="told", capture_output=True, text=True, env={**before, "LC_ALL": "C.UTF-8"})
    # The no of a hook is its exit code, and what it hears comes in from outside. Both have to survive the second start.
    assert (ran.returncode, ran.stdout) == (2, "1 ['a b'] told\n"), ran.stderr


def test_no_black_window_opens(monkeypatch, windows) -> None:
    asked = []

    class Popen:
        def __init__(self, command, creationflags=0) -> None:
            asked.append(creationflags)

    monkeypatch.setattr(subprocess, "Popen", Popen)
    monkeypatch.setattr(computer.ctypes, "windll", types.SimpleNamespace(kernel32=types.SimpleNamespace(SetErrorMode=asked.append)), raising=False)
    computer.hide_windows()
    computer.hide_windows()
    Popen("git")
    Popen("git", creationflags=0x200)
    Popen("cmd", creationflags=0x10)
    assert asked == [computer.NO_MESSAGES, computer.NO_WINDOW, computer.NO_WINDOW | 0x200, 0x10]


# ---------- links


def refuse(*_, **__) -> None:
    raise OSError("You need more rights for this")


def test_a_link_without_special_rights(tmp_path, monkeypatch, windows) -> None:
    made = []
    monkeypatch.setattr(Path, "symlink_to", refuse)
    monkeypatch.setitem(sys.modules, "_winapi", types.SimpleNamespace(CreateJunction=lambda *words: made.append(words)))
    (tmp_path / "folder").mkdir()
    (tmp_path / "file").write_text("x")
    computer.link(tmp_path / "one", tmp_path / "folder")
    computer.link(tmp_path / "two", tmp_path / "file")
    assert made == [(str(tmp_path / "folder"), str(tmp_path / "one"))]
    assert (tmp_path / "two").read_text() == "x"


def test_deleting_a_copy_never_empties_the_packages_of_the_project(tmp_path, windows) -> None:
    """git worktree remove walks through a junction and deletes what is behind it: github.com/anthropics/claude-code/issues/84162"""
    packages, copy = tmp_path / "main/node_modules", tmp_path / "copy"
    packages.mkdir(parents=True)
    (packages / "react.js").write_text("x")
    (tmp_path / "main/.git").mkdir()
    (copy / "deep").mkdir(parents=True)
    (copy / ".git").write_text("gitdir: x")
    for place in (copy / "node_modules", copy / "deep/node_modules", tmp_path / "main/own-link"):
        place.symlink_to(packages)
    computer.drop_links(copy)
    computer.drop_links(tmp_path / "main")
    assert not (copy / "node_modules").exists() and not (copy / "deep/node_modules").exists()
    assert (packages / "react.js").exists() and (tmp_path / "main/own-link").exists()


def test_a_merge_lets_go_of_the_links_first(tmp_path, monkeypatch) -> None:
    import merge

    asked = []
    monkeypatch.setattr(computer, "drop_links", lambda copy: asked.append(copy))
    monkeypatch.setattr(merge, "try_run", lambda command, where: asked.append(command[1:3]))
    merge.try_git("worktree", "remove", "--force", str(tmp_path), where=tmp_path)
    merge.try_git("worktree", "unlock", str(tmp_path), where=tmp_path)
    assert asked == [tmp_path, ["worktree", "remove"], ["worktree", "unlock"]]


# ---------- other programs


def test_two_scripts_wait_for_each_other(tmp_path) -> None:
    code = f"import sys, time; sys.path.insert(0, {str(CHECKS)!r}); import computer; f = open({str(tmp_path / 'lock')!r}, 'w'); computer.lock(f); print('has it', flush=True); time.sleep(1)"
    with subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True) as other:
        assert other.stdout.readline() == "has it\n"
        began = time.monotonic()
        with (tmp_path / "lock").open("w") as mine:
            computer.lock(mine)
        assert time.monotonic() - began > 0.5


def test_asking_if_a_program_runs_leaves_it_alone() -> None:
    with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"]) as other:
        assert computer.is_running(other.pid) and computer.is_running(other.pid)
        assert other.poll() is None
        computer.stop(other)
        other.wait()
    assert not computer.is_running(other.pid)


def test_web_tools_start_without_their_cmd_file(tmp_path, monkeypatch, windows) -> None:
    """A .cmd file breaks on long commands and on signs like & and %, so the script behind it is started."""
    tools = tmp_path / "node_modules/.bin"
    tools.mkdir(parents=True)
    line = '@ECHO off\nIF EXIST "%dp0%\\node.exe" (\n)\nendLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & "%_prog%"  "%dp0%\\..\\{}" %*\n'
    (tools / "eslint.cmd").write_text(line.format("eslint\\bin\\eslint.js"))
    (tools / "other.cmd").write_text('@ECHO off\n"%dp0%\\..\\other\\other.exe"   %*\n')
    (tools / "tsc.cmd").write_text(line.format("typescript\\bin\\tsc"))
    monkeypatch.setattr(computer.shutil, "which", lambda name: f"C:/{name}.exe")
    assert computer.web_tool(tools, "tsc") == ["C:/node.exe", str(tmp_path / "node_modules/typescript/bin/tsc")]
    assert computer.web_tool(tools, "eslint") == ["C:/node.exe", str(tmp_path / "node_modules/eslint/bin/eslint.js")]
    assert computer.web_tool(tools, "other") == [str(tmp_path / "node_modules/other/other.exe")]


def test_the_empty_python3_of_windows_is_noticed(monkeypatch, windows) -> None:
    """Windows has a python3 that only opens its store. The hooks then never ran, and nothing protected the project."""
    only_a_stand_in = shutil.which("false")
    monkeypatch.setattr(computer.shutil, "which", lambda name: only_a_stand_in)
    assert not computer.has_python3()
    monkeypatch.setattr(computer.shutil, "which", lambda name: sys.executable)
    assert computer.has_python3()


@pytest.mark.parametrize(
    ("command", "blocked"),
    [
        (r"Set-Content .\checks\rules.toml 'x'", True),
        (r"Remove-Item -Recurse checks\rules.toml", True),
        (r"git status; del .claude\settings.json", True),
        ("Stop-Process -Name python", True),
        ("taskkill /F /IM python.exe", True),
        ("Stop-Process -Id 12", False),
        ("taskkill /PID 12", False),
        (r"Get-Content checks\rules.toml", False),
        ("git log -1 --format='del and move and copy checks/'", False),
    ],
)
def test_the_rules_also_hold_in_powershell(project, command, blocked) -> None:
    said = project.hook("protect_checks", tool_name="PowerShell", tool_input={"command": command})
    assert (said.returncode == 2) is blocked, said.stderr


def test_claude_code_asks_before_powershell_too() -> None:
    hooks = json.loads((KIT / "project/.claude/settings.json").read_text())["hooks"]["PreToolUse"]
    assert any({"Bash", "PowerShell"} <= set(one["matcher"].split("|")) for one in hooks)


# ---------- the scripts that use it


def in_a_program(code: str, folder: Path, **more: str) -> str:
    ran = subprocess.run([sys.executable, "-c", code], cwd=folder, capture_output=True, text=True, env={**os.environ, "QT_QPA_PLATFORM": "offscreen", **more})
    assert ran.returncode == 0, ran.stderr
    return ran.stdout.strip()


def test_a_lock_only_counts_while_its_agent_runs(project) -> None:
    asks = "import jobs; print(jobs.agents_at_work())"
    hooks = project.folder / ".claude/hooks"
    assert in_a_program(asks, hooks) == "False"
    project.git("worktree", "add", "-q", "-b", "job", str(project.folder / ".claude/worktrees/job"))
    for number, works in ((os.getpid(), "True"), (2**22 + 1, "False")):
        project.git("worktree", "lock", "--reason", f"claude agent a1 (pid {number})", str(project.folder / ".claude/worktrees/job"))
        assert in_a_program(asks, hooks) == works
        project.git("worktree", "unlock", str(project.folder / ".claude/worktrees/job"))


def test_the_tools_are_found_in_both_kinds_of_project(tmp_path) -> None:
    for home, tools in (("new", ".venv"), (".0slop", ".0slop/.venv")):
        (tmp_path / home / "checks").mkdir(parents=True)
        for name in ("computer.py", "place.py"):
            shutil.copy(CHECKS / name, tmp_path / home / "checks")
        said = in_a_program("import computer, place; print(place.ADDED, computer.python(place.HOME.parent / 'main').as_posix())", tmp_path / home / "checks")
        assert said == f"{home == '.0slop'} {computer.program(tmp_path / 'main' / tools, 'python').as_posix()}"


def test_unused_code_is_named_the_same_on_windows(tmp_path, monkeypatch) -> None:
    import python_checks

    (tmp_path / "src/tea").mkdir(parents=True)
    (tmp_path / "src/tea/pot.py").write_text("def pour() -> None:\n    pass\n")
    monkeypatch.setattr(python_checks, "start", lambda *_: "src\\tea\\pot.py:1: unused function 'pour' (60% confidence)\n")
    assert [problem.path for problem in python_checks.vulture(tmp_path)] == ["src/tea/pot.py"]


def test_a_password_is_still_found(tmp_path) -> None:
    import secrets_check

    (tmp_path / "keys.py").write_text("key = '" + "ghp_" + "aB3dE5fG7hJ9kL1mN2pQ4rS6tU8vW0xY2zA4" + "'\n")
    assert {problem.path for problem in secrets_check.find(tmp_path, ["keys.py"])} == {"keys.py"}


@pytest.mark.parametrize("name", ["chrome-headless-shell-win64/chrome-headless-shell.exe", "chrome-headless-shell-mac-arm64/chrome-headless-shell"])
def test_a_sketch_finds_the_small_browser(tmp_path, monkeypatch, name) -> None:
    import sketch

    file = tmp_path / "chromium_headless_shell-1" / name
    file.parent.mkdir(parents=True)
    file.write_text("")
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path))
    assert sketch.browsers()[0] == str(file)


def test_the_server_of_a_site_is_stopped_again(tmp_path) -> None:
    import web_checks

    (tmp_path / "tests/screens").mkdir(parents=True)
    (tmp_path / "tests/screens/start.json").write_text(json.dumps({"start": "python3 -m http.server {port}"}))
    (tmp_path / "tests/screens/home.json").write_text('["/"]')
    with web_checks.running(tmp_path) as pages:
        port = int(pages[0]["url"].rpartition(":")[2].strip("/"))
        socket.create_connection(("127.0.0.1", port), timeout=5).close()
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=5)


def test_an_app_names_the_computer_it_is_on_and_words_are_as_large(tmp_path) -> None:
    code = (
        "import sys; from PyQt6.QtWidgets import QApplication; import subprocess; sys.platform = '{}'; from APP.ui import style; "
        "app = QApplication([]); print(style.SAME_AS_COMPUTER, style.text_font(20).pointSizeF())"
    )
    starter = KIT / "new-project/starters/mac/src"
    assert in_a_program(code.format("darwin"), tmp_path, PYTHONPATH=str(starter)) == "Same as your Mac 20.0"
    assert in_a_program(code.format("win32"), tmp_path, PYTHONPATH=str(starter)) == "Same as your PC 15.0"


@pytest.mark.parametrize("point", [1, 0.75], ids=["mac", "windows"])
def test_small_words_are_too_small_on_every_computer(point) -> None:
    """A point is larger on Windows, so the planted mistakes were fine there."""
    code = f"""
import look
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton
look.POINT = {point}
app = QApplication([])
import sys; sys.path.insert(0, "../answer-sheets/screens")
import hidden, visible
for build in (hidden.bad_text_small_sheet, hidden.bad_text_small_button, visible.tiny_words):
    window = build()
    window.grab()
    print(min(look.points(part.font()) for kind in (QLabel, QPushButton) for part in [*window.findChildren(kind), window] if isinstance(part, kind)) < look.SMALLEST_TEXT)
"""
    assert in_a_program(code, CHECKS / "python").split() == ["True"] * 3
