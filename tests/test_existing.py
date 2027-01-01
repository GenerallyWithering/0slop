import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "existing-project"))
import add  # noqa: E402

OLD = {
    "AGENTS.md": "Never change tools/frozen.py.\n",
    "tools/frozen.py": "NUMBER = 3\n",
    "app/trips.py": "import time\n\n\ndef total(prices):\n    time.sleep(0)\n    return sum(prices)\n",
    "app/days.py": "def days(trip):\n    return len(trip)\n",
    "app/lonely.py": "def alone():\n    return 1\n",
    "tests/test_trips.py": "from app.trips import total\n\n\ndef test_total():\n    assert total([1, 2]) == 3\n",
    "tests/test_days.py": "from app.days import days\n\n\ndef test_days():\n    assert days([1]) == 1\n\n\ndef test_broken_since_long():\n    assert days([1]) == 2\n",
    ".gitignore": "__pycache__/\n.venv\n",
}
PYTEST = f'"{sys.executable}" -m pytest -q -p no:cacheprovider'
ANSWERS = {
    "branch": "daily", "release": "main", "release_with": "", "send": False, "message_end": "[skip ci]", "guarded": ["AGENTS.md", "tools/frozen.py"], "private": ["docs/chats/"], "link": [], "install": "", "packages": [],
    "env": {"TRIPS_HOME": "{home}/trips"}, "start_env": {"FAKE": "made up"}, "start": "echo $FAKE saved in $TRIPS_HOME", "checks": [],
    "tests": {"where": ["tests/"], "all": PYTEST, "some": PYTEST + " {files}"},
}
CARD = "# Job\n\n## Job\n{job}\n\n## Done when\nx\n\n## Next step\nNone\n\n## Features\nNone\n\n## Decisions\n- Trips are added up in one place\n\n## Copied from\n- `app/days.py`: the names\n"
PLAN = "# Trips\n\n## 1. Average\nAbout 1% of a week.\n\n- [ ] You see the average price\n"
QA = "## Result\nReady\n## Bugs\nNone\n## Can wait\nNone\n## Tried and worked\n- it\n## Could not test\nNone\n"
STYLE = "## Result\nFits\n## Compared with\n- `app/trips.py`: names\n- `app/days.py`: size\n## What stands out\nNone\n"


def run(folder: Path, *command: str) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=folder, capture_output=True, text=True)


def git(folder: Path, *command: str) -> str:
    done = run(folder, "git", *command)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def write(folder: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)


def everything(folder: Path) -> dict[str, bytes]:
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file() and ".git/" not in path.as_posix() and "__pycache__" not in path.as_posix()}


@pytest.fixture
def old(tmp_path) -> Path:
    """Somebody's project with a space in its name, on the branch where work goes."""
    folder = (tmp_path / "project x").resolve()
    write(folder, OLD)
    git(folder, "init", "-q", "-b", "main")
    git(folder, "add", "-A")
    git(folder, "commit", "-qm", "Start")
    git(folder, "switch", "-q", "-c", "daily")
    return folder


@pytest.fixture
def added(old, monkeypatch) -> Path:
    def tools(folder: Path) -> None:
        if not (folder / ".0slop/.venv").exists():
            (folder / ".0slop/.venv").symlink_to(Path(sys.prefix))

    monkeypatch.setattr(add, "install", tools)
    add.add(old, ANSWERS)
    return old


@pytest.fixture
def proven(added) -> Path:
    ran = run(added, "python3", ".0slop/checks/theirs.py", "--prove")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return added


def hook(folder: Path, name: str, where: Path | None = None, **event) -> subprocess.CompletedProcess:
    event = {"cwd": str(where or folder), "session_id": "s1", "hook_event_name": "Test", **event}
    return subprocess.run(["python3", str(folder / f".0slop/.claude/hooks/{name}.py")], input=json.dumps(event), capture_output=True, text=True)


