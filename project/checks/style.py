"""Does new code look like the code around it? The style agent compares them, in a project that was there before."""

from __future__ import annotations

import re
from pathlib import Path

import qa
import theirs
from place import ADDED, BASE, git, is_test

NOTES = ".git/0slop/style.json"
PATHS = re.compile(r"`([^`\s]+)`")
FEWEST = 2
SMALL_FIX = 30


def files_before(copy: Path) -> set[str]:
    return set(git("ls-tree", "-r", "--name-only", git("merge-base", BASE, "HEAD", where=copy), where=copy).splitlines())


def code_before(copy: Path) -> list[str]:
    """A project can have one file with code, and then there is nothing else to compare with."""
    return [name for name in files_before(copy) if name.endswith(theirs.CODE)]


def named_files(copy: Path, text: str) -> list[str]:
    """The files in this text that were there before this work."""
    before = files_before(copy)
    return [name for name in dict.fromkeys(path.partition(":")[0] for path in PATHS.findall(text)) if name in before]


def problem_in(main: Path, copy: Path, report: str) -> str:
    result = (qa.part(report, "Result") or "").lower()
    if not result.startswith(("fits", "doesn't fit", "doesn’t fit")):
        return 'End with the report from your instructions. The result has to be "Fits" or "Doesn\'t fit".'
    needed = min(FEWEST, max(1, len(code_before(copy))))
    if len(named_files(copy, qa.part(report, "Compared with") or "")) < needed:
        return f"Under Compared with, name at least {needed} {'file' if needed == 1 else 'files'} that {'was' if needed == 1 else 'were'} there before this work, like `app/trips.py`."
    fits = result.startswith("fits")
    if not fits and not (qa.part(report, "What stands out") or "").startswith("- "):
        return "Under What stands out, write a line for each thing: - `file:line`: what it does. Here it is done like `file:line`."
    qa.note(main, NOTES, [git("rev-parse", "HEAD", where=copy)], "fits" if fits else "stands out")
    return ""


def why_not_ready(main: Path, branch: str) -> str:
    """The newest look counts, unless the code changed a lot after it."""
    if not ADDED:
        return ""
    noted = qa.read(main, NOTES)
    seen = next((commit for commit in git("rev-list", "--date-order", f"{BASE}..{branch}", where=main).splitlines() if commit in noted), "")
    if not seen:
        return "Nobody compared this code with the code around it yet. Send style first."
    if noted[seen] != "fits":
        return "The style agent says this doesn't look like the rest of the project. Send its report to a dev, then style again."
    rows = [line.split("\t") for line in git("diff", "--numstat", seen, branch, where=main).splitlines()]
    later = sum(int(added) for added, _, name in rows if added.isdigit() and not is_test(name) and not name.startswith("jobs/"))
    return f"{later} lines changed after the style agent looked. Send style again." if later > SMALL_FIX else ""


def no_test_yet(copy: Path) -> str:
    """What isn't tested can break without anyone seeing it."""
    names = theirs.untested(copy) if ADDED else []
    if not names:
        return ""
    return "No test is about these files that you changed. First write one that shows what they did before your change, and see it pass there:\n" + "\n".join(names)
