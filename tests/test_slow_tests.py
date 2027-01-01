"""A large project that was there before, with tests that take an hour."""

import json
import re
import sys
from pathlib import Path

import pytest
import test_existing as existing
from test_existing import ANSWERS, GOOD, KIT, PYTEST, QA, STYLE, git, hook, job, look, run, write

old, added, proven = existing.old, existing.added, existing.proven
FAR = "from pathlib import Path\n\n\ndef test_far():\n    assert 'BROKEN' not in ''.join(one.read_text() for one in sorted(Path('app').iterdir()) if one.is_file())\n"
BREAKS = {**GOOD, "app/trips.py": GOOD["app/trips.py"] + "\n\nBROKEN = 1\n"}
PLAN = "# Trips\n\n## 1. Average\nAbout 1% of a week.\n\n- [ ] You see the average price\n- [ ] You see the days\n"
AVERAGE, DAYS = "You see the average price", "You see the days"


def change(folder: Path, name: str, **more) -> None:
    file = folder / ".0slop" / name
    file.write_text(json.dumps({**json.loads(file.read_text()), **more}))


@pytest.fixture
def slow(proven, tmp_path) -> Path:
    """All tests took an hour, and one of them looks at the whole app without naming a file. Each time that all run is counted."""
    write(proven, {"tests/test_far.py": FAR})
    git(proven, "add", "-A")
    git(proven, "commit", "-qm", "A test from far away")
    change(proven, "known.json", seconds=3500)
    change(proven, "project.json", tests={**ANSWERS["tests"], "all": f'echo x >> "{tmp_path}/runs"; {PYTEST}'})
    return proven


def whole_runs(folder: Path) -> int:
    file = folder.parent / "runs"
    return len(file.read_text().split()) if file.exists() else 0


def merge(folder: Path, name: str) -> str:
    done = run(folder, "python3", ".0slop/checks/merge.py", f"job/{name}", f"Job {name}")
    return done.stdout + done.stderr


def ready(folder: Path, name: str, files: dict[str, str], *lines: str) -> Path:
    """A job that the testers said yes to. It proves these lines of the plan."""
    copy = job(folder, name, files, "Feature: Average" if lines else "Small change: average")
    run(copy, "python3", str(folder / ".0slop/checks/go.py"), "--finish")
    plan = "".join(f"- [{'x' if line in lines else ' '}] {line} Test: tests/test_average.py::test_average\n" for line in (AVERAGE, DAYS))
    for who, report in (("qa", QA + f"## Plan\n{plan}"), ("wander", QA), ("style", STYLE)):
        said = look(folder, copy, who, report)
        assert said.returncode == 0, said.stderr
    return copy


def test_a_merge_only_runs_the_tests_about_its_change_and_says_so(slow) -> None:
    """Every merge ran all tests of a large project, and that took 58 minutes each time."""
    copy = ready(slow, "one", GOOD)
    assert "Everything passes" not in run(copy, "python3", str(slow / ".0slop/checks/go.py")).stdout
    assert "Only the tests about this change ran" in run(slow, "python3", ".0slop/checks/merge.py", "--try", "job/one").stdout
    said = merge(slow, "one")
    assert "Merged job/one" in said, said
    assert whole_runs(slow) == 0
    assert "NOT TESTED" in said and "Only the tests about this change ran" in said and "58 minutes" in said


def test_the_last_line_of_a_feature_runs_every_test(slow) -> None:
    (slow / ".0slop/docs/new-plan.md").write_text(PLAN)
    assert "This is the plan now" in hook(slow, "on_prompt", prompt="go").stdout
    ready(slow, "one", BREAKS, AVERAGE)
    assert "Merged job/one" in merge(slow, "one")
    assert whole_runs(slow) == 0
    ready(slow, "two", {"app/days.py": "def days(trip):\n    return len(list(trip))\n"}, DAYS)
    said = merge(slow, "two")
    assert "NOT DONE" in said and "didn't before:\ntests/test_far.py::test_far" in said, said
    assert "earlier job" in said
    assert whole_runs(slow) == 1


def test_nothing_goes_to_the_people_before_every_test_ran(slow) -> None:
    before = git(slow, "rev-parse", "main")
    ready(slow, "one", BREAKS)
    assert "Merged job/one" in merge(slow, "one")
    release = ("python3", ".0slop/checks/merge.py", "--release")
    hook(slow, "on_prompt", prompt="release it")
    said = run(slow, *release).stdout
    assert "NOT DONE" in said and "didn't before:\ntests/test_far.py::test_far" in said, said
    assert git(slow, "rev-parse", "main") == before
    write(slow, {"app/trips.py": GOOD["app/trips.py"]})
    git(slow, "commit", "-qam", "Fix it")
    hook(slow, "on_prompt", prompt="release it")
    assert "Released to main" in run(slow, *release).stdout
    assert whole_runs(slow) == 2


