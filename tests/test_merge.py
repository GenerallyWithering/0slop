"""Merging and undoing read what on_prompt.py noted about the last message."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

GOOD = "def add(a: int, b: int) -> int:\n    return a + b\n"


def test_nothing_merges_without_proof(project) -> None:
    copy = project.branch("job", {"app.py": GOOD})
    assert "QA hasn't looked" in project.merge("job").stdout
    assert project.looks("job", "qa")[1].returncode == 0
    (copy / "app.py").write_text(GOOD + "\n\nSIZE = 1\n")
    project.git("commit", "-qam", "Sneaky", where=copy)
    assert "QA hasn't looked" in refused(project, "job")


def test_with_proof_it_merges_without_asking(project) -> None:
    project.branch("job", {"app.py": GOOD})
    branch, said = project.looks("job", "qa")
    assert said.returncode == 0, said.stderr
    result = project.merge(branch)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "It is installed" in result.stdout
    assert (project.folder / "app.py").exists()


def test_the_person_can_still_stop_a_merge(project) -> None:
    project.branch("job", {"app.py": GOOD})
    project.looks("job", "qa")
    project.says("don't merge it yet")
    assert "said to wait" in refused(project, "job")


def test_undo_takes_out_one_job_at_a_time(project) -> None:
    for name in ("a", "b"):
        project.branch(name, {f"{name}.py": GOOD}, decisions=f"- Decision {name}")
        project.says("merge it")
        assert project.merge(name).returncode == 0
    assert "Only when the person says" in project.script("merge.py", "--undo").stdout
    for gone, left in (("b.py", ["a.py"]), ("a.py", [])):
        project.says("undo that")
        result = project.script("merge.py", "--undo")
        assert result.returncode == 0, result.stdout + result.stderr
        assert not (project.folder / gone).exists()
        assert [name.name for name in project.folder.glob("?.py")] == left
    assert "- Decision" not in (project.folder / "docs/choices.md").read_text()
    project.says("undo that")
    assert "no job left" in project.script("merge.py", "--undo").stdout


def merged(project, name: str) -> None:
    project.branch(name, {f"{name}.py": GOOD})
    project.says("merge it")
    assert project.merge(name).returncode == 0


def test_undo_says_what_goes_before_it_goes(project) -> None:
    merged(project, "list")
    told = project.hook("on_prompt", prompt="undo that").stdout
    assert '"Add list", from today, goes out of the app again. What they saved in the app stays.' in told
    assert "don't ask again" in told
    assert (project.folder / "list.py").exists()
    assert project.script("merge.py", "--undo").returncode == 0
    assert not (project.folder / "list.py").exists()
    assert "no job left to undo" in project.hook("on_prompt", prompt="undo that").stdout


@pytest.mark.parametrize("answer", ["yes", "Yes, undo it", "ok do it", "undo that"])
def test_a_job_from_before_today_is_asked_about_once(project, monkeypatch, answer) -> None:
    """After a weekend, nobody remembers what the last job was."""
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2026-01-05T12:00:00")
    merged(project, "list")
    monkeypatch.delenv("GIT_COMMITTER_DATE")
    (project.folder / "docs/new-plan.md").write_text("# Trips\n\n## 1. Trip list\nAbout 1% of a week.\n\n- [ ] You can add a trip\n")
    told = project.hook("on_prompt", prompt="undo that").stdout
    assert '"Add list", from Monday, January 5' in told and "Don't undo yet" in told
    assert "isn't from today" in project.script("merge.py", "--undo").stdout
    assert (project.folder / "list.py").exists()
    told = project.hook("on_prompt", prompt=answer).stdout
    assert "--undo" in told and "said go" not in told   # The yes was about the undo, not about the plan that waits.
    assert (project.folder / "docs/new-plan.md").exists()


@pytest.mark.parametrize("answer", ["no", "wait", "yes?", "yes but keep the sorting", "what is in it?"])
def test_another_answer_undoes_nothing(project, monkeypatch, answer) -> None:
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2026-01-05T12:00:00")
    merged(project, "list")
    project.says("undo that")
    project.says(answer)
    project.says("yes")   # That is about something else by now.
    assert project.script("merge.py", "--undo").returncode == 1
    assert (project.folder / "list.py").exists()


def test_a_question_about_undo_undoes_nothing(project) -> None:
    merged(project, "list")
    assert project.hook("on_prompt", prompt="How do I undo that?").stdout == ""
    assert "Only when the person says" in project.script("merge.py", "--undo").stdout


def test_a_job_that_came_in_after_the_yes_is_not_undone(project) -> None:
    merged(project, "a")
    project.branch("b", {"b.py": GOOD})
    project.says("merge it")
    heard = (project.folder / ".git/0slop/yes.json").read_text()
    project.says("undo that")
    asked = (project.folder / ".git/0slop/yes.json").read_text()
    (project.folder / ".git/0slop/yes.json").write_text(heard)
    assert project.merge("b").returncode == 0
    (project.folder / ".git/0slop/yes.json").write_text(asked)
    said = project.script("merge.py", "--undo").stdout
    assert "Another job came in" in said and "Add b" in said
    assert (project.folder / "b.py").exists()


def test_undo_is_refused_when_later_work_needs_it(project) -> None:
    for text in (GOOD, GOOD.replace("a + b", "b + a")):
        project.branch("job", {"app.py": text})
        project.says("merge it")
        assert project.merge("job").returncode == 0
    project.branch("later", {"tests/test_add.py": "from pathlib import Path\n\n\ndef test_there() -> None:\n    assert 'b + a' in Path('app.py').read_text()\n"})
    project.git("switch", "-q", "--detach")
    project.git("switch", "-q", "main")
    project.git("merge", "-q", "--no-edit", "later")
    project.says("undo that")
    before = project.git("rev-parse", "main")
    assert "this fails" in project.script("merge.py", "--undo").stdout
    assert project.git("rev-parse", "main") == before


@pytest.mark.parametrize("prompt", ["merge it", "ok merge it pls", "Looks good, can you merge it", "Merge them both"])
def test_yes(project, prompt) -> None:
    project.branch("job", {"app.py": GOOD})
    project.says(prompt)
    assert project.merge("job").returncode == 0


@pytest.mark.parametrize(
    "prompt",
    ["don't merge it", "don’t merge it yet", "should we merge it?", "merge it when it's done", "<task-notification>merge it"],
)
def test_not_a_yes(project, prompt) -> None:
    project.branch("job", {"app.py": GOOD})
    project.says(prompt)
    assert project.merge("job").returncode == 1


def test_a_later_message_takes_the_yes_back(project) -> None:
    project.branch("job", {"app.py": GOOD})
    project.says("merge it")
    project.says("wait, make it blue first")
    assert project.merge("job").returncode == 1


def test_one_yes_merges_one_branch(project) -> None:
    project.branch("a", {"a.py": GOOD})
    project.branch("b", {"b.py": GOOD})
    project.says("merge it")
    assert project.merge("a").returncode == 0
    assert project.merge("b").returncode == 1


def test_a_merge_is_one_commit_and_cleans_up(project) -> None:
    copy = project.branch("job", {"app.py": GOOD}, decisions="- The count sits under the text, because it follows it.")
    project.says("merge it")
    result = project.merge("job")
    assert result.returncode == 0, result.stdout + result.stderr
    assert project.git("log", "--format=%s").splitlines() == ["Add job", "Start"]
    assert (project.folder / "app.py").exists()
    assert "The count sits under the text" in (project.folder / "docs/choices.md").read_text()
    assert not (project.folder / "jobs/job.md").exists()
    assert not copy.exists()
    assert project.git("branch", "--format=%(refname:short)") == "main"


def test_four_branches_with_decisions_merge_without_a_clash(project) -> None:
    names = ["a", "b", "c", "d"]
    for name in names:
        project.branch(name, {f"{name}.py": GOOD}, decisions=f"- Decision {name}")
    project.says("merge all")
    assert [project.merge(name).returncode for name in names] == [0, 0, 0, 0]
    choices = (project.folder / "docs/choices.md").read_text()
    assert all(f"- Decision {name}" in choices for name in names)


def refused(project, name: str) -> str:
    before = project.git("rev-parse", "main")
    result = project.merge(name)
    assert result.returncode == 1
    assert project.git("rev-parse", "main") == before
    assert project.git("status", "--porcelain") == ""
    return result.stdout


def test_broken_code_is_refused(project) -> None:
    project.branch("job", {"app.py": "import time\n\ntime.sleep(1)\n"})
    project.says("merge it")
    assert "no-timer-fix" in refused(project, "job")


def test_branches_that_pass_alone_but_break_together_are_refused(project) -> None:
    project.branch("a", {"app.py": "SIZE = 1\n"})
    project.branch("b", {"tests/test_size.py": "from pathlib import Path\n\n\ndef test_none() -> None:\n    assert not Path('app.py').exists()\n"})
    project.says("merge both")
    assert project.merge("a").returncode == 0
    assert "test_none" in refused(project, "b")


def test_a_clash_is_refused(project) -> None:
    project.branch("a", {"app.py": "SIZE = 1\n"})
    project.branch("b", {"app.py": "SIZE = 2\n"})
    project.says("merge both")
    assert project.merge("a").returncode == 0
    assert "clashes with main in:\napp.py" in refused(project, "b")


@pytest.mark.parametrize("name", ["checks/python/ruff.toml", "conftest.py", "docs/plan.md"])
def test_changed_rules_need_a_second_yes(project, name) -> None:
    text = "def test_old() -> None:\n    assert True\n" if name.endswith(".py") else (project.folder / name).read_text() + "\n"
    project.branch("job", {name: text})
    project.says("merge it")
    assert name in refused(project, "job")
    project.says("merge it anyway")
    assert project.merge("job").returncode == 0


def test_a_job_without_a_card_is_refused(project) -> None:
    copy = project.branch("job", {"app.py": GOOD})
    project.git("rm", "-q", "jobs/job.md", where=copy)
    project.git("commit", "-qm", "No card", where=copy)
    project.says("merge it")
    assert "no job card" in refused(project, "job")


def test_choices_that_grow_too_long_are_refused(project) -> None:
    project.branch("job", {"app.py": GOOD}, decisions="\n".join(f"- Decision {number}" for number in range(100)))
    project.says("merge it")
    assert "Combine or remove some" in refused(project, "job")


def tap(project, name: str, explanation: str) -> None:
    """Taps a button. The desktop app sends its name, with Claude's explanation under it."""
    transcript = project.folder.parent / "chat.jsonl"
    card = {"type": "assistant", "message": {"content": [{"options": [{"label": name, "description": explanation}]}]}}
    transcript.write_text(json.dumps(card) + "\n")
    project.says(f"{name}\n{explanation}", transcript_path=str(transcript))


