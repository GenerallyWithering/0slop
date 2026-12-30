"""The lead can't write app code, QA can't change it, and QA's report has to be true."""

import json
import os
import subprocess
import sys

import pytest

REPORT = "## Result\n{result}\n## Bugs\nNone\n## Can wait\n{small}\n## Tried and worked\n- Typing\n## Could not test\nNone\n"
FAILS = "def test_saves() -> None:\n    assert False\n"
PASSES = "def test_saves() -> None:\n    assert True\n"


def edit(project, path, **event) -> int:
    return project.hook("protect_checks", tool_name="Write", tool_input={"file_path": str(path)}, **event).returncode


def qa_finishes(project, copy, result: str, small: str = "None", **event):
    said = {"last_assistant_message": REPORT.format(result=result, small=small), **event}
    return project.hook("at_finish", copy, **{"agent_id": "q1", "agent_type": "qa", **said})


def qa_copy(project, tests: str | None = None):
    project.branch("job", {"app.py": "x = 1\n"})
    copy = project.folder / ".claude/worktrees/look"
    project.git("worktree", "add", "-q", "-b", "qa/job", str(copy), "job")
    if tests:
        (copy / "tests/test_saves.py").write_text(tests)
        project.git("add", "-A", where=copy)
        project.git("commit", "-qm", "Tests", where=copy)
    return copy


def test_a_tester_is_not_blamed_for_what_the_builder_changed(project) -> None:
    """In Argus QA had nothing to add after a fix, and was told to undo the whole fix."""
    project.branch("old", {"app.py": "x = 1\n"})
    dev = project.folder / ".claude/worktrees/new"
    project.git("worktree", "add", "-q", "-b", "new", str(dev), "old")
    (dev / "app.py").write_text("x = 2\n")
    project.git("commit", "-qam", "Fix", where=dev)
    said = project.looks("new", "qa")[1]
    assert said.returncode == 0, said.stderr
    look = project.folder / ".claude/worktrees/qa-new"
    (look / "app.py").write_text("x = 3\n")
    project.git("commit", "-qam", "Not allowed", where=look)
    assert "Undo your changes to: app.py" in project.looks("new", "qa")[1].stderr


@pytest.mark.parametrize("who", ["qa", "wander"])
def test_a_testers_test_follows_the_rules_too(project, who) -> None:
    """In Argus the wanderer left tests that wait a fixed time, and the next agent had to clean them up."""
    waits = "import time\n\n\n" + FAILS.replace("    assert", "    time.sleep(1)\n    assert")
    copy = qa_copy(project, waits)
    result = qa_finishes(project, copy, "Not ready", agent_type=who)
    assert result.returncode == 2
    assert "tests you wrote" in result.stderr and "no-timer-fix" in result.stderr
    (copy / "tests/test_saves.py").write_text(FAILS)
    project.git("commit", "-qam", "No wait", where=copy)
    assert qa_finishes(project, copy, "Not ready", agent_type=who).returncode == 0


@pytest.mark.parametrize("name", ["src/app/window.py", "tests/test_new.py"])
def test_the_lead_cannot_write_app_code(project, name) -> None:
    assert edit(project, project.folder / name) == 2
    assert edit(project, project.folder / "docs/design.md") == 0
    copy = project.branch("job", {"app.py": "x = 1\n"})
    assert edit(project, copy / name, agent_id="a1", agent_type="dev") == 0


def test_qa_only_writes_tests(project) -> None:
    copy = project.branch("job", {"app.py": "x = 1\n"})
    qa = {"agent_id": "a1", "agent_type": "qa"}
    assert edit(project, copy / "app.py", **qa) == 2
    assert edit(project, copy / "tests/test_new.py", **qa) == 0


def test_qa_gets_the_goal_but_not_the_notes(project) -> None:
    project.branch("job", {"app.py": "x = 1\n"}, left="The save button is still broken")
    shown = project.hook("load_context", hook_event_name="SubagentStart", agent_id="q1", agent_type="qa").stdout
    text = json.loads(shown)["hookSpecificOutput"]["additionalContext"]
    assert "It works." in text
    assert "still broken" not in text


def test_a_report_with_missing_parts_goes_back(project) -> None:
    copy = qa_copy(project)
    result = qa_finishes(project, copy, "Ready", last_assistant_message="All good!")
    assert result.returncode == 2
    assert "Could not test" in result.stderr


def test_ready_needs_passing_tests(project) -> None:
    assert "You wrote Ready" in qa_finishes(project, qa_copy(project, FAILS), "Ready").stderr


def test_not_ready_needs_a_failing_test(project) -> None:
    assert "every test passes" in qa_finishes(project, qa_copy(project, PASSES), "Not ready").stderr


def test_qa_cannot_change_the_app_another_way(project) -> None:
    copy = qa_copy(project, PASSES)
    (copy / "app.py").write_text("x = 2\n")
    project.git("commit", "-qam", "Fix", where=copy)
    assert "app.py" in qa_finishes(project, copy, "Ready").stderr


@pytest.mark.parametrize(("tests", "result", "said"), [(PASSES, "Ready", "is ready"), (FAILS, "Not ready", "is NOT ready")])
def test_the_lead_sees_what_qa_said_about_this_version(project, tests, result, said) -> None:
    copy = qa_copy(project, tests)
    assert "hasn't looked" in project.script("merge.py", "--try", "job").stdout
    done = qa_finishes(project, copy, result)
    assert done.returncode == 0, done.stderr
    assert said in project.script("merge.py", "--try", "job").stdout
    dev = project.folder / ".claude/worktrees/job"
    (dev / "app.py").write_text("x = 3\n")
    project.git("commit", "-qam", "More", where=dev)
    assert "hasn't looked" in project.script("merge.py", "--try", "job").stdout


