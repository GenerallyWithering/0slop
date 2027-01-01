"""Puts the newest kit in a project that already has one. The app and everything the person decided stay.

    python3 update.py FOLDER
    python3 update.py FOLDER --keep FILE...     when both changed the same lines, keep the project's version of these
    python3 update.py FOLDER --take FILE...     or take the kit's version of these
"""

from __future__ import annotations

import argparse
import json
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "project/checks"))
import computer

THEIR_OWN = ["checks/exceptions.toml", "checks/blocking.toml", "docs/choices.md", "docs/feature-map.md", "docs/plan.md", "docs/next.md"]
VERSION = ".claude/kit-version"
# While an update is being tested: which files it writes. Still there means it was cut off, by closing the chat or the computer.
HALFWAY = ".git/0slop/update-halfway.json"


class Stopped(Exception):
    pass


def git(where: Path, *command: str) -> str:
    ran = subprocess.run(["git", *command], cwd=where, capture_output=True, text=True)
    if ran.returncode:
        raise Stopped(f"git {' '.join(command)} failed:\n{ran.stderr}")
    return ran.stdout.strip()


def kit_files(version: str) -> dict[str, tuple[str, bytes]]:
    """Every file of the kit at that version: if it can be run, and what is in it."""
    files = {}
    for line in git(KIT, "ls-tree", "-r", version, "project/").splitlines():
        about, path = line.split("\t")
        mode, _, number = about.split()
        name = path.removeprefix("project/")
        if name not in THEIR_OWN:
            files[name] = (mode, subprocess.run(["git", "cat-file", "blob", number], cwd=KIT, capture_output=True, check=True).stdout)
    return files


def combine(mine: bytes, old: bytes, new: bytes) -> bytes | None:
    """The kit's changes on top of the project's changes, or None when both changed the same lines."""
    with tempfile.TemporaryDirectory() as place:
        names = []
        for number, text in enumerate((mine, old, new)):
            names.append(f"{place}/{number}")
            Path(names[-1]).write_bytes(text)
        ran = subprocess.run(["git", "merge-file", "-p", *names], capture_output=True)
    return ran.stdout if ran.returncode == 0 else None


def put_in(folder: Path, old: dict, new: dict, keep: list[str], take: list[str]) -> list[str]:
    """Writes the new kit and returns the files that clash."""
    clashes = []
    for name, (mode, text) in new.items():
        target = folder / name
        mine = computer.text_in(target) if target.exists() else None
        before = old.get(name, (mode, mine if not old else b""))[1]
        if name in keep:
            continue
        if mine not in (None, text, before) and name not in take:
            text = combine(mine, before, text)
            if text is None:
                clashes.append(name)
                continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text)
        target.chmod(0o755 if mode == "100755" else 0o644)
    for name, (_, text) in old.items():
        target = folder / name
        if name in new or name in keep or not target.exists():
            continue
        if computer.text_in(target) == text or name in take:
            target.unlink()
        else:
            clashes.append(name)
    return clashes


def put_back(folder: Path) -> None:
    """Only the kit's own files. The tests take a while, and somebody may have written something else meanwhile."""
    halfway = folder / HALFWAY
    if not halfway.exists():
        return
    files = json.loads(halfway.read_text())
    tracked = set(git(folder, "ls-files", "-z").split("\0"))
    there = [name for name in files["names"] if name in tracked]
    for start in range(0, len(there), 100):
        git(folder, "checkout", "--quiet", "HEAD", "--", *there[start : start + 100])
    for name in files["created"]:
        if name not in tracked:
            (folder / name).unlink(missing_ok=True)
    halfway.unlink()


def save(folder: Path) -> None:
    """Commits the kit's files, and leaves everything else that changed meanwhile."""
    names = {*json.loads((folder / HALFWAY).read_text())["names"], "package-lock.json"}
    changed = set(git(folder, "ls-files", "-z", "--modified", "--others", "--exclude-standard").split("\0"))
    mine = sorted(names & changed)
    git(folder, "add", "--all", "--", *mine)
    git(folder, "commit", "--quiet", "-m", "Update the kit", "--", *mine)
    (folder / HALFWAY).unlink()


