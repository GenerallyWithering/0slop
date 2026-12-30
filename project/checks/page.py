"""The page about a project that was there before: docs/project.md. Every line names a real file as proof.

    python3 checks/page.py --check      is the page complete, and does every file exist? If so, it counts as read again
    python3 checks/page.py              the lines whose files changed since then
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from place import HOME, git, main_copy

PAGE = HOME / "docs" / "project.md"
SEEN = HOME / "page.json"
PARTS = ("What it does", "Folders", "Style", "Start and test", "Its own rules", "Careful")
MOST_LINES = 80
LONGEST_LINE = 300
PROOF = re.compile(r"`([^`]+)`")
AT_LINE = re.compile(r"(.+?):(\d+)(?:-(\d+))?")
# How far from the line it names a function may be.
NEAR = 10
# A word that can only be a name in the code, like LongTrip or long_trip.
CODE_NAME = re.compile(r"\w*(?:[a-z\d][A-Z]|[A-Za-z\d]_[A-Za-z\d])\w*")
MADE = r"\b(?:def|class|function|func|fn|fun|const|let|type|interface|struct|enum|trait|module)\s+(?:\([^)]*\)\s*)?"


def lines() -> list[str]:
    return [line for line in PAGE.read_text().splitlines() if line.startswith("- ")] if PAGE.exists() else []


def proof(main: Path, line: str) -> list[str]:
    """The files and folders that this line names. A line number after the name is fine."""
    names = [re.sub(r":\d+(-\d+)?$", "", word).rstrip("/") for word in PROOF.findall(line)]
    return [name for name in names if name and not name.startswith("/") and ".." not in name and (main / name).exists()]


def wrong_lines(main: Path, line: str) -> list[str]:
    """Line numbers that this line names, and that lead nowhere or to something else."""
    words = PROOF.findall(line)
    places = [(found[1], int(found[2]), int(found[3] or found[2])) for word in words if (found := AT_LINE.fullmatch(word)) and proof(main, f"`{word}`") and (main / found[1]).is_file()]
    code = {name: (main / name).read_text(errors="replace").splitlines() for name, _, _ in places}
    wrong = [f"{name} has {len(code[name])} lines, so there is no line {last}: {line}" for name, first, last in places if not 1 <= first <= last <= len(code[name])]
    if wrong or not places:
        return wrong
    for word in words:
        name = re.sub(r"\(.*\)$", "", word).rpartition(".")[2]
        at = [(file, number) for file, text in code.items() for number, one in enumerate(text, 1) if re.search(rf"\b{re.escape(name)}\b", one)]
        made = [(file, number) for file, number in at if re.search(rf"{MADE}{re.escape(name)}\b", code[file][number - 1])]
        if proof(main, f"`{word}`") or not re.fullmatch(r"\w+", name) or not (made or word.endswith(")") or CODE_NAME.fullmatch(name)):
            continue
        if not any(file == one and first - NEAR <= number <= last + NEAR for file, number in at for one, first, last in places):
            there = "It is at line {1} of {0}".format(*(made or at)[0]) if at else "It isn't in that file"
            wrong.append(f"`{name}` isn't near {' or '.join(f'`{file}:{first}`' for file, first, _ in places)}. {there}: {line}")
    return wrong


def wrong_with(main: Path) -> list[str]:
    if not PAGE.exists():
        return ["docs/project.md isn't there yet."]
    text = PAGE.read_text()
    wrong = [f"The part '## {part}' is missing." for part in PARTS if not re.search(rf"^## {part}$", text, re.MULTILINE)]
    wrong += [f"This line names no file or folder that exists, like `src/app.py`: {line}" for line in lines() if not proof(main, line)]
    wrong += [problem for line in lines() for problem in wrong_lines(main, line)]
    wrong += [f"This line is longer than {LONGEST_LINE} characters: {line}" for line in lines() if len(line) > LONGEST_LINE]
    if len(text.splitlines()) > MOST_LINES:
        wrong.append(f"It has more than {MOST_LINES} lines. Every chat reads it, so keep what matters.")
    return wrong


def now(main: Path) -> dict[str, str]:
    """git's number for each file that the page names. Folders only have to be there."""
    names = sorted({name for line in lines() for name in proof(main, line) if (main / name).is_file()})
    return dict(zip(names, git("hash-object", "--", *names, where=main).splitlines())) if names else {}


def stale(main: Path) -> str:
    """After a merge: what on the page may not be true anymore."""
    seen, today = json.loads(SEEN.read_text()) if SEEN.exists() else {}, now(main)
    changed = [name for name, number in seen.items() if today.get(name) != number]
    old = [line for line in lines() if not proof(main, line) or any(f"`{name}" in line for name in changed)]
    if not old:
        return ""
    return "The files behind these lines of docs/project.md changed. Read them, correct what isn't true anymore, then run: python3 checks/page.py --check\n" + "\n".join(old)


if __name__ == "__main__":
    here = main_copy(Path.cwd())
    if sys.argv[1:] == ["--check"]:
        found = wrong_with(here)
        if not found:
            SEEN.write_text(json.dumps(now(here)))
        print("\n".join(found) or "The page is complete.")
        sys.exit(1 if found else 0)
    print(stale(here) or "The page still fits the project.")