def job(folder: Path, name: str, files: dict[str, str], what: str = "Small change: average") -> Path:
    copy = folder / ".claude/worktrees" / name
    git(folder, "worktree", "add", "-q", "-b", f"job/{name}", str(copy))
    write(copy, {**files, f"0slop-jobs/{name}.md": CARD.format(job=what)})
    git(copy, "add", "-A")
    git(copy, "commit", "-qm", "Work")
    return copy


GOOD = {
    "app/trips.py": OLD["app/trips.py"] + "\n\ndef average(prices):\n    return total(prices) / len(prices)\n",
    "tests/test_average.py": "from app.trips import average\n\n\ndef test_average():\n    assert average([1, 3]) == 2\n",
}


def look(folder: Path, copy: Path, who: str, report: str) -> subprocess.CompletedProcess:
    return hook(folder, "at_finish", copy, agent_id=who, agent_type=who, last_assistant_message=report)


def test_adding_it_changes_nothing_and_taking_it_out_leaves_nothing(old, monkeypatch) -> None:
    monkeypatch.setattr(add, "install", lambda folder: None)
    write(old, {".claude/settings.local.json": '{"permissions": {"allow": ["Bash(ls)"]}}', "CLAUDE.local.md": "Mine.\n"})
    (old / ".git/info/exclude").write_text("CLAUDE.local.md\n.claude/settings.local.json\n")
    before, ignored, refs = everything(old), (old / ".git/info/exclude").read_text(), git(old, "for-each-ref")
    add.add(old, ANSWERS)
    assert git(old, "status", "--porcelain") == ""
    assert "Bash(ls)" in (old / ".claude/settings.local.json").read_text()
    assert (old / "CLAUDE.local.md").read_text() == "Mine.\n\n@.0slop/CLAUDE.md\n"
    add.remove(old)
    assert everything(old) == before
    assert (old / ".git/info/exclude").read_text() == ignored
    assert git(old, "for-each-ref") == refs
    assert not (old / ".git/0slop").exists()
    assert not (old / ".claude/agents").exists()


def test_a_setup_that_fails_puts_everything_back(old, monkeypatch) -> None:
    before = everything(old)

    def fails(folder: Path) -> None:
        raise add.Stopped("no internet")

    monkeypatch.setattr(add, "install", fails)
    with pytest.raises(add.Stopped, match="no internet"):
        add.add(old, ANSWERS)
    assert everything(old) == before


@pytest.mark.parametrize(("change", "words"), [
    ({"branch": "main"}, "has to be on the working branch"),
    ({"release": "daily"}, "People download the working branch"),
    ({"link": ["app"]}, "it has files that git keeps"),
    ({"tests": {"where": ["tests/"], "all": "x", "some": "x"}}, "needs {files}"),
    ({"checks": "ruff"}, "no 'checks'"),
])
def test_wrong_answers_are_named(old, change, words) -> None:
    with pytest.raises(add.Stopped, match=re.escape(words)):
        add.add(old, {**ANSWERS, **change})
    assert not (old / ".0slop").exists()


def test_looking_finds_the_facts(old) -> None:
    (old / "AI_POLICY.md").write_text("Agents may not open a pull request.\n")
    said = add.look(old)
    assert "Rules that are there: AGENTS.md, AI_POLICY.md" in said
    assert ".py 6" in said
    assert "In the way of 0Slop: Nothing" in said


def test_no_path_in_the_instructions_leads_nowhere(added) -> None:
    pages = [added / ".0slop/CLAUDE.md", *(added / ".claude/agents").glob("*.md"), added / ".claude/skills/work/SKILL.md"]
    for page in pages:
        text = page.read_text()
        assert "git diff main" not in text and (page.parent.name != "agents" or "git diff daily..." in text), page
        assert not re.search(r"(?<![\w/.-])(checks|jobs)/", text), page
        for name in re.findall(r"python3 (\S+\.py)", text):
            assert (added / name).exists(), (page, name)


