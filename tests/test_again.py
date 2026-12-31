"""A busy computer: what fails by chance isn't an old mistake, and doesn't stop a merge. And a commit counts for the folder it is in."""

import json

import pytest
from test_existing import GOOD, QA, STYLE, added, git, hook, job, look, old, proven, run, write  # noqa: F401

ONCE = "from pathlib import Path\n\n\ndef test_once():\n    ran = Path({ran!r})\n    before = ran.exists()\n    ran.touch()\n    assert before\n"
PROVE = ("python3", ".0slop/checks/theirs.py", "--prove")


def test_what_fails_by_chance_is_not_noted_as_an_old_failure(old, monkeypatch, tmp_path) -> None:  # noqa: F811
    write(old, {"tests/test_once.py": ONCE.format(ran=str(tmp_path / "ran")), "tests/test_days.py": "def test_days():\n    assert True\n"})
    git(old, "add", "-A")
    git(old, "commit", "-qm", "Fails once")
    folder = added.__wrapped__(old, monkeypatch)
    said = run(folder, *PROVE).stdout
    assert "\nPROVEN" in said, said
    assert json.loads((folder / ".0slop/known.json").read_text())["tests"] == []


def test_an_old_failure_that_fails_alone_too_is_noted_with_why(proven) -> None:  # noqa: F811
    assert json.loads((proven / ".0slop/known.json").read_text())["tests"] == ["tests/test_days.py::test_broken_since_long"]
    assert "assert 1 == 2" in (proven / ".git/0slop/failed-before.txt").read_text()


def test_chance_does_not_stop_a_merge(proven, tmp_path) -> None:  # noqa: F811
    copy = job(proven, "one", {**GOOD, "tests/test_once.py": ONCE.format(ran=str(tmp_path / "ran"))})
    (tmp_path / "ran").touch()
    look(proven, copy, "qa", QA)
    look(proven, copy, "style", STYLE)
    (tmp_path / "ran").unlink()
    done = run(proven, "python3", ".0slop/checks/merge.py", "job/one", "Show the average").stdout
    assert done.startswith("Merged"), done


@pytest.mark.parametrize(("command", "stopped"), [
    ("git -C {copy} commit -m x", False),
    ("cd {copy} && git commit -m x", False),
    ("git -C {main} commit -m x", True),
    ("cd {copy}; cd {main} && git commit -m x", True),
    ("git commit -m x", True),
    ("git -c user.name=x commit -m x", True),
    ("GIT_EDITOR=true git commit -m x", True),
    ("sh -c 'git commit -m x'", True),
    ("git -C {main}/nowhere commit -m x", True),
    ("git log --grep commit", False),
    ("git log --oneline -- merge", False),
    ("git status && git push", True),
])
def test_a_commit_counts_for_the_folder_it_is_in(proven, command, stopped) -> None:  # noqa: F811
    copy = job(proven, "one", GOOD)
    asked = command.format(copy=f'"{copy}"', main=f'"{proven}"')
    said = hook(proven, "protect_checks", tool_name="Bash", tool_input={"command": asked}).stderr
    assert ("You are on daily" in said) == stopped, said