def test_a_finished_feature_is_released_without_testing_it_twice(slow) -> None:
    (slow / ".0slop/docs/new-plan.md").write_text(PLAN)
    hook(slow, "on_prompt", prompt="go")
    ready(slow, "one", GOOD, AVERAGE, DAYS)
    said = merge(slow, "one")
    assert "Average is finished" in said and "Only the tests about this change ran" not in said, said
    hook(slow, "on_prompt", prompt="release it")
    assert "Released to main" in run(slow, "python3", ".0slop/checks/merge.py", "--release").stdout
    assert whole_runs(slow) == 1


@pytest.mark.parametrize(("files", "settings"), [
    ({"settings.ini": "a = 1\n"}, {}),
    ({**GOOD, "requirements.txt": "httpx\n"}, {"packages": ["requirements.txt"]}),
    (GOOD, {"release": "", "send": True}),
])
def test_a_merge_still_runs_everything_when_less_would_prove_nothing(slow, files, settings) -> None:
    """No test names a settings file, new packages reach every test, and here each merge goes to the people right away."""
    change(slow, "project.json", **settings)
    ready(slow, "one", files)
    assert "Merged job/one" in merge(slow, "one")
    assert whole_runs(slow) == 1


def test_proving_shows_that_it_is_still_busy(added) -> None:
    """It ran for an hour without a word, and nobody could see if it hung."""
    file = added / ".0slop/checks/theirs.py"
    file.write_text(re.sub(r"^SIGN_OF_LIFE = 60$", "SIGN_OF_LIFE = 0.2", file.read_text(), flags=re.MULTILINE))
    write(added, {"tests/test_skipped.py": "import time\n\nimport pytest\n\n\ndef test_slow():\n    time.sleep(1)\n\n\n@pytest.mark.skip\ndef test_later():\n    pass\n"})
    git(added, "add", "-A")
    git(added, "commit", "-qm", "Slow")
    with (added.parent / "said.txt").open("w") as said:
        existing.subprocess.run(["python3", ".0slop/checks/theirs.py", "--prove"], cwd=added, stdout=said, check=True)
    shown = (added.parent / "said.txt").read_text()
    assert shown.index("All tests of the project") < shown.index("Still busy") < shown.index("PROVEN")
    assert "1 test was skipped" in shown


@pytest.mark.parametrize(("shown", "number"), [
    ("SKIPPED [2] tests/a.py:3: later\n=== 3 passed, 2 skipped in 0.02s ===", 2),
    ("3 passed in 0.02s", 0),
    ("Test Suites: 1 skipped, 2 passed, 2 of 3 total\nTests:       4 skipped, 2 passed, 6 total", 4),
    (" Test Files  1 passed | 1 skipped (2)\n      Tests  3 passed | 5 skipped (8)", 5),
    ("OK (skipped=2)", 2),
    ("ℹ skipped 3\nℹ todo 0", 3),
    ("# skipped 3\n# todo 0", 3),
    ("test result: ok. 1 passed; 0 failed; 2 ignored; 0 measured\ntest result: ok. 0 passed; 0 failed; 1 ignored; 0 measured", 3),
    ("Tests run: 3, Failures: 0, Errors: 0, Skipped: 1, Time elapsed: 1 s\nTests run: 5, Failures: 0, Errors: 0, Skipped: 2", 2),
    ("Tests: 4, Assertions: 2, Failures: 2, Skipped: 1, Risky: 1.", 1),
    ("Passed!  - Failed: 0, Passed: 5, Skipped: 1, Total: 6\nPassed!  - Failed: 0, Passed: 5, Skipped: 2, Total: 7", 3),
    ("2 runs, 2 assertions, 0 failures, 0 errors, 1 skips", 1),
    ("3 examples, 0 failures, 1 pending", 1),
])
def test_skipped_tests_are_counted_in_every_language(shown, number, monkeypatch) -> None:
    monkeypatch.syspath_prepend(str(KIT / "project/checks"))
    import theirs
    assert theirs.skipped(shown) == number


