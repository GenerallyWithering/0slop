"""The person says go to a plan, one feature gets finished before the next, and a line only counts when a test proves it.

Builders start from on_agent.py, which looks at the plan first.
"""

import itertools
import json
import os
import time

import pytest

PLAN = """# Teas

## 1. Timer list
About 1% of a week.

- [ ] You can add a tea
- [ ] An empty list says what to do

## 2. Alarm
About 1 to 2% of a week.

- [ ] It rings
"""
ADD = "- [x] You can add a tea Test: tests/test_tea.py::test_add"
ADD_LINE = "- [x] You can add a tea Test: tests/test_add.py::test_add\n- [ ] An empty list says what to do"
LAST_LINE = "- [x] An empty list says what to do Test: tests/test_empty.py::test_add"
EMPTY = "- [ ] An empty list says what to do"
NUMBERS = itertools.count()
TEST = {"tests/test_tea.py": "def test_add() -> None:\n    assert True\n"}


def start(project, kind: str, job: str, part: str = "") -> str:
    part = part or f"Part 1 of 2: src/app/ui/list_{next(NUMBERS)}.py"
    event = {"tool_name": "Agent", "tool_input": {"subagent_type": kind, "prompt": f"{job}\n{part}\n\nBuild it."}}
    return project.hook("on_agent", **event).stderr


@pytest.mark.parametrize(
    "words",
    ["go", "ok go", "Go ahead", "yes, go!", "lets go", "start the build pls", "yea go", "agreed, go", "do it", "looks good, go", "go ahead and build it", "ok lets do it bro", "Make it so. Perfect.", "ok then you have my go ahead wit hthe plan and when im back ill look"],
)
def test_these_words_start_the_plan(project, words) -> None:
    (project.folder / "docs/new-plan.md").write_text(PLAN)
    assert "Now: Timer list" in project.hook("on_prompt", prompt=words).stdout
    assert (project.folder / "docs/plan.md").read_text() == PLAN
    assert project.git("status", "--porcelain") == ""


@pytest.mark.parametrize("words", ["lets go back to plan mode for a bit", "dont go ahead yet", "should i say go?", "where does it go when i close it", "i like it", "how long will it take to build it", "whats the eta to build it", "can you build it for windows too", "yes go. actually no wait", "eta to build it",
     "tell me how long to build it", "ok do it later", "go ahead and explain it first", "i want to build it with you", "you do it like the other app did",
     "do you need my go ahead", "go?", "ok go?\nand what about blue", "go\nactually wait", "Go, wait, not yet", "Go with the table", "go back to part 1"])
def test_these_words_do_not(project, words) -> None:
    (project.folder / "docs/new-plan.md").write_text(PLAN)
    assert project.hook("on_prompt", prompt=words).stdout == ""
    assert (project.folder / "docs/new-plan.md").exists()


@pytest.mark.parametrize("words", ["Go\nI build both parts, then stop. The rest can wait", "Go\n\nBuilds the whole plan. Don't close the app"])
def test_the_text_under_a_go_button_does_not_take_it_back(project, words) -> None:
    (project.folder / "docs/new-plan.md").write_text(PLAN)
    assert "Now: Timer list" in project.hook("on_prompt", prompt=words).stdout


ONLY_PART_1 = "Go, only part 1\nI build the live app, then stop. The collector and busy hours wait"


@pytest.mark.parametrize(
    "words",
    [ONLY_PART_1, "Go, only part 1", "ok go but use blue", "go\nbut use blue", "yes go with part 1", "Go, then stop after part 1", "go just part 1", "Go (part 1)", "Go \u2014 part 1 first"],
)
def test_a_go_with_a_change_starts_without_asking_again(project, words) -> None:
    (project.folder / "docs/new-plan.md").write_text(PLAN)
    heard = project.hook("on_prompt", prompt=words).stdout
    assert "with a change" in heard and "--start" in heard
    # Nothing starts before the draft says what the person picked.
    assert "no plan yet" in project.script("plan.py").stdout
    (project.folder / "docs/new-plan.md").write_text(PLAN.partition("## 2.")[0])
    started = project.script("plan.py", "--start")
    assert started.returncode == 0 and "Now: Timer list" in started.stdout
    assert "Alarm" not in (project.folder / "docs/plan.md").read_text()
    assert "Alarm: It rings" in (project.folder / "docs/next.md").read_text()
    assert project.git("status", "--porcelain") == ""


