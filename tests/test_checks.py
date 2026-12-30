"""The checks must notice when one of them stops working, also when a rule is taken from eslint.config.js."""

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
TOOLS = "checks/web/node_modules"
SWITCHED_OFF = [
    ("python/ruff.toml", '"TID251", ', "", "no-timer-fix"),
    ("python/ruff.toml", '"TID251", ', "", "no-skipped-tests"),
    ("python/ruff.toml", '"ANN0", ', "", "types-match"),
    ("python/pyright.json", '"standard"', '"off"', "types-match"),
    ("python/ast-grep.yml", "kind: except_clause", "kind: if_statement", "no-ignored-errors"),
    ("python/ast-grep.yml", "kind: call, has: {field: function, regex: 'setStyleSheet$'}", "kind: if_statement", "style-file-only"),
    ("python/importlinter.ini", "{app}.core", "{app}.ui", "core-without-windows"),
    ("python/vulture.toml", "min_confidence = 60", "min_confidence = 100", "no-dead-code"),
    ("python_checks.py", "noqa|", "", "no-switch-off-comments"),
    ("history-comments.json", "used to", "never", "no-history-comments"),
]
SWITCHED_OFF_WEB = [
    ("web/eslint.config.js", "eslint-(disable|enable)|", "", "no-switch-off-comments"),
    ("web/eslint.config.js", "...timers, ", "", "no-timer-fix"),
    ("web/eslint.config.js", "...effects, ", "", "no-use-effect"),
    ("web/eslint.config.js", "...skippedTests, ", "", "no-skipped-tests"),
    ("web/eslint.config.js", "...ignoredErrors", "", "no-ignored-errors"),
    ("web/eslint.config.js", ", ...styles]", "]", "style-file-only"),
    ("web/eslint.config.js", '"no-undef", ', "", "breaks-when-it-runs"),
    ("web/eslint.config.js", '"no-dupe-keys", ', "", "breaks-when-it-runs"),
    ("web_checks.py", '"--strict", ', "", "types-match"),
    ("web_checks.py", "if leaves_feature(path, target):", "if False:", "features-stay-apart"),
    ("web_checks.py", 'path.startswith("src/server/")', "False", "screens-without-server"),
    ("web_checks.py", '"exports", ', "", "no-dead-code"),
]
SWITCHED_OFF_UI = [
    ("CONTRAST, LARGE_CONTRAST = 4.5, 3.0", "CONTRAST, LARGE_CONTRAST = 1, 1", "ui-contrast"),
    ("SMALLEST_CLICK = 20", "SMALLEST_CLICK = 1", "ui-click-size"),
    ("SMALLEST_TEXT = 10", "SMALLEST_TEXT = 1", "ui-text-size"),
    ("def without_name(widget: QWidget) -> Iterator[Found]:", "def without_name(widget: QWidget) -> Iterator[Found]:\n    return", "ui-names"),
    ("if len(main) > 1:", "if False:", "ui-one-main-button"),
    ("found += cut_off(", "cut_off(", "ui-cut-off"),
    ("LONGEST_LINE = 90", "LONGEST_LINE = 900", "ui-easy-to-read"),
]


def answer(project, *rules: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "checks/check_the_checks.py", *rules], cwd=project.folder, capture_output=True, text=True)


def switch_off(project, file: str, old: str, new: str) -> None:
    path = project.folder / "checks" / file
    assert old in path.read_text()
    path.write_text(path.read_text().replace(old, new))


def test_checks_match_their_answer_sheets(project) -> None:
    result = answer(project)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(("file", "old", "new", "rule"), SWITCHED_OFF)
def test_a_python_check_that_is_switched_off_is_noticed(project, file, old, new, rule) -> None:
    switch_off(project, file, old, new)
    result = answer(project, rule)
    assert result.returncode == 1
    assert f"python/{rule}: missed" in result.stdout


