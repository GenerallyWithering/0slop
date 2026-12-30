import itertools
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath

import pytest
from conftest import KIT

sys.path.insert(0, str(KIT / "project/checks"))
import computer  # noqa: E402
import subscription  # noqa: E402

PLAN = "# Trips\n\n## 1. Trip list\n{cost}\n\n- [ ] You can add a trip\n"
OPUS = {"id": "m1", "model": "claude-opus-5-6", "usage": {
    "input_tokens": 100_000, "output_tokens": 100_000, "cache_read_input_tokens": 1_000_000, "cache_creation_input_tokens": 100_000,
    "cache_creation": {"ephemeral_1h_input_tokens": 0, "ephemeral_5m_input_tokens": 100_000}}}
OPUS_COSTS = 0.4 + 2 + 0.2 + 0.5
NUMBERS = itertools.count()


def has(file, **what) -> None:
    file.write_text(json.dumps({"seen": "", "looked": 9e9, **what}))


def start(project, job: str = "Bug: broken", who: str = "dev", files: str = ""):
    files = files or f"app_{next(NUMBERS)}.py"
    return project.hook("on_agent", tool_input={"subagent_type": who, "prompt": f"{job}\nPart 1 of 2: {files}\nDo it"})


@pytest.mark.parametrize(("said", "kind"), [
    ({"authMethod": "claude.ai", "apiProvider": "firstparty", "subscriptionType": "max", "planTier": "max_5x"}, "max"),
    ({"authMethod": "claude.ai", "apiProvider": "firstparty", "subscriptionType": "max", "planTier": "max_20x"}, "ultra"),
    ({"authMethod": "claude.ai", "apiProvider": "firstparty", "subscriptionType": "pro"}, "pro"),
    ({"authMethod": "claude.ai", "apiProvider": "firstparty", "subscriptionType": "team"}, ""),
    ({"authMethod": "none", "apiProvider": "firstparty"}, ""),
    ({"apiProvider": "bedrock"}, "tokens"),
    ({}, ""),
])
def test_what_it_can_see_by_itself(said, kind) -> None:
    assert subscription.seen(said) == kind


