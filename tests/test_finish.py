import json

from conftest import KIT
from running import UNKNOWN

BAD = "import time\n\n\ndef wait() -> None:\n    time.sleep(1)\n"
GOOD = "def add(a: int, b: int) -> int:\n    return a + b\n"


def test_edit_with_a_mistake_is_reported_with_the_fix(project) -> None:
    copy = project.branch("job", {"app.py": BAD})
    result = project.hook("after_edit", where=copy, tool_name="Edit", tool_input={"file_path": str(copy / "app.py")})
    assert result.returncode == 2
    assert "app.py:5   no-timer-fix" in result.stderr
    assert "Fix: connect to the signal" in result.stderr


def test_good_edit_is_quiet(project) -> None:
    copy = project.branch("job", {"app.py": GOOD})
    result = project.hook("after_edit", where=copy, tool_name="Edit", tool_input={"file_path": str(copy / "app.py")})
    assert result.returncode == 0


def test_agent_is_sent_back_three_times_then_stops_and_says_so(project) -> None:
    copy = project.branch("job", {"app.py": BAD})
    results = [project.hook("at_finish", where=copy, agent_id="a1") for _ in range(4)]
    assert [result.returncode for result in results] == [2, 2, 2, 0]
    assert "This is still broken" in results[3].stdout


def test_tries_are_counted_per_agent(project) -> None:
    copy = project.branch("job", {"app.py": BAD})
    project.hook("at_finish", where=copy, agent_id="a1")
    assert "try 1 of 3" in project.hook("at_finish", where=copy, agent_id="a2").stderr


def test_failing_test_blocks_finishing(project) -> None:
    copy = project.branch("job", {"tests/test_new.py": "def test_new() -> None:\n    assert False\n"})
    assert project.hook("at_finish", where=copy).returncode == 2


def test_uncommitted_work_blocks_finishing(project) -> None:
    copy = project.branch("job", {"app.py": GOOD})
    (copy / "more.py").write_text(GOOD)
    result = project.hook("at_finish", where=copy)
    assert result.returncode == 2
    assert "more.py" in result.stderr


def test_a_chat_that_changed_nothing_can_finish(project) -> None:
    assert project.hook("at_finish").returncode == 0


def test_missing_tools_block_finishing(project) -> None:
    copy = project.branch("job", {"app.py": GOOD})
    (project.folder / ".venv").unlink()
    result = project.hook("at_finish", where=copy)
    assert result.returncode == 2
    assert "not installed" in result.stderr


def test_branch_is_judged_by_the_rules_on_main(project) -> None:
    copy = project.branch("job", {"app.py": BAD, "checks/ruff.toml": "", "checks/run.py": "print('fine')\n"})
    assert project.hook("at_finish", where=copy).returncode == 2


def test_a_decision_that_is_too_long_blocks_finishing(project) -> None:
    copy = project.branch("job", {"app.py": GOOD}, decisions="- " + "long " * 50)
    result = project.hook("at_finish", where=copy)
    assert result.returncode == 2
    assert "longer than 200" in result.stderr


def test_a_missing_card_blocks_finishing(project) -> None:
    copy = project.branch("job", {"app.py": GOOD})
    project.git("rm", "-q", "jobs/job.md", where=copy)
    project.git("commit", "-qm", "No card", where=copy)
    assert "no job card" in project.hook("at_finish", where=copy).stderr


def test_a_finished_branch_goes_to_github_and_a_failure_is_told(project, tmp_path) -> None:
    copy = project.branch("job", {"app.py": GOOD})
    project.git("remote", "add", "origin", str(tmp_path / "github"))
    failed = project.hook("at_finish", where=copy, agent_id="a1")
    assert failed.returncode == 0 and "only on this computer" in failed.stdout
    project.git("init", "-q", "--bare", str(tmp_path / "github"))
    assert project.hook("at_finish", where=copy, agent_id="a1").stdout == ""
    assert project.git("ls-remote", "--heads", "origin").endswith("refs/heads/job")


def test_the_same_files_are_only_tested_once(project) -> None:
    count = project.folder.parent / "count"
    copy = project.branch("job", {"tests/test_count.py": f"def test_count() -> None:\n    with open({str(count)!r}, 'a') as file:\n        file.write('x')\n"})
    assert project.hook("at_finish", copy, agent_id="a1", agent_type="dev").returncode == 0
    name, hook = project.looks("job", "qa")
    assert hook.returncode == 0, hook.stderr
    assert "Merged job" in project.merge("job").stdout
    assert count.read_text() == "x" + "xxx"   # A new test runs three more times, to see that it isn't shaky.


def test_other_files_or_a_failure_are_tested_again(project) -> None:
    count = project.folder.parent / "count"
    test = f"def test_count() -> None:\n    with open({str(count)!r}, 'a') as file:\n        file.write('x')\n    assert {{}}\n"
    copy = project.branch("job", {"tests/test_count.py": test.format(False)})
    for _ in range(2):
        assert project.hook("at_finish", copy, agent_id="a1", agent_type="dev").returncode == 2
    assert count.read_text() == "xx"
    (copy / "tests/test_count.py").write_text(test.format(True))
    project.git("commit", "-qam", "Fix", where=copy)
    assert project.hook("at_finish", copy, agent_id="a1", agent_type="dev").returncode == 0
    (copy / "notes.txt").write_text("new")
    project.git("add", "-A", where=copy)
    project.git("commit", "-qm", "More", where=copy)
    assert project.hook("at_finish", copy, agent_id="a1", agent_type="dev").returncode == 0
    assert count.read_text() == "xx" + "xxxx" + "xxxx"


def test_the_check_at_the_end_is_not_cut_off_while_it_waits_for_other_tests() -> None:
    """Claude Code stops a hook after ten minutes when nothing is set. Then a tester's result was lost without a word."""
    hooks = json.loads((KIT / "project/.claude/settings.json").read_text())["hooks"]
    for name in ("Stop", "SubagentStop"):
        assert [hook["timeout"] >= UNKNOWN for group in hooks[name] for hook in group["hooks"]] == [True]