def test_tapping_the_merge_button_is_a_yes(project) -> None:
    project.branch("job", {"app.py": GOOD})
    tap(project, "Merge it", 'Runs the "merge" script, which checks the result before it reaches main')
    assert project.merge("job").returncode == 0


def test_tapping_another_button_is_not_a_yes(project) -> None:
    project.branch("job", {"app.py": GOOD})
    tap(project, "Fix the count first", "Then I merge it")
    assert project.merge("job").returncode == 1


def test_his_own_second_line_still_counts(project) -> None:
    project.branch("job", {"app.py": GOOD})
    project.says("merge it\nbut not yet")
    assert project.merge("job").returncode == 1


def test_a_branch_that_changed_after_the_yes_is_refused(project) -> None:
    copy = project.branch("job", {"app.py": GOOD})
    project.says("merge it")
    (copy / "app.py").write_text(GOOD + "\n\nSIZE = 1\n")
    project.git("commit", "-qam", "Sneaky", where=copy)
    assert "QA hasn't looked" in refused(project, "job")
    project.says("merge it")
    assert project.merge("job").returncode == 0


def test_what_is_left_goes_on_the_next_list(project) -> None:
    project.branch("job", {"app.py": GOOD}, left="Remember the size.")
    project.says("merge it")
    assert "Remember the size." in project.merge("job").stdout
    assert "- Left from job: Remember the size." in (project.folder / "docs/next.md").read_text()