@pytest.mark.parametrize("last", ["looks nice", "wait", "go?"])
def test_claude_cannot_start_a_plan_without_his_go(project, last) -> None:
    (project.folder / "docs/new-plan.md").write_text(PLAN)
    assert project.script("plan.py", "--start").returncode == 1
    project.says("Go, only part 1")
    project.says(last)
    assert project.script("plan.py", "--start").returncode == 1
    assert (project.folder / "docs/new-plan.md").exists()


def test_a_go_counts_once(project) -> None:
    (project.folder / "docs/new-plan.md").write_text(PLAN)
    project.says("Go, only part 1")
    assert project.script("plan.py", "--start").returncode == 0
    (project.folder / "docs/new-plan.md").write_text(PLAN)
    assert project.script("plan.py", "--start").returncode == 1


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (("About 1% of a week.", ""), "Timer list has no line like"),
        (("- [ ] It rings\n", ""), "Alarm has no lines"),
        (("- [ ] It rings", "- [x] It rings"), "Nothing proved this line"),
        (("## 2. Alarm", "## 2. Timer list"), "Two features are called"),
    ],
)
def test_a_plan_that_is_not_complete_does_not_start(project, change, problem) -> None:
    assert problem in project.plan(PLAN.replace(*change))
    assert "no plan yet" in project.script("plan.py").stdout


def test_builders_only_start_on_the_feature_whose_turn_it_is(project) -> None:
    assert "Nothing in the plan" in start(project, "dev", "Feature: Timer list")
    project.plan(PLAN)
    assert start(project, "dev", "Feature: Timer list") == ""
    assert "Timer list comes first" in start(project, "front-end", "Feature: Alarm")
    assert "Timer list comes first" in start(project, "dev", "Feature: Tea shop")
    assert "Start the prompt" in start(project, "dev", "Add a tea shop")
    assert start(project, "dev", "Bug: the list is empty after a restart") == ""
    assert start(project, "qa", "Look at job/list") == ""


def test_qa_answers_every_line_and_a_proven_line_has_a_real_test(project) -> None:
    project.plan(PLAN)
    project.branch("list", {"app.py": "x = 1\n"}, job="Feature: Timer list")
    assert "- [ ] An empty list says what to do" in project.looks("list", "qa", TEST, Plan=ADD)[1].stderr
    assert "really there" in project.looks("list", "qa", Plan=f"{ADD.replace('test_add', 'test_gone')}\n{EMPTY}")[1].stderr
    assert project.looks("list", "qa", Plan=f"{ADD}\n{EMPTY}")[1].returncode == 0


def built(project, name: str, plan: str, feature: str = "Timer list") -> str:
    """A part that QA found ready. Returns QA's branch."""
    project.branch(name, {f"{name}.py": "x = 1\n"}, job=f"Feature: {feature}")
    branch, said = project.looks(name, "qa", {f"tests/test_{name}.py": "def test_add() -> None:\n    assert True\n"}, Plan=plan)
    assert said.returncode == 0, said.stderr
    return branch


def build(project, name: str, plan: str, feature: str = "Timer list") -> str:
    """The last part of a feature."""
    branch = built(project, name, plan, feature)
    assert "Send wander first" in project.merge(branch).stdout
    assert project.looks(name, "wander")[1].returncode == 0
    result = project.merge(branch)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def test_a_feature_is_finished_when_every_line_is_proven(project) -> None:
    project.plan(PLAN)
    said = project.merge(built(project, "add", ADD_LINE)).stdout
    assert "Merged qa/add" in said and "- You can add a tea" in said
    assert "Alarm comes first" not in start(project, "dev", "Feature: Timer list")
    assert "Timer list comes first" in start(project, "dev", "Feature: Alarm")
    said = build(project, "empty", LAST_LINE)
    assert "Timer list is finished" in said and "From the go until now it took" in said
    assert json.loads((project.folder / ".git/0slop/took.json").read_text())[0]["lines"] == 2
    assert "Now: Alarm" in said
    assert start(project, "dev", "Feature: Alarm") == ""
    project.says("undo that")
    assert project.script("merge.py", "--undo").returncode == 0
    assert "Now: Timer list" in project.script("plan.py").stdout