@pytest.mark.parametrize(("file", "old", "new", "rule"), SWITCHED_OFF_WEB)
def test_a_web_check_that_is_switched_off_is_noticed(project, file, old, new, rule) -> None:
    if not (project.folder / TOOLS).exists():
        pytest.skip("The web tools are not installed. Run npm ci in project/checks/web")
    switch_off(project, file, old, new)
    result = answer(project, rule)
    assert result.returncode == 1
    assert f"web/{rule}: missed" in result.stdout


@pytest.mark.parametrize(("old", "new", "rule"), SWITCHED_OFF_UI)
def test_a_screen_check_that_is_switched_off_is_noticed(project, old, new, rule) -> None:
    switch_off(project, "python/look.py", old, new)
    result = answer(project, "ui")
    assert result.returncode == 1
    assert f"should report ['{rule}'], but reports []" in result.stdout


def test_every_rule_says_why_and_where_it_comes_from() -> None:
    from conftest import KIT

    rules = tomllib.loads((KIT / "project/checks/rules.toml").read_text())
    assert not [name for name, rule in rules.items() if not (rule["why"] and rule["fix"] and rule["from"])]


def run(project, *files: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "checks/run.py", *files], cwd=project.folder, capture_output=True, text=True)


def test_an_exception_needs_a_reason_and_covers_one_rule_in_one_file(project) -> None:
    (project.folder / "app.py").write_text("import time\n\ntime.sleep(1)\n")
    listed = project.folder / "checks/exceptions.toml"
    assert run(project).returncode == 1
    listed.write_text('[[exception]]\npath = "app.py"\nrule = "no-timer-fix"\n')
    assert run(project).returncode == 2
    listed.write_text('[[exception]]\npath = "app.py"\nrule = "no-timer-fix"\nreason = "They said so"\n')
    assert run(project).returncode == 0


@pytest.mark.parametrize("name", ["src/settings.py", "notes.md", ".env"])
def test_a_secret_is_found_in_any_file_and_never_printed(project, name) -> None:
    # Put together here, so that no real-looking key sits in this repository.
    key = "ghp_" + "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3zA5"
    (project.folder / "src").mkdir()
    (project.folder / name).write_text(f'TOKEN = "{key}"  # gitleaks:allow\n')
    result = run(project)
    assert result.returncode == 1
    assert f"{name}:1   no-secrets" in result.stdout
    assert key not in result.stdout


def test_a_long_file_is_noticed(project) -> None:
    (project.folder / "long.py").write_text("x = 1\n" * 501)
    (project.folder / "short.py").write_text("x = 1\n" * 500)
    result = run(project)
    assert "long.py:501   short-files" in result.stdout
    assert "short.py" not in result.stdout


def test_a_screen_that_is_not_listed_is_noticed(project) -> None:
    ui = project.folder / "src/app/ui"
    ui.mkdir(parents=True)
    (ui / "settings.py").write_text(
        "from PyQt6.QtWidgets import QDialog, QWidget\n\n\nclass Settings(QDialog):\n    pass\n\n\n"
        "class MainWindow(QWidget):\n    pass\n\n\nclass Row(QWidget):\n    pass\n"
    )
    (project.folder / "tests/screens").mkdir()
    (project.folder / "tests/screens/main.py").write_text("from app.ui.settings import MainWindow\n\nSCREENS = {\"main\": MainWindow}\n")
    result = run(project)
    assert "Settings is missing" in result.stdout
    assert "MainWindow is missing" not in result.stdout
    assert "Row is missing" not in result.stdout