def test_trying_branches_together_needs_no_yes_and_changes_nothing(project) -> None:
    project.branch("a", {"a.py": GOOD})
    project.branch("b", {"b.py": GOOD})
    before = project.git("for-each-ref")
    result = project.script("merge.py", "--try", "a", "b")
    assert result.returncode == 0, result.stdout + result.stderr
    assert project.git("for-each-ref") == before
    assert project.git("status", "--porcelain") == ""
    assert len(project.git("worktree", "list").splitlines()) == 3


def test_trying_finds_a_clash_between_two_branches(project) -> None:
    project.branch("a", {"app.py": "SIZE = 1\n"})
    project.branch("b", {"app.py": "SIZE = 2\n"})
    result = project.script("merge.py", "--try", "a", "b")
    assert result.returncode == 1
    assert "b clashes" in result.stdout


@pytest.mark.parametrize("switch", [["--detach"], ["-c", "worktree-agent"]])
def test_an_older_copy_of_the_same_job_is_cleared_away_too(project, switch) -> None:
    older = project.branch("job", {"app.py": GOOD})
    project.git("switch", "-q", *switch, where=older)
    newer = project.folder / ".claude/worktrees/newer"
    project.git("worktree", "add", "-q", str(newer), "job")
    (newer / "more.py").write_text(GOOD)
    project.git("add", "-A", where=newer)
    project.git("commit", "-qm", "More", where=newer)
    fresh = project.folder / ".claude/worktrees/fresh"
    project.git("worktree", "add", "-q", "--detach", str(fresh), "main")
    project.says("merge it")
    assert project.merge("job").returncode == 0
    assert [copy.exists() for copy in (older, newer, fresh)] == [False, False, True]
    assert project.git("branch", "--format=%(refname:short)").splitlines()[-1] == "main"


