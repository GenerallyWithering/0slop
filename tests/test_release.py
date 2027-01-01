"""A project that releases in its own way: its own lock on main, and a commit of its own there."""

import json
import os
import subprocess

import pytest
from test_existing import added, git, hook, old, proven, run, write  # noqa: F401

RELEASE = ("python3", ".0slop/checks/merge.py", "--release")
LOCK = '''#!/bin/sh
while read -r _ commit ref _; do
  [ "$ref" != refs/heads/main ] || [ "$TRIPS_RELEASE_OK" = "$commit" ] || { echo "main is locked"; exit 1; }
done
'''
OWN_WAY = '''commit=$(git commit-tree "$RELEASE_COMMIT^{tree}" -p origin/main -m "Release") || exit 1
TRIPS_RELEASE_OK=$commit git push -q origin "$commit:refs/heads/main" && echo "Version 2 is out"
'''


@pytest.fixture
def locked(proven, tmp_path):  # noqa: F811
    """On GitHub, with a lock before every push, and an earlier release that is a commit of its own."""
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(tmp_path / "github.git")], check=True)
    git(proven, "remote", "add", "origin", str(tmp_path / "github.git"))
    first = git(proven, "commit-tree", "main^{tree}", "-p", "main", "-m", "Release 1")
    git(proven, "push", "-q", "origin", f"{first}:refs/heads/main")
    lock = proven / git(proven, "rev-parse", "--git-path", "hooks/pre-push")
    lock.parent.mkdir(exist_ok=True)
    lock.write_text(LOCK)
    lock.chmod(0o755)
    write(proven, {"app/new.py": "X = 1\n"})
    git(proven, "add", "-A")
    git(proven, "commit", "-qm", "Something new")
    return proven


def on_main(folder) -> str:
    return git(folder, "ls-remote", "origin", "refs/heads/main").split()[0]


def their_way(folder, script: str) -> None:
    settings = folder / ".0slop/project.json"
    settings.write_text(settings.read_text().replace('"release_with": ""', '"release_with": "sh .0slop/release.sh"'))
    write(folder, {".0slop/release.sh": script})


def test_without_its_own_way_nothing_moves_and_it_says_what_is_missing(locked) -> None:
    before = on_main(locked)
    hook(locked, "on_prompt", prompt="release it")
    assert "release_with" in run(locked, *RELEASE).stdout
    assert on_main(locked) == before


def test_its_own_way_goes_through_its_own_lock(locked) -> None:
    their_way(locked, OWN_WAY)
    assert "Only when" in run(locked, *RELEASE).stdout
    hook(locked, "on_prompt", prompt="release it")
    said = run(locked, *RELEASE).stdout
    assert "Version 2 is out" in said and said.startswith("Released to main"), said
    assert git(locked, "rev-parse", "origin/main^{tree}") == git(locked, "rev-parse", "daily^{tree}")
    hook(locked, "on_prompt", prompt="release it")
    assert "released already" in run(locked, *RELEASE).stdout


@pytest.mark.parametrize("command", ["RELEASE_COMMIT=$(git rev-parse daily) sh .0slop/release.sh", "export RELEASE_COMMIT=1; sh .0slop/release.sh"])
def test_nobody_starts_its_own_way_by_hand(locked, command) -> None:
    said = hook(locked, "protect_checks", tool_name="Bash", tool_input={"command": command}, cwd=str(locked))
    assert said.returncode == 2 and "release it" in said.stderr


@pytest.mark.parametrize("script", ["echo It is out\n", OWN_WAY.replace("TRIPS_RELEASE_OK=$commit ", "")])
def test_a_release_that_did_not_reach_people_is_not_done(locked, script) -> None:
    their_way(locked, script)
    before = on_main(locked)
    hook(locked, "on_prompt", prompt="release it")
    said = run(locked, *RELEASE)
    assert said.returncode == 1 and "still what it was" in said.stdout
    assert on_main(locked) == before