def test_it_knows_what_failed_before(proven) -> None:
    known = json.loads((proven / ".0slop/known.json").read_text())
    assert known["tests"] == ["tests/test_days.py::test_broken_since_long"]
    assert run(proven, "python3", ".0slop/checks/go.py").returncode == 0


def test_tests_that_look_at_another_copy_prove_nothing(added) -> None:
    """Packages that are shared can lead back to the code in the project's own folder. Then a mistake on a branch passes."""
    file = added / ".0slop/project.json"
    answers = json.loads(file.read_text())
    wrong = f'cd "{added}" && {PYTEST}'
    file.write_text(json.dumps({**answers, "tests": {"where": ["tests/"], "all": wrong, "some": wrong + " {files}"}}))
    ran = run(added, "python3", ".0slop/checks/theirs.py", "--prove")
    assert "still pass" in ran.stdout, ran.stdout + ran.stderr
    assert not (added / ".0slop/known.json").exists()
    assert git(added, "status", "--porcelain") == ""


def test_no_plan_starts_before_the_tests_ran_once(added) -> None:
    (added / ".0slop/docs/new-plan.md").write_text(PLAN)
    assert "--prove" in hook(added, "on_prompt", prompt="go").stdout


def test_only_new_lines_follow_the_rules(proven) -> None:
    copy = job(proven, "one", GOOD)
    assert look(proven, copy, "dev", "").returncode == 0, look(proven, copy, "dev", "").stderr
    write(copy, {"app/trips.py": GOOD["app/trips.py"] + "\n\ndef wait():\n    time.sleep(3)\n"})
    said = look(proven, copy, "dev", "").stderr
    assert said.count("no-timer-fix") == 1
    assert "app/trips.py:14" in said


def test_a_change_without_a_test_is_sent_back(proven) -> None:
    copy = job(proven, "one", {"app/lonely.py": "def alone():\n    return 2\n"})
    assert "app/lonely.py" in look(proven, copy, "dev", "").stderr


def test_a_job_card_names_what_it_copied(proven) -> None:
    copy = job(proven, "one", GOOD)
    card = copy / "0slop-jobs/one.md"
    card.write_text(card.read_text().replace("`app/days.py`", "nothing"))
    git(copy, "commit", "-qam", "Card")
    assert "Copied from" in look(proven, copy, "dev", "").stderr


def test_a_new_failure_stops_the_merge_and_an_old_one_does_not(proven) -> None:
    before = git(proven, "rev-parse", "main")
    copy = job(proven, "one", GOOD)
    script = ("python3", ".0slop/checks/merge.py", "job/one", "Show the average")
    assert "QA hasn't looked" in run(proven, *script).stdout
    assert look(proven, copy, "qa", QA).returncode == 0
    assert "Send style first" in run(proven, *script).stdout
    assert look(proven, copy, "style", STYLE).returncode == 0
    done = run(proven, *script)
    assert "Merged job/one into daily" in done.stdout, done.stdout + done.stderr
    assert git(proven, "log", "-1", "--format=%B").endswith("[skip ci]")
    assert git(proven, "ls-files") == "\n".join(sorted([*OLD, "tests/test_average.py"]))
    assert git(proven, "status", "--porcelain") == ""
    assert git(proven, "rev-parse", "main") == before
    assert "Trips are added up in one place" in (proven / ".0slop/docs/choices.md").read_text()

    breaks = job(proven, "two", {"app/trips.py": GOOD["app/trips.py"].replace("sum(prices)", "0")})
    look(proven, breaks, "style", STYLE)
    hook(proven, "on_prompt", prompt="merge it anyway")
    refused = run(proven, "python3", ".0slop/checks/merge.py", "job/two", "Break it").stdout
    assert "NOT DONE" in refused
    assert "tests/test_trips.py::test_total" in refused

    hook(proven, "on_prompt", prompt="undo that")
    assert "is out again" in run(proven, "python3", ".0slop/checks/merge.py", "--undo").stdout
    assert git(proven, "log", "-1", "--format=%B").endswith("[skip ci]")
    assert (proven / "app/trips.py").read_text() == OLD["app/trips.py"]
    assert "Trips are added up" not in (proven / ".0slop/docs/choices.md").read_text()


