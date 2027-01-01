"""Does a command delete something that can't come back? protect_checks.py then lets the person decide.

What git can bring back, what a program makes again, temporary files and an agent's own copy are fine without asking.
A script that an agent writes can still get around this. It stops mistakes, not somebody who means it.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import kit

TEMPORARY = {Path(place).resolve() for place in ("/tmp", "/var/tmp", tempfile.gettempdir())}
MADE_AGAIN = {"node_modules", ".venv", "venv", "dist", "build", "target", "out", "coverage", ".next", ".cache", ".DS_Store"}
MADE_BY_TOOLS = re.compile(r"__pycache__|.*\.pyc|\..*_cache|\.coverage.*|.*\.egg-info")
COPIES = ".claude/worktrees"
OWN_BRANCH = re.compile(r"(job|qa|wander|check|worktree-agent)[/-].+")
STARTS = {"sudo", "env", "command", "nohup", "time", "exec", "then", "do", "else", "!", "{"}
SHELLS = {"bash", "sh", "zsh", "eval"}
DELETES = {"rm", "unlink", "shred", "rmdir", "srm"}
ASSIGNED = re.compile(r"(?:^|[;&\n]|\bexport )\s*([A-Za-z_]\w*)=(\$\(mktemp[^)]*\)|\"[^\"]*\"|'[^']*'|[^\s;&|]*)")
TALKS = {"echo", "printf", "grep", "rg", "cat", "gh"}
DATABASE = re.compile(r"\b(drop\s+(table|database|schema|collection)|truncate\s+(table\s+)?\w+|delete\s+from|dropdatabase|flushall|flushdb)\b", re.IGNORECASE)
TEMPORARY_DATABASE = re.compile(r":memory:|(^|[\s'\"(])(/private)?/(tmp|var/folders)/")
# Programs that wipe a database, a disk or something online, whatever is in it.
WIPES = re.compile(
    r"\b(dropdb|mkfs(\.\w+)?|diskutil\s+(erase|partition)\w*|prisma\s+(migrate\s+reset|db\s+push\b.*--force-reset)|supabase\s+db\s+reset|manage\.py\s+(flush|reset_db)"
    r"|(rails|rake)\s+db:(drop|reset)|docker\s+volume\s+(rm|prune)|docker\s+system\s+prune|docker[\s-]compose\b.*\bdown\b.*\s(-v|--volumes)|terraform\s+destroy"
    r"|aws\s+s3\s+(rm|rb)|gh\s+repo\s+delete|dd\b.*\bof=/dev/)\b",
    re.IGNORECASE,
)
ONLINE = re.compile(r"\bgh\s+api\b.*(-X|--method)[ =]?DELETE\b", re.IGNORECASE)
INLINE = re.compile(r"\b(python[\d.]*|node|ruby|perl)\b[^|;&\n]*(\s-(c|e)\b|<<|\s-\s*$)", re.MULTILINE)
DELETES_IN_CODE = re.compile(r"\b(rmtree|unlink|unlinkSync|rmSync|rmdir|removedirs|rm_rf)\s*\(|\bos\.remove\s*\(|\bFile\.delete\b")
HOME_IN_CODE = re.compile(r"Path\.home|expanduser|homedir|~/|/Users/|/home/|\bC:[\\/]", re.IGNORECASE)


NOT_RUN = re.compile(r"""("(?:\\.|[^"\\])*")|'[^']*'""", re.DOTALL)
INSIDE = re.compile(r"(?<!\\)\$\(([^()]*)\)|(?<!\\)`([^`]*)(?<!\\)`")