def test_a_key_is_paid_per_token_also_with_a_plan(monkeypatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert subscription.seen({"subscriptionType": "max", "planTier": "max_5x"}) == "tokens"


def test_it_only_takes_the_plan_from_the_answer(tmp_path, monkeypatch) -> None:
    program = tmp_path / "claude"
    program.write_text('#!/bin/sh\necho \'{"email": "a@b.c", "orgName": "Secret", "apiProvider": "firstParty", "subscriptionType": "pro"}\'\n')
    program.chmod(0o755)
    monkeypatch.setenv("CLAUDE_CODE_EXECPATH", str(program))
    monkeypatch.setattr(subscription, "FILE", tmp_path / "0slop.json")
    assert subscription.kind() == "pro"
    assert "a@b.c" not in (tmp_path / "0slop.json").read_text()
    assert "Secret" not in (tmp_path / "0slop.json").read_text()


def test_a_chat_asks_once_when_it_cannot_see_the_plan(project, claude_plan) -> None:
    has(claude_plan)
    assert "ask it as one question" in project.hook("load_context", hook_event_name="SessionStart").stdout
    project.script("subscription.py", "--set", "pro")
    heard = project.hook("load_context", hook_event_name="SessionStart").stdout
    assert "Claude Pro" in heard
    assert "at most 1 builder at once" in heard
    assert "ask it as one question" not in heard


@pytest.mark.parametrize(("kind", "together"), [("pro", 1), ("max", 5), ("", 1)])
def test_a_small_plan_has_fewer_builders_at_once(project, claude_plan, kind, together) -> None:
    has(claude_plan, seen=kind)
    for _ in range(together):
        assert start(project).returncode == 0
    assert f"{together} can build at once" in start(project).stderr
    assert start(project, who="qa").returncode == 0


def test_the_next_builder_starts_when_one_is_done(project, claude_plan) -> None:
    has(claude_plan, seen="pro")
    copy = project.branch("job", {"notes.txt": "x\n"})
    assert start(project).returncode == 0
    assert start(project).returncode == 2
    assert project.hook("at_finish", copy, agent_id="a1", agent_type="dev").returncode == 0
    assert start(project).returncode == 0


def test_a_builder_that_never_started_does_not_block_for_long(project, claude_plan) -> None:
    has(claude_plan, seen="pro")
    (project.folder / ".git/0slop").mkdir(exist_ok=True)
    (project.folder / ".git/0slop/working.json").write_text(json.dumps([{"at": time.time() - 600, "job": "Bug: old", "files": ["app.py"]}]))
    assert start(project, files="app.py").returncode == 0


def test_a_note_from_an_older_version_is_no_problem(project, claude_plan) -> None:
    has(claude_plan, seen="pro")
    (project.folder / ".git/0slop").mkdir(exist_ok=True)
    (project.folder / ".git/0slop/working.json").write_text(json.dumps([time.time()]))
    assert start(project).returncode == 0


def test_only_the_person_picks_another_number(project, claude_plan) -> None:
    """Someone with Max asked three times for more agents, and nothing could change it."""
    has(claude_plan, seen="max")
    assert "NOT CHANGED" in project.script("subscription.py", "--most", "8").stdout
    project.says("use 8 agents at once")
    assert "NOT CHANGED" in project.script("subscription.py", "--most", "9").stdout
    assert "reached sooner" in project.script("subscription.py", "--most", "8").stdout
    assert "at most 8 builders at once" in project.script("subscription.py").stdout
    for _ in range(8):
        assert start(project).returncode == 0
    assert "8 can build at once" in start(project).stderr
    project.says("0 or 2 is enough")
    assert "sooner" not in project.script("subscription.py", "--most", "2").stdout
    assert "NOT CHANGED" in project.script("subscription.py", "--most", "0").stdout
    assert "at most 2 builders at once" in project.script("subscription.py").stdout


def test_a_number_picked_on_max_does_not_count_on_pro(project, claude_plan) -> None:
    has(claude_plan, seen="max")
    project.says("8 at once")
    project.script("subscription.py", "--most", "8")
    has(claude_plan, **{**json.loads(claude_plan.read_text()), "seen": "pro"})
    assert "at most 1 builder at once" in project.script("subscription.py").stdout


@pytest.mark.parametrize(("one", "other", "clash"), [
    ("src/app/list.py", "src/app/list.py, src/app/new.py", True),
    ("`src/app/list.py` and `src/app/more.py`", "src/app/more.py", True),
    ("src/app/ui/", "src/app/ui/list.py", True),
    ("src/app/ui/list.py", "./SRC/App/ui/*", True),
    ("app/[id]/page.tsx", "app/[id]/page.tsx", True),
    ("checks", "checks/go.py", True),
    ("src/app/list.py (not src/app/new.py)", "src/app/new.py", False),
    ("src/app/ui", "src/app/ui_more/list.py", False),
    ("app/[id]/page.tsx", "app/i/page.tsx", False),
    ("src/a.py and its checks, e.g. sums", "src/b.py and its checks, e.g. names", False),
    ("tests/test_a*.py", "tests/test_b.py", False),
])
def test_two_builders_never_have_the_same_file(project, one, other, clash) -> None:
    assert start(project, files=one).returncode == 0
    second = start(project, files=other)
    assert ("Another builder works in" in second.stderr) is clash, second.stderr
    assert second.returncode == (2 if clash else 0)


@pytest.mark.parametrize("files", ["the list", "x" * 300])
def test_a_part_names_its_files(project, files) -> None:
    assert "has to name the files" in start(project, files=files).stderr


def test_a_builder_that_is_done_gives_its_own_files_back(project, tmp_path) -> None:
    copy = project.branch("job", {"notes.txt": "x\n"})
    assert start(project, files="one.py").returncode == 0
    assert start(project, "Bug: slow", files="two.py").returncode == 0
    chat = tmp_path / "agent.jsonl"
    chat.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": "Bug: slow\nPart 1 of 2: two.py\nDo it"}}) + "\n")
    done = {"agent_id": "a2", "agent_type": "dev", "agent_transcript_path": str(chat)}
    for _ in range(2):   # An agent that gets one more message ends twice.
        assert project.hook("at_finish", copy, **done).returncode == 0
    assert start(project, files="two.py").returncode == 0
    assert start(project, files="one.py").returncode == 2


def test_the_files_of_a_builder_that_was_cut_off_come_free(project) -> None:
    copy = project.branch("job", {"notes.txt": "x\n"})
    project.git("worktree", "lock", "--reason", f"claude agent (pid {os.getpid()})", str(copy))
    assert start(project, files="src/one.py").returncode == 0
    assert "--stopped src/one.py" in start(project, files="src/").stderr
    assert "They have: src/one.py" in project.script("subscription.py", "--stopped", "src/two.py").stdout
    assert "free again" in project.script("subscription.py", "--stopped", "src/one.py").stdout
    assert start(project, files="src/").returncode == 0


def test_on_pro_a_wanderer_only_looks_at_screens(project, claude_plan) -> None:
    has(claude_plan, seen="pro")
    project.plan(PLAN.format(cost="About 5% of a week."))
    line = "- [x] You can add a trip Test: tests/test_trip.py::test_trip\n"
    project.branch("job", {"notes.txt": "x\n", "tests/test_trip.py": "def test_trip() -> None:\n    assert True\n"}, job="Feature: Trip list")
    assert project.looks("job", "qa", Plan=line)[1].returncode == 0
    assert "Merged job" in project.merge("job").stdout


def messages(folder, project, *lines: dict) -> None:
    name = "".join(letter if letter.isalnum() else "-" for letter in str(project.folder.resolve()))
    file = folder / "projects" / name / "chat/subagents/agent-1.jsonl"
    file.parent.mkdir(parents=True, exist_ok=True)
    at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    file.write_text("".join(json.dumps({"timestamp": at, "message": one}) + "\n" for one in lines))


def test_who_pays_per_token_sees_dollars_and_stops_at_the_limit(project, claude_plan, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    has(claude_plan, said="tokens")
    assert "how many dollars" in start(project).stderr
    project.script("subscription.py", "--set", "tokens", "--feature", "3")
    (project.folder / "docs/new-plan.md").write_text(PLAN.format(cost="About 1% of a week."))
    assert "About $4" in project.script("plan.py", "--check").stdout
    project.plan(PLAN.format(cost="About $2 to $3."))
    assert start(project).returncode == 0
    messages(tmp_path / "claude", project, OPUS, OPUS)
    assert f"${OPUS_COSTS:.2f} so far, and they said at most $3" in start(project).stderr

    assert "NOT CHANGED" in project.script("subscription.py", "--set", "tokens", "--feature", "8").stdout
    project.says("ok 8 is fine")
    assert "at most $8" in project.script("subscription.py", "--set", "tokens", "--feature", "8").stdout
    assert start(project).returncode == 0


def test_a_model_without_a_known_price_counts_as_the_most_expensive() -> None:
    assert subscription.price({"model": "claude-new-9", "usage": {"output_tokens": 1_000_000}}) == 50


@pytest.mark.parametrize("name", [".", "./", "src//app/list.py", "src/app/../app/list.py", "{main}/src/app/list.py", "{main}"])
def test_one_file_has_many_names(project, name) -> None:
    assert start(project, files="src/app/list.py").returncode == 0
    said = start(project, files=name.format(main=project.folder)).stderr
    assert "Another builder works in" in said


@pytest.mark.parametrize("name", ["/c/Users/Ann B/trips/src/app/list.py", "c:\\users\\ann b\\trips\\src\\app\\list.py"])
def test_windows_writes_a_whole_path_in_more_ways(monkeypatch, name) -> None:
    monkeypatch.setattr(computer, "WINDOWS", True)
    assert subscription.files_in(PureWindowsPath("C:/Users/Ann B/trips"), f"Part 1 of 2: {name}, src\\new.py") == ["src/app/list.py", "src/new.py"]


def test_a_folder_with_almost_the_same_name_is_another_one() -> None:
    assert subscription.files_in(Path("/a/trips"), "Part 1 of 2: /a/trips-2/x.py") == ["/a/trips-2/x.py"]


@pytest.mark.parametrize(("words", "number", "counts"), [
    ("Use eight agents", 8, True),
    ("Twenty at once, please", 20, True),
    ("one at a time", 1, True),
    ("just one", 1, True),
    ("use more agents", 8, False),
    ("I like that one", 1, False),
    ("use twenty-five agents", 20, False),
    ("use twenty five agents", 5, False),
    ("two hundred", 2, False),
])
def test_a_number_can_be_a_word(project, claude_plan, words, number, counts) -> None:
    has(claude_plan, seen="max")
    project.says(words)
    assert ("NOT CHANGED" not in project.script("subscription.py", "--most", str(number)).stdout) == counts


def test_one_builder_may_not_take_all_tests(project) -> None:
    """A builder held the whole folder tests/ for "a new test file of your choice", and nobody else could start for an hour."""
    blocked = start(project, files="src/app/list.py, a new test file under tests/")
    assert "takes the whole folder tests" in blocked.stderr
    assert start(project, files="src/app/list.py, tests/test_list.py").returncode == 0
    waits = start(project, files="src/app/list.py").stderr
    assert "since " in waits and "nothing to look up" in waits