def test_only_release_it_changes_what_people_download(proven) -> None:
    write(proven, {"app/new.py": "X = 1\n"})
    git(proven, "add", "-A")
    git(proven, "commit", "-qm", "Something new")
    script = ("python3", ".0slop/checks/merge.py", "--release")
    assert "Only when" in run(proven, *script).stdout
    hook(proven, "on_prompt", prompt="should I release it?")
    assert "Only when" in run(proven, *script).stdout
    hook(proven, "on_prompt", prompt="ok release it")
    assert "- Something new" in run(proven, *script).stdout
    assert git(proven, "rev-parse", "main") == git(proven, "rev-parse", "daily")


def test_a_plan_line_is_ticked_at_the_merge(proven) -> None:
    (proven / ".0slop/docs/new-plan.md").write_text(PLAN)
    assert "This is the plan now" in hook(proven, "on_prompt", prompt="go").stdout
    copy = job(proven, "one", GOOD, "Feature: Average")
    report = QA + "## Plan\n- [x] You see the average price Test: tests/test_average.py::test_average\n"
    assert look(proven, copy, "qa", report).returncode == 0
    look(proven, copy, "style", STYLE)
    look(proven, copy, "wander", QA)
    done = run(proven, "python3", ".0slop/checks/merge.py", "job/one", "Show the average").stdout
    assert "Average is finished" in done, done
    assert "- [x] You see the average price" in (proven / ".0slop/docs/plan.md").read_text()


def test_the_style_agent_compares_with_real_files(proven) -> None:
    copy = job(proven, "one", GOOD)
    assert "name at least 2 files" in look(proven, copy, "style", STYLE.replace("app/days.py", "app/made_up.py")).stderr
    bad = STYLE.replace("Fits", "Doesn't fit").replace("stands out\nNone", "stands out\n- `app/trips.py:10`: other names")
    assert look(proven, copy, "style", bad).returncode == 0
    look(proven, copy, "qa", QA)
    assert "doesn't look like the rest" in run(proven, "python3", ".0slop/checks/merge.py", "job/one", "x").stdout


def test_what_the_hooks_protect(proven) -> None:
    copy = job(proven, "one", GOOD)

    def edit(path: Path, **event) -> str:
        return hook(proven, "protect_checks", tool_name="Edit", tool_input={"file_path": str(path)}, **event).stderr

    def bash(command: str, where: Path = copy, **event) -> str:
        return hook(proven, "protect_checks", where, tool_name="Bash", tool_input={"command": command}, **event).stderr

    assert bash("git status") == ""
    assert (copy / ".0slop").is_symlink()
    assert "own rules" in edit(copy / "AGENTS.md", agent_type="dev")
    assert "You are the lead" in edit(proven / "app/trips.py")
    assert "only write tests" in edit(copy / "app/trips.py", agent_type="qa")
    assert "protected" in edit(copy / ".0slop/checks/run.py", agent_type="dev")
    assert edit(copy / "app/trips.py", agent_type="dev") == ""
    assert edit(proven / ".0slop/docs/new-plan.md") == ""
    assert "only changes through" in bash("git push origin main")
    assert "only changes through" in bash("git push origin daily")
    assert "You are on daily" in bash("git commit -m x", proven)


def test_the_app_starts_away_from_the_real_data(proven) -> None:
    said = run(proven, "python3", ".0slop/checks/go.py", "--start").stdout
    assert "0slop-start-" in said.splitlines()[1]
    assert said.splitlines()[1].endswith("/trips")
    assert said.splitlines()[1].startswith("made up")