def is_in(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


def is_own_copy(path: Path) -> bool:
    """Inside the copy of an agent. Not the folder with all copies, because others may be working in those."""
    copies = (kit.MAIN / COPIES).resolve()
    return is_in(path, copies) and path != copies


def filled_in(command: str) -> str:
    """With the values of names that this same command gives, like place=/tmp/a; rm -r "$place"."""
    names = {"HOME": str(Path.home()), "TMPDIR": tempfile.gettempdir(), "PWD": "."}
    for name, value in ASSIGNED.findall(command):
        names[name] = tempfile.gettempdir() + "/made" if value.startswith("$(mktemp") else value.strip("\"'")
    return re.sub(r"\$(?:\{(\w+)\}|(\w+))", lambda found: names.get(found[1] or found[2], found[0]), command)


def can_come_back(word: str, cwd: Path) -> bool:
    """One name in a command that deletes it."""
    if "$" in word or "`" in word:
        return False
    plain = os.path.expanduser(word)
    wild = re.search(r"[*?\[{]", plain)
    # Everything that a star can match is in the folder before it.
    path = cwd / (plain[: wild.start()].rpartition("/")[0] or ("/" if plain.startswith("/") else ".") if wild else plain)
    link = path.is_symlink() and not word.endswith("/")
    path = path.parent.resolve() / path.name if link else path.resolve()
    if any(is_in(path, place) and (path != place or wild) for place in TEMPORARY) and not is_in(kit.MAIN.resolve(), path) and not is_in(path, kit.MAIN.resolve()):
        return True
    if is_own_copy(path) or link or not path.exists():
        return True
    main = kit.MAIN.resolve()
    if not is_in(path, main) or path == main and not wild or ".git" in path.relative_to(main).parts:
        return False
    if any(part in MADE_AGAIN or MADE_BY_TOOLS.fullmatch(part) for part in path.relative_to(main).parts):
        return True
    name = path.relative_to(main).as_posix()
    # Saved in git, and nothing in it that isn't. An empty answer about a place that git doesn't know means nothing.
    unsaved = kit.git("status", "--porcelain", "--ignored", "--untracked-files=all", "--", name, where=main)
    return path.is_dir() and not any(path.iterdir()) or bool(kit.git("ls-files", "--", name, where=main)) and not unsaved


def names_after(words: list[str]) -> list[str]:
    """What isn't an option. After -- everything is a name."""
    options = words[: words.index("--")] if "--" in words else words
    rest = words[words.index("--") + 1 :] if "--" in words else []
    return [word for word in options if not word.startswith("-")] + rest


def has(words: list[str], short: str, *long: str) -> bool:
    return any(word in long or re.fullmatch(rf"-[a-zA-Z]*{short}[a-zA-Z]*", word) for word in words if short or word in long)


def git_loses(words: list[str], cwd: Path) -> str:
    """What this git command throws away for good, or nothing."""
    while words and words[0].startswith("-"):
        if words[0] == "-C" and len(words) > 1:
            cwd = (cwd / os.path.expanduser(words[1])).resolve()
        words = words[2 if words[0] in ("-C", "-c") else 1 :]
    if not words:
        return ""
    what, rest = words[0], words[1:]
    if what == "stash" and rest[:1] and rest[0] in ("drop", "clear"):
        return "work that was put aside with git stash"
    if what == "push":
        named = names_after(rest)[1:]
        if all(OWN_BRANCH.fullmatch(one.lstrip("+:").rpartition(":")[2]) for one in named) and named:
            return ""
        forced = has(rest, "f", "--force", "--mirror", "--delete", "--prune") or has(rest, "d") or any(one.startswith(("+", ":")) for one in named)
        return "work on GitHub" if forced or any(word.startswith("--force") for word in rest) else ""
    if what == "branch" and (has(rest, "D") or has(rest, "d", "--delete") and has(rest, "f", "--force")):
        for name in names_after(rest):
            inside = kit.git("for-each-ref", "--contains", name, "--format=%(refname)", "refs/heads", "refs/remotes", "refs/tags", where=cwd).splitlines()
            if not OWN_BRANCH.fullmatch(name) and not [one for one in inside if one != f"refs/heads/{name}"]:
                return f"the branch {name}, which has work that is nowhere else"
        return ""
    if what == "worktree" and rest[:1] == ["remove"] and has(rest, "f", "--force"):
        return "" if all(can_come_back(name, cwd) for name in names_after(rest[1:])) else "a copy of the project that can have unsaved work"
    if what == "reflog" and rest[:1] and rest[0] in ("expire", "delete") or what == "gc" and any(word.startswith("--prune=") for word in rest) or what == "filter-branch":
        return "old versions that git keeps"
    return unsaved_work(what, rest, cwd)


def unsaved_work(what: str, rest: list[str], cwd: Path) -> str:
    place = cwd.resolve()
    if is_own_copy(place) or any(is_in(place, one) for one in TEMPORARY) and not is_in(place, kit.MAIN.resolve()):
        return ""
    if what == "clean":
        if has(rest, "n", "--dry-run") or not has(rest, "f", "--force"):
            return ""
        gone = [line.partition("remove ")[2] for line in kit.git("clean", "-n", *rest, where=cwd).splitlines() if "remove " in line]
        lost = [name for name in gone if not any(part in MADE_AGAIN or MADE_BY_TOOLS.fullmatch(part) for part in name.rstrip("/").split("/"))]
        return f"files that were never saved in git, like {lost[0]}" if lost else ""
    throws = (
        what == "reset" and "--hard" in rest
        or what == "checkout" and (has(rest, "f", "--force") or "--" in rest or any(word == "." or (cwd / word).exists() for word in names_after(rest)) and not has(rest, "[bB]"))
        or what == "switch" and has(rest, "f", "--force", "--discard-changes")
        or what == "restore" and (not has(rest, "S", "--staged") or has(rest, "W", "--worktree"))
    )
    if not throws:
        return ""
    # Only the named files, when it names some. One that isn't there has nothing to lose.
    named = [word for word in names_after(rest) if (cwd / word).exists()] if what in ("checkout", "restore") else []
    if not named and (what == "restore" or what == "checkout" and "--" in rest):
        return ""
    changed = kit.git("status", "--porcelain", "--untracked-files=no", *(["--", *named] if named else []), where=cwd)
    return f"changes that aren't saved in git yet, like {changed.splitlines()[0][2:].strip()}" if changed else ""


def one_loses(words: list[str], cwd: Path) -> str:
    """One command, already in words."""
    while words and (words[0] in STARTS or re.fullmatch(r"\w+=.*", words[0])):
        words = words[1:]
    if words and words[0] == "xargs":
        inner = next((number for number, word in enumerate(words) if Path(word).name in DELETES), 0)
        return "a list of files that can't be seen before" if inner else ""
    if not words:
        return ""
    tool, rest = Path(words[0]).name, words[1:]
    if tool in DELETES:
        lost = [name for name in names_after(rest) if not can_come_back(name, cwd)]
        return lost[0] if lost else ""
    if tool == "find" and ("-delete" in rest or any(Path(word).name in DELETES for word in rest)):
        places = []
        for word in rest:
            if word.startswith(("-", "(", "!")):
                break
            places.append(word)
        lost = [name for name in places or ["."] if not can_come_back(name, cwd)]
        return f"files in {lost[0]}" if lost else ""
    if tool == "rsync" and any(word.startswith("--delete") for word in rest) and not can_come_back(names_after(rest)[-1], cwd):
        return f"files in {names_after(rest)[-1]}"
    return git_loses(rest, cwd) if tool == "git" else ""


def what_is_lost(command: str, written: str, cwd: Path, split) -> str:
    """In the words of a person, or nothing. `written` still has the text of an inline script in it."""
    # "$(rm x)" runs, also between double quotes. Between single ones it's only text.
    for found in INSIDE.finditer(NOT_RUN.sub(lambda part: part[1] or " ", command)):
        if lost := what_is_lost(found[1] or found[2] or "", "", cwd, split):
            return lost
    for words in split(filled_in(command)):
        plain = [word for word in words if word not in STARTS]
        if words[:1] == ["cd"]:
            cwd = (cwd / os.path.expanduser(words[1])).resolve() if len(words) > 1 else Path.home()
            continue
        if plain and Path(plain[0]).name in SHELLS and len(plain) > 1 and (plain[0] == "eval" or "c" in plain[1]):
            lost = what_is_lost(" ".join(plain[1:] if plain[0] == "eval" else plain[2:]), "", cwd, split)
        else:
            lost = one_loses(words, cwd)
        if lost:
            return lost
        line = " ".join(plain)
        if plain and Path(plain[0]).name not in TALKS - {"gh"} and plain[0] != "git":
            if WIPES.search(line) or ONLINE.search(line):
                return "everything that this wipes: " + line[:100]
            if DATABASE.search(line) and not TEMPORARY_DATABASE.search(line):
                return "data in a database"
    if INLINE.search(written) and cwd.exists():
        if DELETES_IN_CODE.search(written) and (HOME_IN_CODE.search(written) or not is_own_copy(cwd.resolve()) and not TEMPORARY_DATABASE.search(written) and "tempfile" not in written):
            return "files, in a script that can't be looked through"
        if DATABASE.search(written) and not TEMPORARY_DATABASE.search(written):
            return "data in a database"
    return ""
