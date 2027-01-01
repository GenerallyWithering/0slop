import os
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "update-project"))
import update  # noqa: E402


def git(folder: Path, *command: str) -> str:
    return subprocess.run(["git", *command], cwd=folder, capture_output=True, text=True, check=True).stdout.strip()


def save(folder: Path, files: dict[str, str | None], title: str) -> str:
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).unlink() if text is None else (folder / name).write_text(text)
    git(folder, "add", "-A")
    git(folder, "commit", "-qm", title)
    return git(folder, "rev-parse", "HEAD")


@pytest.fixture
def kit(tmp_path, monkeypatch) -> Path:
    """A tiny kit with an old and a new version. The project has the old one."""
    kit = tmp_path / "kit"
    kit.mkdir()
    git(kit, "init", "-q", "-b", "main")
    monkeypatch.setattr(update, "KIT", kit)
    monkeypatch.setattr(update, "prove", lambda folder: None)
    return kit


OLD = {"checks/run.py": "old\n", "checks/rules.toml": "a\nb\nc\nd\ne\n", "gone.py": "x\n", "docs/choices.md": "# Decisions\n"}
NEW = {"checks/run.py": "new\n", "checks/rules.toml": "a\nb\nc\nd\ne\nfrom the kit\n", "gone.py": None, "added.py": "y\n",
       "docs/choices.md": "# Changed heading\n"}


def two_versions(kit: Path, folder: Path, **own: str) -> None:
    first = save(kit, {f"project/{name}": text for name, text in OLD.items()}, "First")
    save(kit, {f"project/{name}": text for name, text in NEW.items()}, "A better rule")
    folder.mkdir()
    git(folder, "init", "-q", "-b", "main")
    save(folder, {**OLD, ".claude/kit-version": first + "\n", "src/app.py": "mine\n"}, "Start")
    if own:
        save(folder, own, "Their own changes")


def test_new_kit_files_arrive_and_his_own_stay(kit, tmp_path) -> None:
    folder = tmp_path / "app"
    two_versions(kit, folder, **{"docs/choices.md": "# Decisions\n- blue\n", "checks/rules.toml": "theirs\na\nb\nc\nd\ne\n"})
    said = update.update(folder, [], [])
    assert "- A better rule" in said
    read = {name: (folder / name).read_text() for name in ("checks/run.py", "checks/rules.toml", "added.py", "docs/choices.md", "src/app.py")}
    assert read == {
        "checks/run.py": "new\n",
        "checks/rules.toml": "theirs\na\nb\nc\nd\ne\nfrom the kit\n",
        "added.py": "y\n",
        "docs/choices.md": "# Decisions\n- blue\n",
        "src/app.py": "mine\n",
    }
    assert not (folder / "gone.py").exists()
    assert git(folder, "status", "--porcelain") == ""
    assert "already" in update.update(folder, [], [])


def test_a_real_plan_stays_when_the_kit_has_another_empty_one(kit, tmp_path) -> None:
    folder = tmp_path / "app"
    first = save(kit, {f"project/{name}": text for name, text in {**OLD, "docs/plan.md": "# No plan\n", "docs/next.md": "# Next\n"}.items()}, "First")
    save(kit, {"project/checks/run.py": "new\n", "project/docs/plan.md": "# There is no plan\n", "project/docs/next.md": "# Later\n"}, "Other words")
    folder.mkdir()
    git(folder, "init", "-q", "-b", "main")
    save(folder, {**OLD, ".claude/kit-version": first + "\n", "docs/plan.md": "# Teas\n", "docs/next.md": "# Next\n- blue\n"}, "Start")
    update.update(folder, [], [])
    kept = [(folder / name).read_text() for name in ("docs/plan.md", "docs/next.md", "checks/run.py")]
    assert kept == ["# Teas\n", "# Next\n- blue\n", "new\n"]


def test_other_line_ends_on_windows_are_no_change(kit, tmp_path, monkeypatch) -> None:
    """git on Windows writes other line ends, and then every file of the kit looked changed."""
    folder = tmp_path / "app"
    two_versions(kit, folder)
    for name in ("checks/run.py", "checks/rules.toml", "gone.py"):
        (folder / name).write_bytes((folder / name).read_bytes().replace(b"\n", b"\r\n"))
    git(folder, "commit", "-qam", "Other line ends")
    monkeypatch.setattr(update.computer, "WINDOWS", True)
    assert "A better rule" in update.update(folder, [], [])
    assert (folder / "checks/run.py").read_bytes() == b"new\n" and not (folder / "gone.py").exists()


def test_a_clash_changes_nothing_until_he_picks(kit, tmp_path) -> None:
    folder = tmp_path / "app"
    two_versions(kit, folder, **{"checks/run.py": "theirs\n", "gone.py": "theirs\n"})
    before = git(folder, "rev-parse", "HEAD")
    with pytest.raises(update.Stopped, match="checks/run.py\ngone.py"):
        update.update(folder, [], [])
    assert (git(folder, "rev-parse", "HEAD"), git(folder, "status", "--porcelain")) == (before, "")
    assert not (folder / "added.py").exists()
    update.update(folder, ["checks/run.py"], ["gone.py"])
    assert (folder / "checks/run.py").read_text() == "theirs\n"
    assert not (folder / "gone.py").exists()