def test_the_wanderers_bugs_have_to_be_taken_in(project) -> None:
    project.plan(PLAN)
    dev = project.branch("list", {"app.py": "x = 1\n"}, job="Feature: Timer list")
    fails = {"tests/test_lost.py": "from pathlib import Path\n\n\ndef test_kept() -> None:\n    assert 'x = 2' in Path('app.py').read_text()\n"}
    found, said = project.looks("list", "wander", fails, Result="Not ready", Bugs="- The tea is gone.")
    assert said.returncode == 0, said.stderr
    branch, _ = project.looks("list", "qa", TEST, Plan=f"{ADD}\n{EMPTY}")
    assert "wanderer found bugs" in project.merge(branch).stdout
    project.git("merge", "-q", "--no-edit", found, where=dev)
    (dev / "app.py").write_text("x = 2\n")
    project.git("commit", "-qam", "Fix", where=dev)
    project.git("worktree", "remove", "--force", ".claude/worktrees/qa-list")
    project.git("branch", "-D", branch)
    branch, said = project.looks("list", "qa", TEST, Plan=f"{ADD}\n{EMPTY}")
    assert said.returncode == 0, said.stderr
    assert project.merge(branch).returncode == 0


def test_a_newer_look_by_the_wanderer_counts_not_the_old_one(project) -> None:
    project.plan(PLAN)
    dev = project.branch("list", {"app.py": "x = 1\n"}, job="Feature: Timer list")
    assert project.looks("list", "wander")[1].returncode == 0
    (dev / "app.py").write_text("x = 2\n")
    project.git("commit", "-qam", "Fix", where=dev)
    project.git("worktree", "remove", "--force", ".claude/worktrees/wander-list")
    project.git("branch", "-D", "wander/list")
    fails = {"tests/test_lost.py": "def test_kept() -> None:\n    assert False\n"}
    assert project.looks("list", "wander", fails, Result="Not ready", Bugs="- The tea is gone.")[1].returncode == 0
    branch, said = project.looks("list", "qa", TEST, Plan=f"{ADD}\n{EMPTY}")
    assert said.returncode == 0, said.stderr
    assert "wanderer found bugs" in project.merge(branch).stdout


def test_a_new_plan_keeps_what_was_not_finished_on_the_next_list(project) -> None:
    project.plan(PLAN)
    assert "Alarm: It rings" in project.plan(PLAN[: PLAN.index("## 2.")])
    assert "- Alarm: It rings" in (project.folder / "docs/next.md").read_text()


def test_an_idea_goes_on_the_next_list_once(project) -> None:
    (project.folder / "docs/new-plan.md").write_text(PLAN)
    for _ in range(2):
        assert "on the Next list" in project.script("plan.py", "--next", "A tea shop").stdout
    assert (project.folder / "docs/next.md").read_text().count("- A tea shop\n") == 1
    assert project.git("status", "--porcelain") == "?? docs/new-plan.md"


def test_only_the_person_changes_the_plan(project) -> None:
    write = {"tool_name": "Write", "tool_input": {"file_path": str(project.folder / "docs/plan.md")}}
    assert project.hook("protect_checks", **write).returncode == 2
    draft = {"tool_name": "Write", "tool_input": {"file_path": str(project.folder / "docs/new-plan.md")}}
    assert project.hook("protect_checks", **draft).returncode == 0


def test_the_week_is_measured_or_unknown_but_never_guessed(project, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))

    def week(used: float, minutes_old: int = 0) -> None:
        kept = {"fetchedAtMs": (time.time() - 60 * minutes_old) * 1000, "utilization": {"seven_day": {"utilization_precise": used}}}
        (tmp_path / ".claude.json").write_text(json.dumps({"cachedUsageUtilization": kept}))

    project.git("config", "user.name", "Test")
    project.git("config", "user.email", "test@example.com")
    one = PLAN.replace("- [ ] An empty list says what to do\n", "")
    week(9.4)
    project.plan(one)
    week(10.6)
    said = build(project, "add", "- [x] You can add a tea Test: tests/test_add.py::test_add")
    assert "about 1.2% of a week" in said
    week(12, minutes_old=60)
    assert "Noted" in project.script("plan.py", "--week", "11").stdout
    assert "Noted" not in project.script("plan.py", "--week", "a lot").stdout
    (project.folder / ".git/0slop/reading.json").unlink()
    assert "isn't known" in build(project, "ring", "- [x] It rings Test: tests/test_ring.py::test_add", "Alarm")


