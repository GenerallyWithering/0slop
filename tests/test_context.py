import json


def context(project, event: str = "SessionStart", source: str = "compact") -> str:
    result = project.hook("load_context", hook_event_name=event, source=source)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]


def test_open_jobs_and_decisions_are_loaded(project) -> None:
    copy = project.branch("job", {"app.py": "x = 1\n"}, decisions="- Blue, because it matches the Mac.")
    text = context(project)
    assert "Open job on job: jobs/job.md" in text
    assert "Blue, because it matches" in text
    assert str(copy) in text


def test_unsaved_card_wins_over_the_committed_one(project) -> None:
    copy = project.branch("job", {"app.py": "x = 1\n"})
    (copy / "jobs/job.md").write_text("# Newer card\n")
    text = context(project)
    assert "Newer card" in text
    assert "It works." not in text


def test_a_job_is_found_after_its_copy_is_gone(project) -> None:
    copy = project.branch("job", {"app.py": "x = 1\n"})
    project.git("worktree", "remove", "--force", str(copy))
    assert "It works." in context(project)


def test_long_context_stays_under_the_limit(project) -> None:
    project.branch("job", {"app.py": "x = 1\n"}, decisions="- long\n" * 5000)
    text = context(project)
    assert len(text) < 10_000
    assert "This was cut off" in text


def test_now_lists_open_jobs_after_a_finish(project) -> None:
    project.branch("job", {"app.py": "x = 1\n"})
    project.hook("at_finish")
    assert "- job: jobs/job.md" in (project.folder / "NOW.md").read_text()