def test_a_project_that_fails_with_the_new_kit_goes_back(kit, tmp_path, monkeypatch) -> None:
    folder = tmp_path / "app"
    two_versions(kit, folder)

    def fail(folder: Path) -> None:
        raise update.Stopped("a test fails")

    monkeypatch.setattr(update, "prove", fail)
    with pytest.raises(update.Stopped, match="a test fails"):
        update.update(folder, [], [])
    assert (folder / "checks/run.py").read_text() == "old\n"
    assert not (folder / "added.py").exists()


def test_unsaved_work_stops_it(kit, tmp_path) -> None:
    folder = tmp_path / "app"
    two_versions(kit, folder)
    (folder / "src/app.py").write_text("half done\n")
    with pytest.raises(update.Stopped, match="src/app.py"):
        update.update(folder, [], [])
    assert (folder / "src/app.py").read_text() == "half done\n"


@pytest.mark.parametrize(("lock", "waits"), [("claude agent a1 (pid {alive})", True), ("claude agent a1 (pid {gone})", False), ("by hand", True)])
def test_it_waits_while_an_agent_is_working(kit, tmp_path, lock, waits) -> None:
    folder = tmp_path / "app"
    two_versions(kit, folder)
    over = subprocess.Popen(["true"])
    over.wait()
    git(folder, "worktree", "add", "-q", "-b", "job", str(tmp_path / "agent"))
    git(folder, "worktree", "lock", "--reason", lock.format(alive=os.getpid(), gone=over.pid), str(tmp_path / "agent"))
    if waits:
        with pytest.raises(update.Stopped, match="Agents are working"):
            update.update(folder, [], [])
        assert (folder / "checks/run.py").read_text() == "old\n"
        git(folder, "worktree", "unlock", str(tmp_path / "agent"))
    assert "A better rule" in update.update(folder, [], [])


@pytest.mark.parametrize("name", ["docs/new-plan.md", "notes.txt"])
def test_it_names_what_is_not_saved(kit, tmp_path, name) -> None:
    folder = tmp_path / "app"
    two_versions(kit, folder)
    (folder / name).write_text("x\n")
    with pytest.raises(update.Stopped, match=name):
        update.update(folder, [], [])
    assert (folder / name).exists()


def test_notes_from_the_old_name_come_along(kit, tmp_path) -> None:
    folder = tmp_path / "app"
    two_versions(kit, folder)
    (folder / ".git/g-kit").mkdir()
    (folder / ".git/g-kit/can-wait.json").write_text("[1]")
    update.update(folder, [], [])
    assert (folder / ".git/0slop/can-wait.json").read_text() == "[1]"
    assert not (folder / ".git/g-kit").exists()


def test_a_stop_halfway_puts_the_kit_back_and_leaves_other_work(kit, tmp_path, monkeypatch) -> None:
    folder = tmp_path / "app"
    two_versions(kit, folder)

    def stopped(folder: Path) -> None:
        (folder / "src/app.py").write_text("written meanwhile\n")
        raise KeyboardInterrupt

    monkeypatch.setattr(update, "prove", stopped)
    with pytest.raises(KeyboardInterrupt):
        update.update(folder, [], [])
    assert (folder / "checks/run.py").read_text() == "old\n" and (folder / "gone.py").exists()
    assert not (folder / "added.py").exists()
    assert (folder / "src/app.py").read_text() == "written meanwhile\n"
    assert git(folder, "diff", "--name-only") == "src/app.py"


def test_after_a_power_cut_the_next_update_starts_clean(kit, tmp_path, monkeypatch) -> None:
    folder = tmp_path / "app"
    two_versions(kit, folder)
    real = update.put_back
    with monkeypatch.context() as cut:
        cut.setattr(update, "put_back", lambda folder: None)
        cut.setattr(update, "prove", lambda folder: (_ for _ in ()).throw(KeyboardInterrupt))
        with pytest.raises(KeyboardInterrupt):
            update.update(folder, [], [])
    assert (folder / "checks/run.py").read_text() == "new\n" and update.put_back is real
    assert "A better rule" in update.update(folder, [], [])
    assert git(folder, "status", "--porcelain") == "" and not (folder / update.HALFWAY).exists()


def test_work_written_during_the_tests_is_not_in_the_update(kit, tmp_path, monkeypatch) -> None:
    folder = tmp_path / "app"
    two_versions(kit, folder)
    monkeypatch.setattr(update, "prove", lambda folder: (folder / "src/app.py").write_text("written meanwhile\n"))
    update.update(folder, [], [])
    assert git(folder, "show", "HEAD:src/app.py") == "mine"
    assert git(folder, "diff", "--name-only") == "src/app.py"