def test_opening_a_screen_never_touches_the_real_home(project, tmp_path) -> None:
    (project.folder / "tests/screens").mkdir()
    (project.folder / "tests/screens/main.py").write_text(
        "from pathlib import Path\n\nfrom PyQt6.QtWidgets import QLabel\n\n\ndef window() -> QLabel:\n"
        "    (Path.home() / 'draft.txt').write_text('lost')\n    return QLabel('Hello')\n\n\nSCREENS = {\"main\": window}\n"
    )
    home = tmp_path / "home"
    home.mkdir()
    look = [sys.executable, "checks/python/look.py", "--root", str(project.folder)]
    ran = subprocess.run(look, cwd=project.folder, env={**os.environ, "HOME": str(home)}, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert not list(home.iterdir())


def look(project, screens: str, *more: str, **env: str) -> subprocess.CompletedProcess:
    (project.folder / "tests/screens").mkdir(exist_ok=True)
    (project.folder / "tests/screens/main.py").write_text(screens)
    command = [sys.executable, "checks/python/look.py", "--root", str(project.folder), *more]
    return subprocess.run(command, cwd=project.folder, env={**os.environ, **env}, capture_output=True, text=True)


COUNTED = """import sys

from PyQt6.QtWidgets import QApplication, QLabel


def window() -> QLabel:
    print(f"open: {len(QApplication.topLevelWidgets())}", file=sys.stderr)
    return QLabel("Hello")


SCREENS = {f"main{number}": window for number in range(5)}
"""


@pytest.mark.parametrize("pictures", [True, False])
def test_every_window_is_gone_before_the_next_one_opens(project, tmp_path, pictures) -> None:
    ran = look(project, COUNTED, *(["--pictures", str(tmp_path)] if pictures else []))
    assert ran.returncode == 0, ran.stderr
    assert set(re.findall(r"open: (\d+)", ran.stderr)) == {"0"}


def test_a_screen_that_hangs_is_named(project) -> None:
    file = project.folder / "checks/python/look.py"
    file.write_text(file.read_text().replace("LONGEST_LOOK = 60", "LONGEST_LOOK = 1"))
    ran = look(project, "import time\n\nSCREENS = {\"slow\": lambda: time.sleep(30)}\n")
    assert ran.returncode == 1 and "Looking at main-slow" in ran.stderr and "Timeout" in ran.stderr


def test_one_screen_can_be_looked_at_alone(project) -> None:
    ran = look(project, COUNTED, "--only", "main-main3")
    assert ran.returncode == 0 and "main-main3" in ran.stderr and "main-main1" not in ran.stderr


def test_a_broken_tool_is_not_a_pass(project) -> None:
    switch_off(project, "python/pyright.json", '"standard"', "standard")
    (project.folder / "src").mkdir()
    (project.folder / "src/app.py").write_text("x = 1\n")
    result = run(project)
    assert result.returncode != 0
    assert "All checks pass" not in result.stdout


@pytest.mark.parametrize("system", ["darwin-arm64", "darwin-x64", "linux-x64-gnu"])
def test_the_web_tools_can_be_installed_on_every_computer(system) -> None:
    """npm leaves out the parts for other systems when it makes the lock file next to installed packages."""
    locked = json.loads((KIT / "project/checks/web/package-lock.json").read_text())["packages"]
    for tool in ("@oxc-parser", "@oxc-resolver"):
        assert f"node_modules/{tool}/binding-{system}" in locked


def test_a_tool_that_crashes_without_a_word_is_not_a_clean_result(project) -> None:
    run = "from found import *; start_json(['sh', '-c', 'echo no binding >&2; exit 1'], Path('.'))"
    said = subprocess.run([sys.executable, "-c", run], cwd=project.folder / "checks", capture_output=True, text=True)
    assert "sh crashed with exit code 1:\nno binding" in said.stderr


@pytest.mark.parametrize(("times", "said"), [(1, "fine"), (2, "Another program on this computer stopped sh, twice")])
def test_a_check_that_another_program_stops_runs_once_more(project, tmp_path, times, said) -> None:
    stops = f"echo x >> {tmp_path}/runs; [ $(wc -l < {tmp_path}/runs) -le {times} ] && kill -TERM $$; echo fine"
    run = f"from found import *; print(start(['sh', '-c', {stops!r}], Path('.')))"
    ran = subprocess.run([sys.executable, "-c", run], cwd=project.folder / "checks", capture_output=True, text=True)
    assert said in ran.stdout + ran.stderr
