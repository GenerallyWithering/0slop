"""Nothing that can't come back is deleted without the person. What can come back never stops anyone."""

import json
import shutil
import subprocess

import pytest


@pytest.fixture
def home(project, tmp_path, monkeypatch):
    """A home folder with documents, and the project in it. Not under a temporary folder, because those may be emptied."""
    import tempfile
    from pathlib import Path

    place = Path(tempfile.mkdtemp(dir=Path(__file__).parent, prefix=".home-")).resolve()
    (place / "Documents").mkdir()
    (place / "Documents/letter.txt").write_text("Dear")
    shutil.move(str(project.folder), str(place / "app"))
    project.folder = place / "app"
    (project.folder / "src").mkdir(exist_ok=True)
    (project.folder / "src/saved.py").write_text("A = 1\n")
    project.git("add", "-A")
    project.git("commit", "-qm", "Saved")
    monkeypatch.setenv("HOME", str(place))
    (place / ".gitconfig").write_text("[user]\nname = A\nemail = a@b.c\n")
    yield project
    shutil.rmtree(place)


def asks(project, command: str, where=None, **event) -> str:
    """What the person is asked, or what an agent hears."""
    said = project.hook("protect_checks", where=where, tool_name="Bash", tool_input={"command": command}, **event)
    if said.returncode:
        assert said.returncode == 2, said.stderr
        return said.stderr
    if not said.stdout:
        return ""
    told = json.loads(said.stdout)["hookSpecificOutput"]
    assert told["permissionDecision"] == "ask" and told["hookEventName"] == "PreToolUse"
    return told["permissionDecisionReason"]


@pytest.mark.parametrize("command", [
    "rm -rf ~/Documents",
    "rm -rf \"$HOME/Documents\"",
    "rm -rf ${HOME}/Documents/*",
    "cd ~ && rm -rf Documents",
    "cd .. ; rm -r Documents",
    "sudo rm -rf ../Documents",
    "bash -c 'rm -rf ~/Documents'",
    "eval 'rm -rf ~/Documents'",
    "X=~/Documents; rm -rf $X",
    "rm -rf $UNKNOWN/",
    "echo $(rm -rf ~/Documents)",
    "echo \"it's $(rm -rf ~/Documents) isn't\"",
    "echo \"`rm -rf ~/Documents`\"",
    "ls 2>/dev/null; rm -rf ~/Documents",
    "ls >/dev/null 2>&1; rm -rf ~/Documents",
    "ls 2>/dev/null&&rm -rf ~/Documents",
    "ls &>/dev/null; rm -rf ~/Documents",
    "ls >\"/tmp/a b\";rm -rf ~/Documents",
    "ls >>/tmp/a|xargs rm",
    "(ls 2>/dev/null); git reset --hard",
    "git fetch 2>/dev/null; git checkout -- src/saved.py",
    "ls && /bin/rm ~/Documents/letter.txt",
    "find ~/Documents -name '*.txt' -delete",
    "find ~/Documents -type f -exec rm {} \\;",
    "ls ~/Documents | xargs rm",
    "rsync -a --delete src/ ~/Documents/",
    "rm -rf .",
    "rm new.txt",
    "rm -rf *",
    "git reset --hard",
    "git reset --hard HEAD~1",
    "git -C . reset --hard",
    "git checkout .",
    "git checkout -- src/saved.py",
    "git checkout -f main",
    "git restore src/saved.py",
    "git restore .",
    "git switch --discard-changes main",
    "git clean -fd",
    "git clean -fdx",
    "git stash drop",
    "git stash clear",
    "git branch -D old",
    "git reflog expire --expire=now --all",
    "sqlite3 trips.db 'DROP TABLE trips'",
    "psql app -c 'delete from users'",
    "python3 - <<'EOF'\nimport sqlite3\nsqlite3.connect('trips.db').execute('DROP TABLE trips')\nEOF",
    "python3 -c \"import shutil; shutil.rmtree('data')\"",
    "npx prisma migrate reset --force",
    "docker compose down -v",
    "gh repo delete a/b --yes",
    "gh api -X DELETE repos/a/b",
])
def test_the_person_is_asked_first(home, command) -> None:
    (home.folder / "src/saved.py").write_text("A = 2\n")
    (home.folder / "new.txt").write_text("not saved")
    home.git("branch", "old")
    home.git("switch", "-q", "old")
    home.git("commit", "-q", "--allow-empty", "-m", "Only here")
    home.git("switch", "-q", "main")
    assert "This deletes for good: " in asks(home, command)
    assert "Blocked. This deletes for good: " in asks(home, command, agent_id="a1")
    assert "Blocked. This deletes for good: " in asks(home, command, permission_mode="bypassPermissions")


