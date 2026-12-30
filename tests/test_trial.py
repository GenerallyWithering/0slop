"""New rules warn first. After 10 jobs, the ones with nothing left to complain about block."""

import json

SKIPPED = "import pytest\n\n\n@pytest.mark.skip\ndef test_later() -> None:\n    assert True\n"
RULE = "no-skipped-tests"


def test_a_new_rule_warns_and_does_not_stop_the_merge(project) -> None:
    project.branch("job", {"tests/test_new.py": SKIPPED})
    project.says("merge it")
    assert project.merge("job").returncode == 0


def test_a_warning_reaches_claude_after_an_edit(project) -> None:
    copy = project.branch("job", {"tests/test_new.py": SKIPPED})
    result = project.hook("after_edit", copy, tool_name="Write", tool_input={"file_path": str(copy / "tests/test_new.py")})
    assert result.returncode == 0
    assert RULE in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]


def test_a_warning_holds_an_agent_back_once(project) -> None:
    copy = project.branch("job", {"tests/test_new.py": SKIPPED})
    first = project.hook("at_finish", copy)
    assert first.returncode == 2
    assert RULE in first.stderr
    assert project.hook("at_finish", copy).returncode == 0


def ten_jobs(project, tests: str) -> str:
    project.branch("job", {"tests/test_new.py": tests})
    (project.folder / ".git/0slop").mkdir(exist_ok=True)
    (project.folder / ".git/0slop/trial.json").write_text(json.dumps({"jobs": 9, "caught": {RULE: ["tests/test_old.py: skip"]}}))
    project.hook("at_finish", project.folder / ".claude/worktrees/job")
    project.says("merge it")
    return project.merge("job").stdout


def test_after_ten_jobs_a_rule_with_nothing_left_blocks(project) -> None:
    said = ten_jobs(project, "def test_now() -> None:\n    assert True\n")
    assert "block from now on" in said and RULE in said
    assert "no-dead-code" not in said and "ui-easy-to-read" not in said
    assert project.git("status", "--porcelain") == ""
    project.branch("next", {"tests/test_later.py": SKIPPED})
    project.says("merge it")
    result = project.merge("next")
    assert result.returncode == 1
    assert RULE in result.stdout


def test_a_rule_that_still_complains_keeps_warning(project) -> None:
    said = ten_jobs(project, SKIPPED)
    assert "block from now on" in said and RULE not in said.partition("block from now on")[2]
    assert f"{RULE} caught 2" in project.script("trial.py").stdout