@pytest.mark.parametrize(("line", "said"), [
    ("- Adds up: `app/trips.py:400`", "has 6 lines"),
    ("- Adds up: `app/trips.py:4-9`", "has 6 lines"),
    ("- `long()` is the example: `app/long.py:2`", "`long` isn't near `app/long.py:2`. It is at line 60"),
    ("- `Trips.gone()` is the example: `app/long.py:2`", "`gone` isn't near `app/long.py:2`"),
    ("- `LongTrip` is the example: `app/long.py:2`", "`LongTrip` isn't near `app/long.py:2`"),
    ("- `total` is the example, tested with `pytest`: `app/trips.py:4`", ""),
    ("- `long(trip)` is the example: `app/long.py:58-61`", ""),
    ("- It runs on `localhost:8000`: `app/trips.py`", ""),
])
def test_the_page_can_not_name_a_line_that_is_not_there(proven, line, said) -> None:
    write(proven, {"app/long.py": "x = 1\n" * 59 + "def long(trip):\n    return trip\n"})
    parts = "\n".join(f"## {name}\n- About it: `app/days.py`" for name in ("What it does", "Folders", "Style", "Start and test", "Its own rules", "Careful"))
    (proven / ".0slop/docs/project.md").write_text(f"# Trips\n{parts}\n{line}\n")
    checked = run(proven, "python3", ".0slop/checks/page.py", "--check")
    assert (said in checked.stdout if said else checked.returncode == 0), checked.stdout + checked.stderr


def test_a_file_that_does_not_exist_never_passes(project) -> None:
    for words in (["app/nothing.py"], ["--test", "tests/test_nothing.py::test_a"], ["--test", "tests/nothing.test.tsx"]):
        said = project.script("go.py", *words)
        assert said.returncode == 1 and "There is no file called" in said.stdout, said.stdout + said.stderr
        assert "Everything passes" not in said.stdout


def test_the_start_command_is_tried_before_it_is_trusted() -> None:
    assert "go.py --start" in (KIT / "existing-project/SKILL.md").read_text()


def test_looking_points_out_a_release_branch_without_github(old) -> None:
    assert "Maybe people get the app from main" in existing.add.look(old)
    git(old, "branch", "-m", "main", "idea")
    assert "Maybe people get the app" not in existing.add.look(old)


def test_looking_shows_hooks_that_are_not_switched_on(old) -> None:
    assert "git hooks: the normal ones\n" in existing.add.look(old)
    write(old, {".githooks/pre-commit": "#!/bin/sh\n"})
    assert ".githooks/ is there too" in existing.add.look(old)


def test_looking_only_counts_real_tests(old) -> None:
    write(old, {"tests/helpers.py": "", "tests/conftest.py": "", "tests/data/trips.json": "{}", "tests/data/test_trips.json": "{}", "e2e/first.js": "", "web/a.test.ts": "", "web/tests/setup.ts": ""})
    git(old, "add", "-A")
    assert "\nTests: 4, like e2e/first.js, tests/test_days.py, tests/test_trips.py, web/a.test.ts\n" in existing.add.look(old)


def test_looking_names_private_folders_and_does_not_open_them(old, monkeypatch) -> None:
    write(old, {".env": "KEY=1\n", ".env.example": "KEY=\n", "journal/test_day.py": "secret", "journal/één dag.md": "secret", "data/Therapy/one.md": "secret", "app/journal.py": "x = 1\n", "node_modules/a/private/b.js": ""})
    (old / ".gitignore").write_text(".env\nnode_modules\n")
    git(old, "add", "-A")
    git(old, "commit", "-qm", "More")
    opened, read = [], Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda self, *more, **named: opened.append(self) or read(self, *more, **named))
    said = existing.add.look(old)
    assert "\nLooks private. Don't read these without asking: .env, data/Therapy/, journal/\n" in said
    assert "test_day.py" not in said
    assert not [name for name in opened if {"journal", "Therapy", ".env"} & set(name.parts)]


@pytest.mark.parametrize(("many", "ini", "hint"), [(150, "", True), (3, "", False), (150, "[pytest]\naddopts = -n auto\n", False)])
def test_a_large_suite_that_runs_one_by_one_gets_a_hint(old, many, ini, hint) -> None:
    write(old, {"pytest.ini": ini or "[pytest]\n", **{f"tests/test_{number}.py": "def test_a(): pass\n" for number in range(many)}})
    git(old, "add", "-A")
    assert ("pytest-xdist can run them at the same time" in existing.add.look(old)) is hint


def test_a_release_branch_that_is_only_on_github_names_the_command(old) -> None:
    git(old, "update-ref", "refs/remotes/origin/main", "main")
    git(old, "branch", "-D", "main")
    with pytest.raises(existing.add.Stopped, match="git branch main origin/main"):
        existing.add.add(old, ANSWERS)
    git(old, "branch", "main", "origin/main")
    assert existing.add.wrong_with(old, ANSWERS) == []