def test_the_page_needs_proof_and_says_when_it_is_old(proven) -> None:
    page = proven / ".0slop/docs/project.md"
    parts = "\n".join(f"## {name}\n- About it: `app/days.py`" for name in ("What it does", "Folders", "Style", "Start and test", "Its own rules", "Careful"))
    page.write_text(f"# Trips\n{parts}\n- Made up: `app/nothing.py`\n")
    check = ("python3", ".0slop/checks/page.py", "--check")
    assert "app/nothing.py" in run(proven, *check).stdout
    page.write_text(f"# Trips\n{parts}\n- Adds up: `app/trips.py:4`\n")
    assert run(proven, *check).returncode == 0
    (proven / "app/trips.py").write_text("changed\n")
    said = run(proven, "python3", ".0slop/checks/page.py").stdout
    assert "Adds up" in said
    assert "About it" not in said
    assert "Adds up" in hook(proven, "load_context", hook_event_name="SessionStart").stdout


def test_an_update_keeps_answers_and_notes(proven) -> None:
    (proven / ".0slop/docs/choices.md").write_text("# Decisions\n- blue\n")
    (proven / ".0slop/checks/run.py").write_text("old")
    file = proven / ".0slop/project.json"
    file.write_text(json.dumps({name: answer for name, answer in json.loads(file.read_text()).items() if name != "start_env"}))
    assert "empty for now: start_env" in add.update(proven)
    assert json.loads(file.read_text())["tests"] == ANSWERS["tests"]
    assert (proven / ".0slop/docs/choices.md").read_text() == "# Decisions\n- blue\n"
    assert "old" != (proven / ".0slop/checks/run.py").read_text()
    assert (proven / ".git/info/exclude").read_text().count("/.0slop\n") == 1


def test_after_an_update_it_still_comes_out_clean(proven) -> None:
    add.update(proven)
    add.remove(proven)
    left = {name for name in everything(proven) if not name.startswith(".venv")}
    assert left == set(OLD)


def test_unsaved_work_is_never_thrown_away(proven) -> None:
    copy = job(proven, "one", GOOD)
    write(copy, {"app/half.py": "x = 1\n"})
    with pytest.raises(add.Stopped, match="isn't saved"):
        add.remove(proven)
    assert (copy / "app/half.py").exists()


@pytest.mark.parametrize(("shown", "names"), [
    ("FAILED tests/a.py::test_b - assert 1", {"tests/a.py::test_b"}),
    ("  ● Trips › adds one", {"Trips › adds one"}),
    (" × src/a.test.ts > adds 12ms", {"src/a.test.ts > adds"}),
    ("  1) [chromium] › a.spec.ts:3:5 › adds ────", {"[chromium] › a.spec.ts › adds"}),
    ("--- FAIL: TestAdd (0.00s)", {"TestAdd"}),
    ("test trips::add ... FAILED", {"trips::add"}),
    ("not ok 3 - adds", {"adds"}),
    ("\x1b[31mFAIL: test_add (a.T)\x1b[0m", {"test_add (a.T)"}),
    ("all fine, 3 passed", set()),
])
def test_failed_tests_are_found_in_every_language(shown, names, monkeypatch) -> None:
    monkeypatch.syspath_prepend(str(KIT / "project/checks"))
    import theirs
    assert theirs.failures(shown) == names


def test_plain_javascript_follows_the_rules_on_new_lines_only(added) -> None:
    """Without React and TypeScript only a few rules worked, and a misspelled name went through."""
    if not (KIT / "project/checks/web/node_modules").exists():
        pytest.skip("The web tools are not installed. Run npm ci in project/checks/web")
    (added / ".0slop/checks/web/node_modules").symlink_to(KIT / "project/checks/web/node_modules")
    write(added, {"site/old.js": "var shared = 1;\nconsle.log('since long');\n"})
    git(added, "add", "-A")
    git(added, "commit", "-qm", "A site")
    copy = job(added, "one", {
        "site/old.js": "var shared = 1;\nconsle.log('since long');\nreadTrips(shared);\ntry { shared(); } catch (e) {}\n",
        "site/new.js": "function total(prices, rate) {\n  return prices.length * rate * shared;\n}\n",
        "site/tool.cjs": "module.exports = (a) => typeof a === 'strnig';\n",
    })
    said = run(copy, sys.executable, str(added / ".0slop/checks/run.py"), "--root", str(copy)).stdout
    found = set(re.findall(r"^(site/\S+)   (\S+)$", said, re.MULTILINE))
    assert found == {("site/old.js:3", "breaks-when-it-runs"), ("site/old.js:4", "no-ignored-errors"), ("site/tool.cjs:1", "breaks-when-it-runs")}, said


