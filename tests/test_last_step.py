"""Claude Code stops an agent after ten silent minutes. So its last step never runs slow tests, it reads what they said."""

import subprocess
import time
from pathlib import Path

import pytest
from test_existing import ANSWERS, GOOD, PYTEST, QA, added, git, job, look, old, proven, run, write  # noqa: F401
from test_slow_tests import change, merge, whole_runs

GO = ("python3", ".0slop/checks/go.py", "--finish")
ASKED = "go.py --finish"
BUG = {"tests/test_bug.py": "from app.trips import average\n\n\ndef test_empty():\n    assert average([]) == 0\n"}


@pytest.fixture
def slow(proven, tmp_path):  # noqa: F811
    """All tests took five minutes. Each time that any of them run is counted."""
    change(proven, "known.json", seconds=300)
    count = f'echo x >> "{tmp_path}/runs"; '
    change(proven, "project.json", tests={**ANSWERS["tests"], "all": count + PYTEST, "some": count + PYTEST + " {files}"})
    return proven


def finish(folder, copy) -> subprocess.CompletedProcess:
    return run(copy, "python3", str(folder / GO[1]), GO[2])


def test_a_builder_tests_first_and_the_last_step_runs_nothing(slow) -> None:
    copy = job(slow, "one", GOOD)
    said = look(slow, copy, "dev", "Done")
    assert said.returncode == 2 and ASKED in said.stderr and "try 1" not in said.stderr
    assert whole_runs(slow) == 0
    ran = run(copy, *GO)
    assert ran.returncode == 0 and "Now end" in ran.stdout, ran.stdout + ran.stderr
    tested = whole_runs(slow)
    assert tested == 4   # The tests about it once, and the new one three more times.
    said = look(slow, copy, "dev", "Done")
    assert said.returncode == 0, said.stderr
    assert whole_runs(slow) == tested


def test_a_tester_keeps_its_result_and_the_merge_uses_it(slow) -> None:
    change(slow, "known.json", seconds=900)
    copy = job(slow, "one", GOOD)
    finish(slow, copy)
    tested = whole_runs(slow)
    assert look(slow, copy, "qa", QA).returncode == 0
    assert whole_runs(slow) == tested
    look(slow, copy, "style", "## Result\nFits\n## Compared with\n- `app/trips.py`: names\n- `app/days.py`: size\n## What stands out\nNone\n")
    assert "Merged job/one" in merge(slow, "one")
    assert whole_runs(slow) == tested


def test_a_bug_that_a_tester_shows_is_not_tested_again_either(slow) -> None:
    copy = job(slow, "one", {**GOOD, **BUG})
    ran = finish(slow, copy)
    assert ran.returncode == 1 and "SOMETHING FAILS" in ran.stdout
    tested = whole_runs(slow)
    assert "You wrote Ready, but this fails" in look(slow, copy, "qa", QA).stderr
    found = QA.replace("Ready", "Not ready").replace("## Bugs\nNone", "## Bugs\n- Crash. Should: zero. Steps: 1. Test: tests/test_bug.py::test_empty")
    said = look(slow, copy, "qa", found)
    assert said.returncode == 0, said.stderr
    assert whole_runs(slow) == tested


def test_something_new_after_the_tests_is_tested_first(slow) -> None:
    copy = job(slow, "one", GOOD)
    finish(slow, copy)
    write(copy, {"app/trips.py": GOOD["app/trips.py"] + "\n\nMORE = 1\n"})
    assert ASKED in look(slow, copy, "dev", "Done").stderr


def test_who_runs_it_twice_waits_and_gets_the_same_answer(slow) -> None:
    for name, files, code in (("good", GOOD, 0), ("bad", {**GOOD, **BUG}, 1)):
        copy, before = job(slow, name, files), whole_runs(slow)
        both = [subprocess.Popen(["python3", str(slow / GO[1]), GO[2]], cwd=copy, stdout=subprocess.PIPE, text=True) for _ in range(2)]
        assert [one.communicate() and one.returncode for one in both] == [code, code]
        assert whole_runs(slow) - before == (4 if name == "good" else 2)   # What fails runs once more, alone.


def test_it_never_asks_forever(slow) -> None:
    copy = job(slow, "one", GOOD)
    said = [look(slow, copy, "dev", "Done") for _ in range(4)]
    assert [one.returncode for one in said] == [2, 2, 2, 0]
    assert "NOT TESTED" in said[3].stdout
    assert whole_runs(slow) == 0   # Never here, or Claude Code stops it halfway.


def test_who_ends_while_the_tests_run_waits_for_them(slow) -> None:
    """A builder started them in the background and ended."""
    tests = ANSWERS["tests"]
    change(slow, "project.json", tests={**tests, "some": "sleep 4; " + tests["some"]})
    copy = job(slow, "one", GOOD)
    running = subprocess.Popen(["python3", str(slow / GO[1]), GO[2]], cwd=copy, stdout=subprocess.PIPE, text=True)
    lock = Path(git(copy, "rev-parse", "--absolute-git-dir")) / "judging.lock"
    while not lock.exists():
        time.sleep(0.05)
    said = look(slow, copy, "dev", "Done")
    assert said.returncode == 0, said.stderr
    assert "Now end" in running.communicate()[0]


def test_quick_tests_still_run_in_the_last_step(slow) -> None:
    change(slow, "known.json", seconds=5)
    assert look(slow, job(slow, "one", GOOD), "dev", "Done").returncode == 0
    assert whole_runs(slow) == 4


def test_an_agent_that_changed_nothing_can_end(slow) -> None:
    copy = slow / ".claude/worktrees/none"
    git(slow, "worktree", "add", "-q", "-b", "job/none", str(copy))
    assert look(slow, copy, "dev", "Nothing to do").returncode == 0