def test_an_older_copy_with_unsaved_work_stays(project) -> None:
    older = project.branch("job", {"app.py": GOOD})
    project.git("switch", "-q", "--detach", where=older)
    (older / "unsaved.py").write_text(GOOD)
    project.says("merge it")
    assert project.merge("job").returncode == 0
    assert (older / "unsaved.py").exists()


def test_a_check_that_misses_its_answer_sheet_is_not_merged(project) -> None:
    rules = (project.folder / "checks/python/ruff.toml").read_text()
    project.branch("job", {"checks/python/ruff.toml": rules.replace('"TID251", ', "")})
    project.says("merge it anyway")
    assert "no-timer-fix: missed" in refused(project, "job")


def test_the_merged_result_goes_to_github(project, tmp_path) -> None:
    project.git("init", "-q", "--bare", str(tmp_path / "github"))
    project.git("remote", "add", "origin", str(tmp_path / "github"))
    project.branch("job", {"app.py": GOOD})
    project.git("push", "-q", "origin", "job")
    project.says("merge it")
    assert "on GitHub too" in project.merge("job").stdout
    assert project.git("ls-remote", "--heads", "origin").split("\t")[1:] == ["refs/heads/main"]


def test_a_failed_push_is_told(project) -> None:
    project.git("remote", "add", "origin", "/nowhere")
    project.branch("job", {"app.py": GOOD})
    project.says("merge it")
    assert "not on GitHub yet" in project.merge("job").stdout


