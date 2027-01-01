"""/find-slop makes a list that is true, and /fix-slop sees from the merges what is fixed."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from test_existing import ANSWERS, KIT, OLD, git, run, write

LIST = """## Can hurt
1. Two trips on one day count as one
   Proof: `src/app/days.py:2`
   Files: src/app/days.py, tests/test_days.py
   Takes: about 1% of a week
2. A trip without a price makes the total wrong
   Proof: `src/app/trips.py`
   Files: src/app/trips.py
   Takes: about 0.5 to 1% of a week
## Gets in the way
3. "Print" does nothing
   Proof: `src/app/trips.py:1`, and running `print it` says nothing
   Files: src/app/print.py
   Takes: about 0.5% of a week
## Can stay
4. One file is long
   Proof: `src/app/trips.py`
   Files: src/app/trips.py
"""
CODE = {"src/app/days.py": "def days(trip: list) -> int:\n    return len(trip)\n", "src/app/trips.py": "def total(prices: list) -> int:\n    return sum(prices)\n"}
FIX = {"src/app/fix.py": "FIXED = 1\n", "tests/test_fix.py": "from pathlib import Path\n\n\ndef test_fix() -> None:\n    assert Path('src/app/fix.py').exists()\n"}


@pytest.fixture
def slop(project, tmp_path):
    write(project.folder, CODE)
    project.git("add", "-A")
    project.git("commit", "-qm", "Code")

    def save(text: str = LIST) -> str:
        (tmp_path / "list.md").write_text(text)
        return project.script("slop.py", "--save", str(tmp_path / "list.md")).stdout

    project.save = save
    return project


def test_a_good_list_is_kept_outside_of_git(slop) -> None:
    said = slop.save()
    assert "Kept, 4 in all: 2 under Can hurt, 1 under Gets in the way, 1 under Can stay" in said
    assert "about 2 to 2.5% of a week" in said
    assert "exactly these lines" in said and '## Gets in the way\n3. "Print" does nothing\n' in said
    assert slop.git("status", "--porcelain") == ""
    assert "0 of 4 are fixed" in slop.script("slop.py").stdout


@pytest.mark.parametrize(("old", "new", "told"), [
    ("`src/app/days.py:2`", "`src/app/days.py:900`", "has no line 900"),
    ("`src/app/days.py:2`", "`src/app/made_up.py`", "There is no src/app/made_up.py"),
    ("`src/app/days.py:2`", "I am sure", "names no file"),
    ("   Files: src/app/print.py\n", "", '3 has no line "Files: ..."'),
    ("   Takes: about 1% of a week\n", "", '1 has no line like "Takes: about 0.5% of a week"'),
    ("4. One", "5. One", "1, 2, 3"),
    ("## Can stay", "## Ugly", 'no part called "Ugly"'),
    ("`src/app/days.py:2`", "`src/app/days.py:1-900`", "has no line 900"),
    ("`src/app/days.py:2`", "`src/app/days.py:1-2`", ""),
    ("## Gets in the way", "## Can stay", ""),
    (LIST, "All is well\n", "Nothing is on it"),
])
def test_a_list_that_is_not_right_is_not_kept(slop, old, new, told) -> None:
    said = slop.save(LIST.replace(old, new, 1))
    assert (said.startswith("NOT DONE.") and told in said) if told else said.startswith("Kept")
    assert (slop.folder / ".git/0slop/slop.json").exists() == (not told)


def test_the_worst_comes_first(slop) -> None:
    assert "The worst comes first" in slop.save(LIST.replace("## Can hurt", "## X").replace("## Can stay", "## Can hurt").replace("## X", "## Can stay"))


def test_someone_who_pays_per_token_gets_dollars(slop, claude_plan) -> None:
    claude_plan.write_text(json.dumps({"seen": "tokens", "looked": 9e9, "feature": 5}))
    assert 'like "Takes: about $2"' in slop.save()
    assert "takes about $6." in slop.save(re.sub(r"about [\d.]+( to 1)?% of a week", "about $2", LIST))


def test_without_a_list_fixing_does_not_start(slop) -> None:
    asked = slop.script("slop.py", "--start")
    assert asked.returncode == 1 and "/find-slop first" in asked.stdout


def test_what_works_only_changes_when_its_number_is_named(slop) -> None:
    slop.save()
    everything = slop.script("slop.py", "--start").stdout
    assert "Bug: Two trips on one day count as one\n  Branch: job/slop1-1-<short-name>" in everything
    assert "One file is long" not in everything
    named = slop.script("slop.py", "--start", "4").stdout
    assert "Bug: One file is long" in named and "Two trips" not in named
    assert "has no 9" in slop.script("slop.py", "--start", "9").stdout


def merged(project, name: str) -> None:
    project.branch(name.replace("/", "-"), FIX)
    project.git("branch", "-m", name.replace("/", "-"), name)
    tester, _ = project.looks(name, "qa")
    said = project.merge(tester)
    assert said.returncode == 0, said.stdout + said.stderr


def test_a_merge_marks_the_numbers_and_an_undo_opens_them_again(slop) -> None:
    slop.save()
    merged(slop, "job/slop1-1-3-print")
    now = slop.script("slop.py").stdout
    assert "2 of 4 are fixed" in now
    assert re.search(r'1\. Two trips .+ FIXED with "Add qa/job-slop1-1-3-print"', now) and re.search(r"3\. .+ FIXED", now)
    left = slop.script("slop.py", "--start").stdout
    assert "A trip without a price" in left and "Two trips" not in left
    slop.says("undo that")
    assert slop.script("merge.py", "--undo").returncode == 0
    assert "0 of 4 are fixed" in slop.script("slop.py").stdout
    assert "Two trips" in slop.script("slop.py", "--start").stdout


def test_a_job_from_the_list_before_does_not_count_for_the_new_one(slop) -> None:
    slop.save()
    slop.save()
    merged(slop, "job/slop1-1-days")
    assert "0 of 4 are fixed" in slop.script("slop.py").stdout


def test_what_is_left_alone_says_why_until_its_number_is_named(slop) -> None:
    slop.save()
    slop.script("slop.py", "--leave", "2", "It is meant like this")
    assert "2. A trip without a price makes the total wrong LEFT ALONE: It is meant like this" in slop.script("slop.py").stdout
    assert "A trip without" not in slop.script("slop.py", "--start").stdout
    assert "A trip without" in slop.script("slop.py", "--look").stdout
    assert "Bug: A trip without" in slop.script("slop.py", "--start", "2").stdout


def test_a_helper_can_not_change_the_list(slop) -> None:
    said = slop.hook("protect_checks", tool_name="Bash", tool_input={"command": "python3 checks/slop.py --leave 1 no"}, agent_id="a1")
    assert "Only the main chat" in said.stderr


# ---------- a project that was there before

SLOPPY = {
    **OLD,
    "app/load.py": "def load(name):\n    try:\n        return open(name).read()\n    except Exception:\n        pass\n",
    "docs/chats/monday.py": "def talk():\n    try:\n        return 1\n    except Exception:\n        pass\n",
    "app/long.py": "NUMBER = 1\n" * 900,
}


@pytest.fixture
def sloppy(tmp_path) -> Path:
    folder = (tmp_path / "old trips").resolve()
    write(folder, SLOPPY)
    git(folder, "init", "-q", "-b", "main")
    git(folder, "add", "-A")
    git(folder, "commit", "-qm", "Start")
    git(folder, "switch", "-qc", "daily")
    (tmp_path / "answers.json").write_text(json.dumps(ANSWERS))
    added = run(folder, sys.executable, str(KIT / "existing-project/add.py"), str(folder), str(tmp_path / "answers.json"))
    assert added.returncode == 0, added.stdout + added.stderr
    return folder


def in_old(folder: Path, *words: str) -> subprocess.CompletedProcess:
    return run(folder, sys.executable, ".0slop/checks/slop.py", *words)


def test_it_looks_at_all_old_code_and_changes_nothing(sloppy) -> None:
    assert run(sloppy, sys.executable, ".0slop/checks/theirs.py", "--prove").returncode == 0
    before = git(sloppy, "status", "--porcelain", "--ignored")
    said = in_old(sloppy, "--look")
    assert said.returncode == 0, said.stderr
    assert "app/load.py:4" in said.stdout and "NOT LOOKED AT" not in said.stdout
    assert "test_broken_since_long" in said.stdout
    assert "app/long.py: 900 lines" in said.stdout
    assert "app/lonely.py" in said.stdout
    assert "monday" not in said.stdout
    assert git(sloppy, "status", "--porcelain", "--ignored") == before


def test_it_finds_its_tools_with_any_python_and_says_when_they_are_missing(sloppy, tmp_path) -> None:
    other = tmp_path / "elsewhere/python3"
    other.parent.mkdir()
    other.write_text(f'#!/bin/sh\nexec "{Path(sys.executable).resolve()}" "$@"\n')
    other.chmod(0o755)
    said = run(sloppy, str(other), ".0slop/checks/slop.py", "--look").stdout
    assert "app/load.py:4" in said and "NOT LOOKED AT" not in said
    (sloppy / ".0slop/.venv").rename(tmp_path / "gone")
    said = run(sloppy, str(other), ".0slop/checks/slop.py", "--look").stdout
    assert re.search(r"NOT LOOKED AT: the \d+ files that end in .py", said)


def test_it_starts_itself_again_only_once(sloppy, tmp_path) -> None:
    """The .venv here is a link, so Python says that it is somewhere else. That once started one program after the other without an end."""
    starts, real = tmp_path / "starts", tmp_path / "elsewhere/bin/python"
    (sloppy / ".0slop/.venv").rename(tmp_path / "gone")
    real.parent.mkdir(parents=True)
    (sloppy / ".0slop/.venv").symlink_to(tmp_path / "elsewhere")
    # Counts, and refuses long before it could slow down a computer.
    real.write_text(f'#!/bin/sh\necho x >> "{starts}"\n[ "$(wc -l < "{starts}")" -lt 5 ] || exit 1\nexec "{Path(sys.executable).resolve()}" "$@"\n')
    real.chmod(0o755)
    run(sloppy, sys.executable, ".0slop/checks/slop.py", "--look")
    assert starts.read_text().count("x") == 1


def test_a_private_place_is_no_proof(sloppy, tmp_path) -> None:
    text = "## Can hurt\n1. It talks\n   Proof: `docs/chats/monday.py:1`\n   Files: app/load.py\n   Takes: about 1% of a week\n"
    (tmp_path / "list.md").write_text(text)
    assert "is private" in in_old(sloppy, "--save", str(tmp_path / "list.md")).stdout


def test_at_the_end_all_tests_run_when_the_merges_only_ran_some(sloppy, tmp_path) -> None:
    assert run(sloppy, sys.executable, ".0slop/checks/theirs.py", "--prove").returncode == 0
    (tmp_path / "list.md").write_text("## Can hurt\n1. It breaks\n   Proof: `app/days.py:1`\n   Files: app/days.py\n   Takes: about 1% of a week\n")
    assert "Kept" in in_old(sloppy, "--save", str(tmp_path / "list.md")).stdout
    noted = sloppy / ".0slop/known.json"
    noted.write_text(json.dumps({**json.loads(noted.read_text()), "seconds": 4000}))
    write(sloppy, {"app/days.py": "def days(trip):\n    return 7\n"})
    git(sloppy, "commit", "-qam", "Days\n\nJob: qa/slop1-1-days")
    broken = in_old(sloppy, "--finish")
    assert broken.returncode == 1 and "something that fails" in broken.stdout, broken.stdout + broken.stderr
    write(sloppy, {"app/days.py": OLD["app/days.py"] + "\n"})
    git(sloppy, "commit", "-qam", "Days again")
    # Fails when all tests run, and not the second time.
    once = tmp_path / "once"
    write(sloppy, {"tests/test_once.py": f"from pathlib import Path\n\n\ndef test_once():\n    ran = Path({str(once)!r})\n    before = ran.exists()\n    ran.touch()\n    assert before\n"})
    git(sloppy, "add", "-A")
    git(sloppy, "commit", "-qm", "A test that fails once")
    good = in_old(sloppy, "--finish")
    assert "passed when they ran again alone: tests/test_once.py::test_once" in good.stdout
    assert good.returncode == 0 and "1 of 1 are fixed" in good.stdout, good.stdout + good.stderr


def test_the_commands_name_only_what_exists() -> None:
    for name in ("find-slop", "fix-slop", "clean-code"):
        text = (KIT / name / "SKILL.md").read_text()
        for script, option in re.findall(r"<scripts>/(\w+)\.py(?: --code)?(?: (--\w+))?", text):
            assert option in (KIT / f"project/checks/{script}.py").read_text(), f"{name} says {script}.py {option}"
        for place in re.findall(r"\$\{CLAUDE_SKILL_DIR\}/(\S+?\.md)", text):
            assert (KIT / name / place).resolve().exists()


# ---------- /clean-code

COPIED = "".join(f"    step_{number} = value + {number}\n" for number in range(10))
WORDY = {
    "app/wordy.py": "def full(names):\n    if len(names) > 3:\n        return True\n    else:\n        return False\n",
    "app/one.py": f"def one(value):\n{COPIED}    return step_9\n",
    "app/two.py": f"def two(value):\n    print(value)\n{COPIED}    return step_9\n",
}
CLEAN = """## Sloppy code
1. Asking if it is full takes 4 lines, and 1 does the same
   Proof: `app/wordy.py:2-5`
   Files: app/wordy.py
   Takes: about 0.3% of a week