@pytest.mark.parametrize("command", [
    "rm -rf /tmp/abc",
    "place=$(mktemp -d); rm -rf \"$place\"",
    "P=/tmp/a; rm -rf $P/b",
    "rm -rf node_modules dist .pytest_cache src/__pycache__",
    "rm src/saved.py",
    "git rm -q src/saved.py",
    "rm not-there.txt",
    "git reset --hard",
    "git checkout -- src/saved.py",
    "git restore --staged src/saved.py",
    "git restore .",
    "git checkout main -- not-there.txt",
    "git clean -fd",
    "git clean -nfd",
    "git checkout -b job/new",
    "git switch main",
    "git branch -D merged",
    "git branch -D job/tried",
    "git stash",
    "git log --grep='drop table'",
    "grep -rn 'DROP TABLE' src",
    "echo 'rm -rf ~/Documents'",
    "echo 'use $(rm -rf ~/Documents)'",
    "ls 2>/dev/null; rm -rf /tmp/abc",
    "git log > /tmp/log 2>&1; git status",
    "cat > /tmp/note.md <<'EOF'\nrm -rf ~/Documents\nDROP TABLE trips\nEOF",
    "sqlite3 /tmp/try.db 'DROP TABLE trips'",
    "python3 -c \"import tempfile, shutil; shutil.rmtree(tempfile.mkdtemp())\"",
    "ls ~/Documents",
    "find src -name '*.py'",
])
def test_what_can_come_back_stops_nobody(home, command) -> None:
    home.git("branch", "merged")
    home.git("branch", "job/tried")
    assert asks(home, command) == ""


@pytest.mark.parametrize(("command", "fine"), [
    ("git reset --hard", True),
    ("git checkout -- .", True),
    ("git clean -fd", True),
    ("rm -rf new.txt src", True),
    ("rm -rf ~/Documents", False),
    ("rm -rf ../../..", False),
    ("rm -rf ..", False),
    ("git stash clear", False),
    ("git push --force origin other", False),
    ("git push origin --delete other", False),
    ("git push origin :other", False),
    ("git push --force-with-lease origin job/tried", True),
    ("git push origin --delete job/tried", True),
])
def test_an_agent_does_what_it_wants_in_its_own_copy_only(home, command, fine) -> None:
    copy = home.branch("job", {"app.py": "x = 1\n"})
    (copy / "new.txt").write_text("x")
    (copy / "app.py").write_text("x = 2\n")
    (home.folder / "new.txt").write_text("x")
    assert (asks(home, command, where=copy, agent_id="a1") == "") is fine


def test_it_says_what_would_be_gone(home) -> None:
    (home.folder / "src/saved.py").write_text("A = 2\n")
    assert "changes that aren't saved in git yet, like src/saved.py" in asks(home, "git reset --hard")
    assert "~/Documents" in asks(home, "rm -rf ~/Documents") or "Documents" in asks(home, "rm -rf ~/Documents")
    assert subprocess.run(["ls", str(home.folder.parent / "Documents")], capture_output=True, text=True).stdout == "letter.txt\n"