@pytest.fixture
def untestable(added) -> Path:
    """A project without tests, and an app that opens a window that can't be hidden."""
    file = added / ".0slop/project.json"
    file.write_text(json.dumps({**json.loads(file.read_text()), "tests": {}, "start": ""}))
    return added


def test_what_cannot_be_tested_is_said_up_to_the_last_message(untestable) -> None:
    """The merge used to say "Merged" and nothing else, so an untested change sounded finished."""
    proof = run(untestable, "python3", ".0slop/checks/theirs.py", "--prove")
    assert proof.returncode == 0 and "no tests that can run" in proof.stdout and "nobody saw it run" in proof.stdout
    copy = job(untestable, "one", {"app/trips.py": GOOD["app/trips.py"]})
    assert "nothing was tested" in run(copy, "python3", str(untestable / ".0slop/checks/go.py")).stdout
    assert look(untestable, copy, "qa", QA.replace("test\nNone", "test\n- The average on a real phone")).returncode == 0
    look(untestable, copy, "style", STYLE)
    done = run(untestable, "python3", ".0slop/checks/merge.py", "job/one", "Show the average").stdout
    assert "Merged job/one" in done, done
    assert "Tell the person" in done and "- The average on a real phone" in done
    assert "This project has no tests that can run" in done and "nobody saw it run" in done


def test_qa_can_say_not_ready_without_tests(untestable) -> None:
    """It had to write a test that fails, also where no test can run. Then its bug only counted as small."""
    run(untestable, "python3", ".0slop/checks/theirs.py", "--prove")
    copy = job(untestable, "one", {"app/trips.py": GOOD["app/trips.py"]})
    assert look(untestable, copy, "qa", QA.replace("Ready", "Not ready").replace("Bugs\nNone", "Bugs\n- The average is wrong")).returncode == 0
    assert "QA found bugs" in run(untestable, "python3", ".0slop/checks/merge.py", "job/one", "x").stdout


def test_a_project_that_can_be_tested_hears_nothing_extra(proven) -> None:
    copy = job(proven, "one", GOOD)
    look(proven, copy, "qa", QA)
    look(proven, copy, "style", STYLE)
    assert "NOT TESTED" not in run(proven, "python3", ".0slop/checks/merge.py", "job/one", "Show the average").stdout


def test_a_second_test_tool_still_runs_after_an_old_failure(added) -> None:
    """Joined with "&&", an old failure in the first one hid everything that the second one would say."""
    file = added / ".0slop/project.json"
    all_tests = [PYTEST, "test ! -e app/broken.txt || { echo 'not ok 1 - the second one'; false; }"]
    file.write_text(json.dumps({**json.loads(file.read_text()), "tests": {"where": ["tests/"], "all": all_tests, "some": ""}}))
    assert run(added, "python3", ".0slop/checks/theirs.py", "--prove").returncode == 0
    copy = job(added, "one", {"app/broken.txt": "x"})
    said = run(copy, "python3", str(added / ".0slop/checks/go.py"), "--test").stdout
    assert "These fail now, and didn't before:\nthe second one" in said