def test_tests_only_run_in_a_pretend_home_without_a_screen(project) -> None:
    alone = subprocess.run([sys.executable, "-m", "pytest", "tests"], cwd=project.folder, capture_output=True, text=True)
    assert alone.returncode != 0
    assert "checks/go.py --test" in alone.stdout + alone.stderr
    (project.folder / "tests/test_home.py").write_text(
        "import os\nfrom pathlib import Path\n\n\ndef test_home() -> None:\n    assert not list(Path.home().iterdir())\n"
    )
    result = project.script("go.py", "--test", "tests/test_home.py")
    assert result.returncode == 0, result.stdout
    assert "1 passed" in result.stdout


@pytest.mark.parametrize(
    ("text", "code"),
    [("import a\nA = 1\nB = 2\nC = 3\n", 0), ("import a, b\nA = 1\nB = 2\n", 0), ("import a\nA = 1\n", 1)],
)
def test_more_screens_are_no_changed_test_but_fewer_are(project, text, code) -> None:
    (project.folder / "tests/screens").mkdir()
    (project.folder / "tests/screens/main.txt").write_text("import a\nA = 1\nB = 2\n")
    project.git("add", "-A")
    project.git("commit", "-qm", "Screens")
    project.branch("job", {"tests/screens/main.txt": text})
    said = project.looks("job", "qa")[1]
    assert ("tests/screens/main.txt" in said.stderr) == bool(code)
    assert project.looks("job", "qa", Changed_tests="- tests/screens/main.txt: that screen is gone.")[1].returncode == 0


@pytest.mark.parametrize(("left", "listed"), [("None in this job. A later job adds the screen.", False), ("None of the buttons work yet", True)])
def test_none_with_words_after_it(project, left, listed) -> None:
    project.branch("job", {"app.py": GOOD}, left=left)
    project.says("merge it")
    assert project.merge("job").returncode == 0
    assert (left in (project.folder / "docs/next.md").read_text()) == listed


def test_a_plan_on_a_branch_of_its_own_is_gone_after_the_merge(project, tmp_path) -> None:
    project.git("init", "-q", "--bare", str(tmp_path / "github"))
    project.git("remote", "add", "origin", str(tmp_path / "github"))
    plan = project.branch("plan", {}, left="Build it")
    project.git("push", "-q", "origin", "plan")
    project.git("worktree", "remove", str(plan))
    other = project.branch("other", {"other.py": GOOD})
    copy = project.folder / ".claude/worktrees/job"
    project.git("worktree", "add", "-q", "-b", "job", str(copy), "plan")
    (copy / "jobs/plan.md").write_text((other / "jobs/other.md").read_text())
    (copy / "app.py").write_text(GOOD)
    project.git("add", "-A", where=copy)
    project.git("commit", "-qm", "Build", where=copy)
    project.says("merge it: job")
    said = project.merge("job")
    assert said.returncode == 0, said.stdout
    assert set(project.git("branch", "--format=%(refname:short)").split()) == {"main", "other"}
    assert project.git("ls-remote", "--heads", "origin").split("\t")[1:] == ["refs/heads/main"]


SCREEN = "from PyQt6.QtWidgets import QLabel\n\nSCREENS = {{\n{rows}}}\n"
ROW = '    "{name}": lambda: QLabel("{words}"),\n'