"""


def test_clean_code_sees_what_is_too_long_and_what_is_copied(sloppy) -> None:
    write(sloppy, WORDY)
    git(sloppy, "add", "-A")
    git(sloppy, "commit", "-qm", "Wordy")
    said = in_old(sloppy, "--code", "--look")
    assert said.returncode == 0, said.stderr
    assert "app/wordy.py: " in said.stdout and "(line 2)" in said.stdout
    assert "app/one.py:2 and app/two.py:3, about 8 lines" in said.stdout
    assert "NOT LOOKED AT" not in said.stdout and "monday" not in said.stdout


def test_clean_code_keeps_a_list_of_its_own(sloppy, tmp_path) -> None:
    assert run(sloppy, sys.executable, ".0slop/checks/theirs.py", "--prove").returncode == 0
    write(sloppy, WORDY)
    git(sloppy, "add", "-A")
    git(sloppy, "commit", "-qm", "Wordy")
    assert "/clean-code first" in in_old(sloppy, "--code", "--start").stdout
    (tmp_path / "list.md").write_text(CLEAN)
    said = in_old(sloppy, "--code", "--save", str(tmp_path / "list.md")).stdout
    assert "Kept, 1 in all: 1 under Sloppy code" in said, said
    assert "/find-slop first" in in_old(sloppy, "--start").stdout
    assert "Small change: Asking if it is full takes 4 lines, and 1 does the same\n  Branch: job/clean1-1-<short-name>" in in_old(sloppy, "--code", "--start").stdout
    git(sloppy, "commit", "-q", "--allow-empty", "-m", "Bug\n\nJob: qa/slop1-1-bug")
    assert "0 of 1 are fixed" in in_old(sloppy, "--code").stdout
    git(sloppy, "commit", "-q", "--allow-empty", "-m", "Shorter\n\nJob: qa/clean1-1-full")
    assert "1 of 1 are fixed" in in_old(sloppy, "--code").stdout