SCREEN = """import atexit
import os
import sys
import time
from pathlib import Path

from PyQt6.QtWidgets import QLabel

ROOT = Path(sys.path[1])
MINE = ROOT / f"here-{os.getpid()}"
MINE.touch()
atexit.register(MINE.unlink)
(ROOT / f"home-{os.getpid()}").write_text(str(Path.home()))
UNTIL = time.monotonic() + WAIT
while len(list(ROOT.glob("here-*"))) < 2 and time.monotonic() < UNTIL:
    time.sleep(0.01)
print(f"together: {len(list(ROOT.glob('here-*')))}", file=sys.stderr)


def window() -> QLabel:
    return QLabel("Hello")


SCREENS = {"main": window}
"""


@pytest.mark.parametrize(("pictures", "together"), [(False, True), (True, False)])
def test_two_builders_can_measure_at_the_same_time(project, tmp_path, monkeypatch, pictures, together) -> None:
    """One lock for the whole computer made five builders wait for each other. Pictures keep one home, or they look changed."""
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    file = project.folder / "checks/python/look.py"
    file.write_text(file.read_text().replace("os.cpu_count()", "4"))
    (project.folder / "tests/screens").mkdir()
    (project.folder / "tests/screens/main.py").write_text(SCREEN.replace("WAIT", "1" if pictures else "20"))
    command = [sys.executable, str(file), "--root", str(project.folder), *(["--pictures", str(tmp_path)] if pictures else [])]
    both = [existing.subprocess.Popen(command, stderr=existing.subprocess.PIPE, stdout=existing.subprocess.PIPE, text=True) for _ in range(2)]
    said = [one.communicate(timeout=60)[1] for one in both]
    assert [one.returncode for one in both] == [0, 0], said
    assert all("together: 2" in one for one in said) is together, said
    homes = {one.read_text() for one in project.folder.glob("home-*")}
    assert len(homes) == (2 if together else 1)


def test_an_undo_goes_back_right_away(slow) -> None:
    """In a large project "undo that" started 58 minutes of tests, to get back what was there an hour before."""
    before = (slow / "app/trips.py").read_text()
    ready(slow, "one", GOOD)
    assert "Merged" in merge(slow, "one")
    hook(slow, "on_prompt", prompt="undo that")
    ran = whole_runs(slow)
    said = run(slow, "python3", ".0slop/checks/merge.py", "--undo").stdout
    assert "is out again" in said, said
    assert (slow / "app/trips.py").read_text() == before and whole_runs(slow) == ran


def test_an_undo_with_newer_work_on_top_is_tested(slow) -> None:
    ready(slow, "one", GOOD)
    assert "Merged" in merge(slow, "one")
    write(slow, {"tests/test_uses.py": "from app.trips import average\n\n\ndef test_uses():\n    assert average([2]) == 2\n"})
    git(slow, "add", "-A")
    git(slow, "commit", "-qm", "By hand")
    hook(slow, "on_prompt", prompt="undo that")
    said = run(slow, "python3", ".0slop/checks/merge.py", "--undo").stdout
    assert "NOT DONE" in said and "test_uses" in said, said


def test_one_agent_never_makes_everybody_wait_for_all_tests(slow) -> None:
    """A builder ran all of them in the middle of the work, and every other job stood still for 34 minutes."""
    copy, go = job(slow, "one", GOOD), str(slow / ".0slop/checks/go.py")
    said = run(copy, "python3", go, "--test")
    assert said.returncode == 1 and "NOTHING WAS TESTED" in said.stdout
    assert whole_runs(slow) == 0
    assert run(copy, "python3", go, "--test", "tests/test_far.py").returncode == 0
    run(slow, "python3", go, "--test")
    assert whole_runs(slow) == 1


def test_a_merge_that_no_test_is_about_finds_the_projects_own_way_to_test(slow, tmp_path) -> None:
    """Only the version changed, so all tests had to run. The script that runs them is in .0slop, and the merge didn't see it."""
    write(slow, {".0slop/all_tests.py": "import pathlib, subprocess, sys\nsys.exit(subprocess.run(sys.argv[1], shell=True).returncode)\n"})
    every = json.loads((slow / ".0slop/project.json").read_text())["tests"]["all"]
    change(slow, "project.json", tests={**ANSWERS["tests"], "all": f"python3 .0slop/all_tests.py {json.dumps(every).replace('$', chr(92) + '$')}"})
    ready(slow, "one", {"VERSION": "2\n"})
    said = merge(slow, "one")
    assert "Merged job/one" in said, said
    assert whole_runs(slow) >= 1
    assert (slow / ".0slop/all_tests.py").is_file() and (slow / ".0slop/checks/merge.py").is_file()