def test_a_proven_bug_counts_when_another_qa_agent_found_nothing(project) -> None:
    assert qa_finishes(project, qa_copy(project, FAILS), "Not ready").returncode == 0
    second = project.folder / ".claude/worktrees/look-too"
    project.git("worktree", "add", "-q", "-b", "qa/job-too", str(second), "job")
    assert qa_finishes(project, second, "Ready").returncode == 0
    assert "is NOT ready" in project.script("merge.py", "--try", "job").stdout


def test_small_bugs_go_on_the_list_instead_of_blocking(project) -> None:
    copy = qa_copy(project, PASSES)
    bug = "- Names: small bug. An invisible name is accepted. Should: say it is empty."
    assert "Under Can wait" in qa_finishes(project, copy, "Ready", small="- The gap looks off").stderr
    assert qa_finishes(project, copy, "Ready", small=bug).returncode == 0
    tried = project.script("merge.py", "--try", "qa/job").stdout
    assert "QA says it is ready" in tried
    assert bug in tried
    project.says("merge it")
    merged = project.merge("qa/job")
    assert merged.returncode == 0, merged.stdout
    assert bug in (project.folder / "docs/feature-map.md").read_text()
    project.branch("fix", {"app.py": "x = 2\n"}, features="- Names: type one. Works when it shows.")
    assert f"really fixed:\n{bug}" in project.script("merge.py", "--try", "fix").stdout


def test_the_last_report_says_what_can_wait(project) -> None:
    copy = qa_copy(project, PASSES)
    qa_finishes(project, copy, "Ready", small="- Names: small bug. Too long. Should: wrap.")
    (copy / "tests/test_more.py").write_text(PASSES)
    project.git("add", "-A", where=copy)
    project.git("commit", "-qm", "Look again", where=copy)
    assert "Too long" in project.script("merge.py", "--try", "qa/job").stdout
    qa_finishes(project, copy, "Ready")
    assert "Too long" not in project.script("merge.py", "--try", "qa/job").stdout


def test_features_go_in_the_feature_map(project) -> None:
    (project.folder / "docs/feature-map.md").write_text("# Feature map\n\n- Save: old way.\n- Open: ⌘O.\n")
    project.git("commit", "-qam", "Map")
    project.branch("job", {"app.py": "x = 1\n"}, features="- Save: ⌘S. Works when the dot goes away.")
    project.says("merge it")
    assert project.merge("job").returncode == 0
    text = (project.folder / "docs/feature-map.md").read_text()
    assert "- Save: ⌘S. Works when the dot goes away.\n" in text
    assert "old way" not in text
    assert "- Open: ⌘O." in text


def test_a_long_claude_file_blocks(project) -> None:
    project.branch("job", {"CLAUDE.md": "- rule\n" * 61})
    project.says("merge it")
    assert "one-page" in project.merge("job").stdout


@pytest.mark.parametrize(("agent", "sent_back"), [("Explore", 0), ("general-purpose", 0), ("dev", 2)])
def test_a_helper_does_not_hand_in_the_work_of_a_dev(project, agent, sent_back) -> None:
    copy = project.branch("job", {"app.py": "x = 1\n"})
    (copy / "app.py").write_text("x = 2\n")
    assert project.hook("at_finish", copy, agent_id="h1", agent_type=agent).returncode == sent_back


def test_qa_agents_that_finish_together_all_count(project) -> None:
    code = "import sys, qa; from pathlib import Path; [qa.note(Path('.').resolve(), qa.NOTES, [f'{sys.argv[1]}-{n}'], True) for n in range(40)]"
    env = {**os.environ, "PYTHONPATH": "checks"}
    running = [subprocess.Popen([sys.executable, "-c", code, str(agent)], cwd=project.folder, env=env) for agent in range(6)]
    assert [agent.wait() for agent in running] == [0] * 6
    assert len(json.loads((project.folder / ".git/0slop/qa.json").read_text())) == 240


def test_a_report_that_was_handed_in_earlier_counts(project, tmp_path) -> None:
    project.branch("job", {"notes.txt": "x\n"})
    copy = project.folder / ".claude/worktrees/qa"
    project.git("worktree", "add", "-q", "-b", "qa/job", str(copy), "job")
    report = "Done.\n## Result\nReady\n## Bugs\nNone\n## Can wait\nNone\n## Tried and worked\n- Typing\n## Could not test\nNone\n"
    chat = tmp_path / "agent.jsonl"
    chat.write_text(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "input": {"message": report}}]}}) + "\n")
    told = {"agent_id": "q1", "agent_type": "qa", "last_assistant_message": "I handed in my report."}
    assert "parts are missing" in project.hook("at_finish", copy, **told).stderr
    assert project.hook("at_finish", copy, agent_transcript_path=str(chat), **told).returncode == 0
    assert "Merged job" in project.merge("job").stdout


def test_a_new_test_that_sometimes_fails_goes_back(project) -> None:
    """One that failed 4 of 8 times was merged, and would have stopped every merge after it."""
    note = project.folder.parent / "runs"
    body = "    note = Path({0!r})\n    runs = note.read_text() if note.exists() else ''\n    note.write_text(runs + 'x')\n    assert len(runs) != 1\n"
    text = "from pathlib import Path\n\n\ndef test_saves() -> None:\n" + body.format(str(note))
    copy = project.branch("shaky", {"app.py": "x = 1\n", "tests/test_saves.py": text})
    said = project.hook("at_finish", copy, agent_id="d1", agent_type="dev")
    assert said.returncode == 2 and "failed when they ran 1 more time" in said.stderr, said.stderr
