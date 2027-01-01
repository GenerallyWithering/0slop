"""Installs 0Slop for one person, or brings it up to date. Run it as often as you like, from any folder that has 0Slop in it.

    python3 install_skills.py

It puts 0Slop in ~/0slop, makes its commands work in every chat, and says what is still missing on this computer.
It never touches a folder or a command that isn't 0Slop's.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
HOME = Path.home() / "0slop"
OLD_HOME = Path.home() / "g-kit"   # What it was called first.
SKILLS = Path.home() / ".claude/skills"
FOLDERS = ("0slop", "new-project", "existing-project", "update-project", "find-slop", "fix-slop", "clean-code", "project/.claude/skills/pstack")
PSTACK = "project/.claude/pstack"
MARK = ".0slop-version"   # In a copied command. Without it, a folder is someone else's.
LINKS = os.name != "nt"   # On Windows a link needs special rights, and going up from one ends in the wrong folder.
NOT_COPIED = {".git", ".venv", ".claude", ".0slop", ".pytest_cache", ".ruff_cache", ".DS_Store", "CLAUDE.local.md"}
LEFT_OUT = shutil.ignore_patterns("__pycache__", "node_modules", ".venv", ".DS_Store")
PUT_ASIDE = "put-aside"
PYTHONS = ("python3.14", "python3.13", "python3.12", "python3.11")
SECOND_PART = "--from-home"
LONGEST_WAIT = 120

sys.path.insert(0, str(SOURCE / "project/checks"))
try:
    import computer   # On Windows this also makes every text work, whatever letters a name has.
except ImportError:
    sys.exit(f"NOT INSTALLED. Parts of 0Slop are missing in {SOURCE}. Get the whole folder again.")


class Stopped(Exception):
    pass


def is_slop(folder: Path) -> bool:
    return (folder / "new-project/setup.py").is_file() and (folder / "project/checks/merge.py").is_file()


def has_git() -> bool:
    """A Mac without git has a stand-in, and that opens a window when it runs."""
    found = shutil.which("git")
    if found == "/usr/bin/git" and sys.platform == "darwin":
        return subprocess.run(["xcode-select", "-p"], capture_output=True).returncode == 0
    return bool(found)


def git(where: Path, *command: str) -> subprocess.CompletedProcess:
    """Never waits for a password, because nobody would see the question."""
    try:
        return subprocess.run(
            ["git", *command], cwd=where, capture_output=True, text=True, stdin=subprocess.DEVNULL,
            timeout=LONGEST_WAIT, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(command, 1, "", "It took too long.")


def must(where: Path, *command: str) -> str:
    ran = git(where, *command)
    if ran.returncode:
        raise Stopped(f"git {command[0]} failed:\n{ran.stderr}")
    return ran.stdout.strip()


def came_from(folder: Path) -> str:
    """The address that it gets new versions from, if there is one."""
    return git(folder, "remote", "get-url", "origin").stdout.strip() if (folder / ".git").exists() else ""


# ---------- putting it in ~/0slop


def save(folder: Path) -> None:
    """Notes this version in git, because updating a project needs the older versions too."""
    if not (folder / ".git").exists():
        must(folder, "init", "--quiet")
    must(folder, "add", "--all")
    if git(folder, "diff", "--cached", "--quiet").returncode:
        must(folder, "-c", "user.name=0Slop", "-c", "user.email=0slop@localhost", "commit", "--quiet", "--no-verify", "-m", "A version of 0Slop")


def copy_files(source: Path, target: Path) -> list[str]:
    """Replaces every folder of 0Slop. A file that isn't in this version can be the person's own, so it is put aside. Returns those."""
    aside, number, moved = target / PUT_ASIDE, 1, []
    while aside.exists():
        number += 1
        aside = target / f"{PUT_ASIDE}-{number}"
    for item in source.iterdir():
        there = target / item.name
        if item.name in NOT_COPIED or not item.is_dir():
            continue
        for old in [file for file in there.rglob("*") if file.is_file()] if there.is_dir() else []:
            name = old.relative_to(target)
            if not (source / name).exists() and target / PSTACK not in old.parents and not LEFT_OUT("", name.parts):
                (aside / name).parent.mkdir(parents=True, exist_ok=True)
                old.rename(aside / name)
                moved.append(f"{aside.name}/{name.as_posix()}")
        shutil.copytree(item, there, dirs_exist_ok=True, ignore=LEFT_OUT)
    for item in source.iterdir():
        if item.is_file() and item.name not in NOT_COPIED:
            shutil.copy2(item, target / item.name)
    return moved


def put_new() -> str:
    """Finished next to its place first, so an install that is cut off leaves nothing half done in ~/0slop."""
    fresh = HOME.with_name(".0slop-new")
    if fresh.exists():
        computer.remove(fresh)
    if (SOURCE / ".git").exists() and has_git():
        must(SOURCE, "clone", "--quiet", str(SOURCE), str(fresh))
        address = came_from(SOURCE)
        must(fresh, "remote", *(("set-url", "origin", address) if address else ("remove", "origin")))
        if (SOURCE / PSTACK).is_dir():
            shutil.copytree(SOURCE / PSTACK, fresh / PSTACK)
    else:
        fresh.mkdir()
        copy_files(SOURCE, fresh)
        if has_git():
            save(fresh)
    if HOME.exists():
        HOME.rmdir()
    fresh.rename(HOME)
    return f"0Slop is in {HOME}."


def renew() -> str:
    """The newest version from where it came from, or else the one that this script is in."""
    here = SOURCE == HOME.resolve()
    address = came_from(HOME) if has_git() else ""
    if (HOME / ".git").exists() and not has_git():
        return f"0Slop is in {HOME}. Without git it can't get a newer version, so it stayed as it was."
    if address:
        before = must(HOME, "rev-parse", "HEAD")
        pulled = git(HOME, "pull", "--quiet", "--ff-only")
        if pulled.returncode and not here and (SOURCE / ".git").exists():
            pulled = git(HOME, "pull", "--quiet", "--ff-only", str(SOURCE), "HEAD")
        if pulled.returncode:
            return f"0Slop is in {HOME}, but a newer version couldn't come in, so it stayed as it was. git said:\n{pulled.stderr.strip()}"
        same = must(HOME, "rev-parse", "HEAD") == before
        return f"0Slop is in {HOME}. It {'was the newest already' if same else 'has the newest version now'}."
    if has_git():
        save(HOME)
    if here:
        return f"0Slop is in {HOME}."
    moved = copy_files(SOURCE, HOME)
    if has_git():
        save(HOME)
    aside = f"\nThese files aren't in this version, so they were put aside there. Tell the person if one is theirs: {', '.join(moved)}." if moved else ""
    return f"0Slop in {HOME} is the same now as in the folder you got.{aside}"


def put_home() -> str:
    if HOME.is_symlink() and not HOME.exists():
        raise Stopped(f"{HOME} is a link to a folder that is gone. Ask the person if it can be removed, and run this again.")
    if is_slop(HOME):
        return renew()
    if HOME.exists() and not (HOME.is_dir() and not any(HOME.iterdir())):
        raise Stopped(f"There is something else in {HOME} already, and it was left alone. Ask the person if it can get another name, and run this again.")
    return put_new()


# ---------- the commands


def is_ours(place: Path) -> bool:
    """A link into a folder of 0Slop, also one that is gone, or a copy that this script made."""
    if not place.is_symlink():
        return (place / MARK).is_file()
    target = Path(os.path.abspath(place.parent / os.readlink(place)))
    folder = next((str(target)[: -len(one) - 1] for one in map(os.path.normpath, FOLDERS) if str(target).endswith(os.sep + one)), "")
    return bool(folder) and (is_slop(Path(folder)) or not target.exists() and Path(folder).name in (HOME.name, OLD_HOME.name))


def copy_command(folder: Path, place: Path, version: str) -> None:
    """Only its page, with the real address of everything it names."""
    place.mkdir()
    (place / MARK).write_text(version + "\n", encoding="utf-8")
    page = (folder / "SKILL.md").read_text(encoding="utf-8")
    (place / "SKILL.md").write_text(page.replace("${CLAUDE_SKILL_DIR}", folder.as_posix()), encoding="utf-8")


def put_commands() -> tuple[list[str], list[str]]:
    """Returns the ones that work, and the ones where something else has that name."""
    SKILLS.mkdir(parents=True, exist_ok=True)
    version = git(SOURCE, "rev-parse", "HEAD").stdout.strip() if has_git() and (SOURCE / ".git").exists() else ""
    work, taken = [], []
    for one in FOLDERS:
        folder, place = SOURCE / one, SKILLS / Path(one).name
        if (place.exists() or place.is_symlink()) and not is_ours(place):
            taken.append(f"/{place.name}")
            continue
        if place.is_symlink():
            place.unlink()
        elif place.exists():
            shutil.rmtree(place)
        try:
            if not LINKS:
                raise OSError
            place.symlink_to(folder)
        except OSError:
            copy_command(folder, place, version)
        work.append(f"/{place.name}")
    return work, taken


# ---------- what is missing


def missing() -> list[str]:
    """What the person has to say yes to, what it is for, and how Claude does it."""
    mac, windows = sys.platform == "darwin", os.name == "nt"
    needs = []
    if not has_git():
        how = "xcode-select --install, and they click Install in the window that opens" if mac else f"winget install --id Git.Git -e. {computer.OPEN_AGAIN}" if windows else "the package git"
        needs.append(f"git. It remembers every version, so things can be undone. How: {how}")
    if windows and not computer.has_python3():
        needs.append(f"Python. The apps and the tests run on it. {computer.NO_PYTHON3}")
    elif sys.version_info < (3, 11) and not any(map(shutil.which, PYTHONS)):
        how = (
            "download the macOS installer from https://www.python.org/downloads/ and open it. They click through it and type their Mac password" if mac
            else f"{computer.GET_PYTHON}. {computer.OPEN_AGAIN}" if windows else "the package python3.13"
        )
        needs.append(f"Python 3.11 or newer. The apps and the tests run on it. How: {how}")
    return needs


def get_pstack() -> bool:
    return subprocess.run([sys.executable, str(SOURCE / "project/checks/install.py"), "--pstack"], capture_output=True).returncode == 0


def first_steps() -> str:
    """Only once by itself. After that, the person can ask for them."""
    import subscription

    if subscription.known().get("shown"):
        return "Tell the person that it works, in one line. New commands work in a new chat."
    steps = (SOURCE / "0slop/SKILL.md").read_text(encoding="utf-8").partition("<!-- steps -->\n")[2].partition("<!-- end -->")[0]
    subscription.keep({"shown": True})
    return f"Now show the person these five steps, word for word:\n\n{steps}\nThen say: open a new chat, and start with step 1. You see these steps again with /0slop."


def set_up() -> str:
    work, taken = put_commands()
    said = [f"These work in every new chat: {', '.join(work)}."]
    if taken:
        said.append(f"LEFT ALONE: {', '.join(taken)}. The person has something else with that name in {SKILLS}. Tell them, and ask what they want.")
    if OLD_HOME.is_dir() and OLD_HOME.resolve() != SOURCE and is_slop(OLD_HOME):
        said.append(f"The old copy in {OLD_HOME} is still there. 0Slop doesn't use it anymore. Don't delete it without asking.")
    needs = missing()
    if not get_pstack():
        needs.append("pstack, the free toolbox that 0Slop uses. It couldn't be downloaded. Is there internet? How: run this again")
    if needs:
        said.append("NOT DONE YET. This is missing. Tell the person in plain words what each one is for, and do it after they say yes:\n" + "\n".join(f"- {one}" for one in needs))
        python = "python3" if os.name == "nt" else f'"{sys.executable}"'
        said.append(f'Then run this again: {python} "{SOURCE / "install_skills.py"}"')
    else:
        said.append(first_steps())
    return "\n\n".join(said)


def main() -> int:
    if SECOND_PART in sys.argv:
        print(set_up())
        return 0
    if not is_slop(SOURCE):
        raise Stopped(f"Parts of 0Slop are missing in {SOURCE}. Get the whole folder again.")
    print(put_home() + "\n", flush=True)
    # The rest comes from the version that is there now.
    return subprocess.run([sys.executable, str(HOME / "install_skills.py"), SECOND_PART]).returncode


if __name__ == "__main__":
    for output in (sys.stdout, sys.stderr):
        output.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(main())
    except Stopped as reason:
        sys.exit(f"NOT INSTALLED. {reason}")
    except OSError as reason:
        sys.exit(f"NOT INSTALLED. {reason.filename or 'A file'} can't be used: {reason.strerror or reason}. Tell the person, and run this again when that is solved.")