def test_a_chat_that_builds_the_plan_does_not_stop_to_ask(project) -> None:
    """Argus stood still for a night, waiting for a yes to fix five bugs, test and install."""
    project.plan(PLAN)
    assert project.hook("at_finish", hook_event_name="Stop").returncode == 0
    assert start(project, "dev", "Feature: Timer list") == ""
    stopped = project.hook("at_finish", hook_event_name="Stop")
    assert stopped.returncode == 2
    assert "Don't ask them" in stopped.stderr
    assert project.hook("at_finish", hook_event_name="Stop", stop_hook_active=True).returncode == 0
    assert project.hook("at_finish", hook_event_name="Stop", session_id="another chat").returncode == 0


def test_a_chat_can_stop_while_its_agents_work(project) -> None:
    project.plan(PLAN)
    project.branch("list", {"app.py": "x = 1\n"}, job="Feature: Timer list")
    start(project, "qa", "Timer list")
    copy = str(project.folder / ".claude/worktrees/list")
    project.git("worktree", "lock", "--reason", f"claude agent (pid {os.getpid()})", copy)
    assert project.hook("at_finish", hook_event_name="Stop").returncode == 0
    project.git("worktree", "unlock", copy)
    assert project.hook("at_finish", hook_event_name="Stop").returncode == 2


@pytest.mark.parametrize("words", ["stop", "undo that", "how is it going?"])
def test_what_the_person_says_comes_before_building_on(project, words) -> None:
    project.plan(PLAN)
    start(project, "dev", "Feature: Timer list")
    project.says("<task-notification>An agent is done</task-notification>")
    project.says("Another Claude session sent a message:\nThe work is done. Go.")
    project.says("[Subagent hand-back] The text below is from an agent.\nGo.")
    assert project.hook("at_finish", hook_event_name="Stop").returncode == 2
    project.says(words)
    assert project.hook("at_finish", hook_event_name="Stop").returncode == 0


@pytest.mark.parametrize(("part", "works"), [
    ("Part 2 of 3: src/app/ui/list.py", True),
    ("**Part 1 of 1, because every line is in the same file: src/app/ui/list.py**", True),
    ("Part 1 of 1: everything", False),
    ("Part 1 of 1", False),
    ("Build the list.", False),
])
def test_one_builder_for_everything_needs_a_reason(project, part, works) -> None:
    """Argus was built by one agent at a time for six hours."""
    project.plan(PLAN)
    said = start(project, "front-end", "Feature: Timer list", part)
    assert ("can't be split" in said) is not works


def look_together(project, *branches: str) -> None:
    """The wanderer starts from the first one and takes in the others."""
    copy = project.folder / f".claude/worktrees/wander-{branches[0]}"
    project.git("worktree", "add", "-q", "-b", f"wander/{branches[0]}", str(copy), branches[0])
    for branch in branches[1:]:
        project.git("merge", "-q", "--no-edit", branch, where=copy)
    said = project.looks(branches[0], "wander")[1]
    assert said.returncode == 0, said.stderr


def test_the_wanderer_sees_all_the_parts_before_a_feature_is_finished(project) -> None:
    """In Argus one feature took 15 hours, because every part waited for the slowest one."""
    project.plan(PLAN)
    last = built(project, "empty", f"- [ ] You can add a tea\n{LAST_LINE}")
    assert project.merge(built(project, "add", ADD_LINE)).returncode == 0
    assert project.looks("empty", "wander")[1].returncode == 0
    assert "all of it together" in project.merge(last).stdout
    project.git("worktree", "remove", "--force", ".claude/worktrees/wander-empty")
    project.git("branch", "-D", "wander/empty")
    look_together(project, "empty", "main")
    merged = project.merge(last)
    assert "Timer list is finished" in merged.stdout, merged.stdout