def test_better_names_for_failed_tests_ask_for_a_new_list(proven) -> None:
    """An old failure with its old name would look like a new one after an update."""
    file = proven / ".0slop/known.json"
    file.write_text(json.dumps({name: what for name, what in json.loads(file.read_text()).items() if name != "names"}))
    (proven / ".0slop/docs/new-plan.md").write_text(PLAN)
    assert "has to be made again" in hook(proven, "on_prompt", prompt="go").stdout


@pytest.mark.parametrize(("lock", "waits"), [("claude agent a1 (pid {alive})", True), ("claude agent a1 (pid {gone})", False), ("by hand", True)])
def test_an_update_only_waits_for_an_agent_that_still_runs(proven, tmp_path, lock, waits) -> None:
    """A crash left its lock behind, and the project could never be updated again."""
    over = subprocess.Popen(["true"])
    over.wait()
    subprocess.run(["git", "worktree", "add", "-q", "-b", "job/a", str(tmp_path / "agent")], cwd=proven, check=True)
    subprocess.run(["git", "worktree", "lock", "--reason", lock.format(alive=os.getpid(), gone=over.pid), str(tmp_path / "agent")], cwd=proven, check=True)
    if waits:
        with pytest.raises(add.Stopped, match="Agents are working"):
            add.update(proven)
    else:
        assert "newest 0Slop" in add.update(proven)


@pytest.mark.parametrize(
    "command",
    ["cat docs/chats/one.md", "grep -rn total .", "grep -rn total", "git grep total", "rg total docs", "git -C . grep total", "cd app && git grep total .. 2>&1", "grep -rn total docs/ | grep -v docs/chats", "head -5 docs/chats/one.md | wc -l"],
)
def test_nobody_reads_a_private_folder(added, command) -> None:
    """A builder searched the whole project, also private chats, and threw those lines away after that."""
    write(added, {"docs/chats/one.md": "x"})
    assert "docs/chats is private" in hook(added, "protect_checks", tool_name="Bash", tool_input={"command": command}).stderr


@pytest.mark.parametrize("command", ["grep -rn total app", "git grep total -- ':!docs/chats'", "grep -rn --exclude-dir=chats total .", "rg total app tests", "git status", "grep -rn 'total|days' app | head -3", "ls | grep total", "grep total app/trips.py", "git log --oneline"])
def test_other_searches_go_on(added, command) -> None:
    assert hook(added, "protect_checks", tool_name="Bash", tool_input={"command": command}).returncode == 0


def test_claude_code_itself_keeps_private_files_closed(added) -> None:
    rules = json.loads((added / ".claude/settings.local.json").read_text())["permissions"]
    assert rules["deny"] == ["Read(//**/docs/chats/**)"]


def test_a_skipped_test_says_what_is_missing(added) -> None:
    write(added, {"tests/test_page.py": "import pytest\n\n\n@pytest.mark.skipif(True, reason='needs the browser: playwright install chromium')\ndef test_page():\n    pass\n"})
    git(added, "add", "-A")
    git(added, "commit", "-qm", "More")
    said = run(added, "python3", ".0slop/checks/theirs.py", "--prove").stdout
    assert "1 test was skipped" in said and "- needs the browser: playwright install chromium (1 times)" in said, said


def test_test_folders_with_their_own_helpers_run_apart(proven) -> None:
    """In one command the second folder got the helpers of the first, and nothing was broken."""
    job(proven, "helpers", {
        "tests/conftest.py": "HERE = 'near'\n",
        "tests/test_near.py": "from conftest import HERE\n\n\ndef test_near():\n    assert HERE == 'near'\n",
        "tests/windows/conftest.py": "HERE = 'windows'\n",
        "tests/windows/test_far.py": "from conftest import HERE\n\n\ndef test_far():\n    assert HERE == 'windows'\n",
    })
    ran = run(proven / ".claude/worktrees/helpers", "python3", str(proven / ".0slop/checks/go.py"), "--test", "tests/test_near.py", "tests/windows/test_far.py")
    assert ran.returncode == 0, ran.stdout + ran.stderr