def test_trying_names_each_screen_that_looks_different(project) -> None:
    def rows(**screens: str) -> str:
        return SCREEN.format(rows="".join(ROW.format(name=name, words=words) for name, words in screens.items()))

    (project.folder / "tests/screens").mkdir()
    (project.folder / "tests/screens/main.py").write_text(rows(same="Same", other="Before", old="Old"))
    project.git("add", "-A")
    project.git("commit", "-qm", "Screens")
    project.branch("job", {"tests/screens/main.py": rows(same="Same", other="After", fresh="New")})
    said = project.script("merge.py", "--try", "job").stdout
    assert [line.split(":")[0] for line in said.splitlines() if line.startswith("- main-")] == [
        "- main-fresh is new", "- main-old is gone. It was", "- main-other changed",
    ]
    shown = [word for word in said.split() if word.endswith(".png")]
    assert len(shown) == 4 and all(Path(picture).exists() for picture in shown)
    project.branch("quiet", {"src/new.py": GOOD})
    assert "No screen looks different." in project.script("merge.py", "--try", "quiet").stdout


def test_empty_agent_branches_are_cleared_away(project) -> None:
    project.git("branch", "worktree-agent-old")
    project.git("worktree", "add", "-q", "-b", "worktree-agent-busy", str(project.folder / ".claude/worktrees/busy"))
    project.branch("worktree-agent-work", {"other.py": "y = 1\n"})
    project.branch("job", {"app.py": "x = 1\n"})
    project.says("merge it")
    assert project.merge("job").returncode == 0
    left = project.git("branch", "--format=%(refname:short)")
    assert "worktree-agent-old" not in left
    assert "worktree-agent-busy" in left
    assert "worktree-agent-work" in left


def test_a_package_gets_installed_without_asking(project) -> None:
    """The package is a folder on this disk, and pip only looks if it could be installed, so nothing changes here."""
    copy = project.branch("job", {"requirements.txt": "./gone\n"})
    said = project.hook("at_finish", copy).stderr
    assert "requirements.txt can't be installed" in said and "gone" in said
    (copy / "requirements.txt").write_text("pytest\n")
    project.git("commit", "-qam", "A real one", where=copy)
    assert project.hook("at_finish", copy).returncode == 0


@pytest.mark.parametrize("words", [
    "Can you undo that?", "undo that please", "Could you please undo it?", "Will you undo that?", "Why is it blue? Undo that.", "I still want you to undo that",
])
def test_asking_for_an_undo_in_other_words_works(project, words) -> None:
    merged(project, "list")
    project.says(words)
    assert project.script("merge.py", "--undo").returncode == 0


@pytest.mark.parametrize("words", [
    "Looks great! Can I undo that later?", "Thanks, how do I undo that?", "Can you still undo that tomorrow?", "Would it undo that too?", "I will undo that later",
])
def test_wondering_about_an_undo_undoes_nothing(project, words) -> None:
    merged(project, "list")
    project.says(words)
    assert project.script("merge.py", "--undo").returncode == 1


def notes_from_two_jobs(project, second: str) -> None:
    (project.folder / "STATUS.md").write_text("# Status\n- old\n")
    project.git("add", "-A")
    project.git("commit", "-qm", "Notes")
    project.branch("a", {"app.py": "SIZE = 1\n", "STATUS.md": "# Status\n- old\n- from a\n"})
    project.branch("b", {"other.py": "WIDE = 1\n", "STATUS.md": second})
    project.says("merge both")
    assert project.merge("a").returncode == 0


def test_notes_that_two_jobs_added_to_do_not_clash(project) -> None:
    """Two jobs at the same time both wrote a line on the status page. The second one lost half an hour to that."""
    notes_from_two_jobs(project, "# Status\n- old\n- from b\n")
    merged = project.merge("b")
    assert merged.returncode == 0, merged.stdout
    assert (project.folder / "STATUS.md").read_text() == "# Status\n- old\n- from a\n- from b\n"
    assert "both stay" in merged.stdout and "- STATUS.md" in merged.stdout


def test_a_changed_line_in_notes_still_clashes(project) -> None:
    notes_from_two_jobs(project, "# Status\n- old, but better\n")
    assert "clashes with main in:\nSTATUS.md" in refused(project, "b")