def test_looking_sees_the_lock_and_the_other_chat(locked, tmp_path, monkeypatch) -> None:
    import add

    git(locked, "fetch", "-q", "origin")
    git(locked, "remote", "set-head", "origin", "main")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    chats = tmp_path / "claude/projects" / "".join(one if one.isascii() and one.isalnum() else "-" for one in str(locked))
    chats.mkdir(parents=True)
    (chats / "one.jsonl").write_text("{}")
    seen = add.look(locked)
    assert "pre-push runs before every push" in seen and "origin/main has commits that this branch doesn't have" in seen
    assert "Other chats here: None" in seen
    (chats / "two.jsonl").write_text("{}")
    (chats / "old.jsonl").write_text("{}")
    os.utime(chats / "old.jsonl", (1, 1))
    assert "2 chats worked here" in add.look(locked)


@pytest.mark.parametrize(
    ("words", "counts"),
    [
        ("release it", True),
        ("Release 0.7.4", True),
        ("ok, release v0.7.4 now please.", True),
        ("Looks good. Release version 0.7.4!", True),
        ("just fucking relese it", True),
        ("realease it NOW", True),
        ("resale it", False),
        ("release 0.7.4 is broken on the other computer", False),
        ("The last release 0.7.4", False),
        ("release 0.7.4?", False),
        ("don't release 0.7.4", False),
        ("release 0.7.4 when the tests pass", False),
        ("release 0.7.4. wait", False),
        ("release 7 files", False),
        ('Send daily to GitHub. Nothing goes to main unless I say "release it".', False),
    ],
)
def test_a_version_number_says_release_too(locked, words, counts) -> None:
    hook(locked, "on_prompt", prompt=words)
    notes = locked / ".git/0slop/yes.json"
    kind = json.loads(notes.read_text()).get("kind") if notes.exists() else None
    assert (kind == "release") is counts


def test_a_yes_to_a_release_stays_when_they_write_something_else(locked) -> None:
    """The version wasn't merged yet, they wrote one more message, and their yes was gone."""
    their_way(locked, OWN_WAY)
    git(locked, "branch", "job/late", "daily~1")
    write(locked, {"app/late.py": "Y = 1\n"})
    said = hook(locked, "on_prompt", prompt="relese it").stdout
    assert "counts for the next release" in said
    hook(locked, "on_prompt", prompt="how long does this take? i want it done")
    (locked / "app/late.py").unlink()
    assert "Version 2 is out" in run(locked, *RELEASE).stdout
    write(locked, {"app/again.py": "Z = 1\n"})
    git(locked, "add", "-A")
    git(locked, "commit", "-qm", "Newer")
    assert "Only when" in run(locked, *RELEASE).stdout   # One yes is for one release.


@pytest.mark.parametrize("words", ["wait", "no", "don't", "stop", "not yet", "undo that"])
def test_a_yes_to_a_release_can_be_taken_back(locked, words) -> None:
    their_way(locked, OWN_WAY)
    hook(locked, "on_prompt", prompt="release it")
    hook(locked, "on_prompt", prompt=words)
    assert "Only when" in run(locked, *RELEASE).stdout


def test_a_yes_to_a_release_is_old_the_next_day(locked) -> None:
    their_way(locked, OWN_WAY)
    hook(locked, "on_prompt", prompt="release it")
    (locked / ".git/0slop/release.json").write_text('{"said": 1000}')
    assert "Only when" in run(locked, *RELEASE).stdout


def test_claude_hears_what_is_in_the_way_and_when_words_do_not_count(locked) -> None:
    git(locked, "switch", "-qc", "job/open")
    write(locked, {"app/open.py": "Y = 1\n"})
    git(locked, "add", "-A")
    git(locked, "commit", "-qm", "Open")
    git(locked, "switch", "-q", "daily")
    assert "Not merged yet, so not in this release: job/open" in hook(locked, "on_prompt", prompt="release it").stdout
    hook(locked, "on_prompt", prompt="wait")
    assert "don't count" in hook(locked, "on_prompt", prompt="this release needs to be done").stdout
    assert hook(locked, "on_prompt", prompt="what is the weather").stdout == ""