def prove(folder: Path) -> None:
    python = str(computer.python(folder))
    for command in ([sys.executable, "checks/install.py"], [python, "checks/check_the_checks.py"], [python, "checks/go.py"]):
        ran = subprocess.run(command, cwd=folder, capture_output=True, text=True)
        if ran.returncode:
            raise Stopped(f"The project fails with the new kit:\n{ran.stdout}{ran.stderr}")


def update(folder: Path, keep: list[str], take: list[str]) -> str:
    if not (folder / "checks/run.py").exists():
        raise Stopped(f"{folder} has no kit in it.")
    if git(folder, "branch", "--show-current") != "main":
        raise Stopped(f"{folder} has to be on main.")
    put_back(folder)
    unsaved = git(folder, "status", "--porcelain")
    if "docs/new-plan.md" in unsaved:
        raise Stopped("There is a plan the person hasn't said go to yet: docs/new-plan.md. Update after their go.")
    if unsaved:
        raise Stopped(f"These files in {folder} are not saved in git yet:\n{unsaved}")
    if computer.agents_at_work(git(folder, "worktree", "list", "--porcelain")):
        raise Stopped("Agents are working in this project now. Update it when they are done.")
    marker = folder / VERSION
    newest = git(KIT, "rev-parse", "HEAD")
    known = marker.read_text().strip() if marker.exists() else ""
    if known == newest:
        return "This project already has the newest kit."
    before, after = kit_files(known) if known else {}, kit_files(newest)
    names = sorted({*before, *after, VERSION})
    (folder / HALFWAY).parent.mkdir(parents=True, exist_ok=True)
    (folder / HALFWAY).write_text(json.dumps({"names": names, "created": [name for name in names if not (folder / name).exists()]}))
    try:
        clashes = put_in(folder, before, after, keep, take)
        if clashes:
            raise Stopped("The kit and this project both changed the same lines in:\n" + "\n".join(clashes))
        marker.write_text(newest + "\n")
        prove(folder)
    except BaseException:
        put_back(folder)
        raise
    save(folder)
    move_notes(folder)
    app = subprocess.run([sys.executable, "checks/make_app.py"], cwd=folder, capture_output=True, text=True)
    changes = git(KIT, "log", "--format=- %s", f"{known}..{newest}", "--", "project") if known else "- everything since the first trial"
    return f"Updated and tested. Start a new chat, so Claude loads it. What changed in the kit:\n{changes}\n{send(folder)}\n{app.stdout}{app.stderr}".strip()


def move_notes(folder: Path) -> None:
    """0Slop was called g-kit first. What QA proved and which small bugs wait is still under that name."""
    old, new = folder / ".git/g-kit", folder / ".git/0slop"
    if old.is_dir():
        new.mkdir(exist_ok=True)
        for note in old.iterdir():
            note.replace(new / note.name)
        old.rmdir()


def send(folder: Path) -> str:
    if subprocess.run(["git", "remote", "get-url", "origin"], cwd=folder, capture_output=True).returncode:
        return ""
    pushed = subprocess.run(["git", "push", "--quiet", "origin", "main"], cwd=folder, capture_output=True, text=True)
    return f"It is not on GitHub yet, because the push failed:\n{pushed.stderr}" if pushed.returncode else "It is on GitHub too."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--keep", nargs="+", default=[])
    parser.add_argument("--take", nargs="+", default=[])
    said = parser.parse_args()
    for name in ("SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: sys.exit("STOPPED halfway. Everything is back as it was."))
    try:
        print(update(said.folder.expanduser().resolve(), said.keep, said.take))
    except Stopped as reason:
        sys.exit(f"STOPPED. Nothing was changed. {reason}")