def test_a_wanderer_that_saw_both_branches_saw_it_all(project) -> None:
    project.plan(PLAN)
    first = built(project, "add", ADD_LINE)
    last = built(project, "empty", f"- [ ] You can add a tea\n{LAST_LINE}")
    look_together(project, "empty", "add")
    assert project.merge(first).returncode == 0
    merged = project.merge(last)
    assert "Timer list is finished" in merged.stdout, merged.stdout


def test_a_part_with_the_wanderers_bugs_never_goes_in(project) -> None:
    project.plan(PLAN)
    fails = {"tests/test_lost.py": "def test_kept() -> None:\n    assert False\n"}
    branch = built(project, "add", ADD_LINE)
    assert project.looks("add", "wander", fails, Result="Not ready", Bugs="- The tea is gone.")[1].returncode == 0
    assert "wanderer found bugs" in project.merge(branch).stdout


def test_on_pro_a_screen_in_an_earlier_part_still_needs_the_wanderer(project, claude_plan) -> None:
    claude_plan.write_text(json.dumps({"seen": "pro", "looked": 9e9}))
    project.plan(PLAN)
    project.branch("add", {"tests/screens/list.json": "[]\n"}, job="Feature: Timer list")
    test = {"tests/test_add.py": "def test_add() -> None:\n    assert True\n"}
    first, said = project.looks("add", "qa", test, Plan=ADD_LINE, Looks="- list: first you see the teas. Finished: yes")
    assert said.returncode == 0, said.stderr
    assert project.merge(first).returncode == 0
    assert "Send wander first" in project.merge(built(project, "empty", LAST_LINE)).stdout


def test_a_tester_can_take_in_main(project) -> None:
    """The parts on main are not something the tester changed."""
    project.plan(PLAN)
    project.branch("empty", {"empty.py": "x = 1\n"}, job="Feature: Timer list")
    assert project.merge(built(project, "add", ADD_LINE)).returncode == 0
    copy = project.folder / ".claude/worktrees/qa-empty"
    project.git("worktree", "add", "-q", "-b", "qa/empty", str(copy), "empty")
    project.git("merge", "-q", "--no-edit", "main", where=copy)
    said = project.looks("empty", "qa", {"tests/test_empty.py": "def test_add() -> None:\n    assert True\n"}, Plan=LAST_LINE)[1]
    assert said.returncode == 0, said.stderr


def test_a_finished_part_goes_to_qa_while_others_are_built(project) -> None:
    project.plan(PLAN)
    start(project, "dev", "Feature: Timer list")
    project.branch("add", {"add.py": "x = 1\n"}, job="Feature: Timer list")
    other = str(project.branch("empty", {"empty.py": "x = 1\n"}, job="Feature: Timer list"))
    project.git("worktree", "lock", "--reason", f"claude agent (pid {os.getpid()})", other)
    stopped = project.hook("at_finish", hook_event_name="Stop")
    assert stopped.returncode == 2
    assert "no tester has it yet: add." in stopped.stderr
    assert project.hook("at_finish", hook_event_name="Stop").returncode == 0
    built_by = project.looks("add", "qa", {"tests/test_add.py": "def test_add() -> None:\n    assert True\n"}, Plan=ADD_LINE)
    assert built_by[1].returncode == 0
    (project.folder / ".git/0slop/waits-s1").unlink()
    assert project.hook("at_finish", hook_event_name="Stop").returncode == 0


def test_testers_look_at_all_the_parts_together(project) -> None:
    project.plan(PLAN)
    project.branch("one", {"one.py": "x = 1\n"}, job="Feature: Timer list")
    project.branch("two", {"two.py": "x = 2\n"}, job="Feature: Timer list")
    for who in ("qa", "wander"):
        copy = project.folder / ".claude/worktrees" / f"{who}-one"
        project.git("worktree", "add", "-q", "-b", f"{who}/one", str(copy), "one")
        project.git("merge", "-q", "--no-edit", "two", where=copy)
    assert project.looks("one", "wander")[1].returncode == 0
    branch, said = project.looks("one", "qa", TEST, Plan=f"{ADD}\n{EMPTY}")
    assert said.returncode == 0, said.stderr
    merged = project.merge(branch)
    assert merged.returncode == 0, merged.stdout
    assert (project.folder / "one.py").exists() and (project.folder / "two.py").exists()
