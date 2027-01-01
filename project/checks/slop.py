"""The list of what is wrong in this project. /find-slop makes it and /fix-slop works through it.

With --code as the first word it is the other list: code that works and is sloppy. /clean-code makes that one and works through it.

    python3 checks/slop.py                  what is fixed and what is left
    python3 checks/slop.py --look           what the scripts can see in the whole project. Changes nothing
    python3 checks/slop.py --save FILE      checks a new list and keeps it
    python3 checks/slop.py --start [N...]   what to fix now, and how to name the branches. Only these numbers, or everything that needs it
    python3 checks/slop.py --leave N "why"  this one isn't fixed, and why
    python3 checks/slop.py --finish         runs all tests once, when the merges only ran a part of them
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import computer
import merge
import plan
import run
import secrets_check
import shorter
import subscription
import theirs
from found import ChecksBroken, Problem
from go import judge, write_whole
from landed import JOB, jobs_in
from place import ADDED, BASE, SETTINGS, git, is_test, main_copy
from running import minutes

AGAIN = "ZERO_SLOP_LOOKS"
STAYS = "Can stay"
LONGEST = 200
MOST_PLACES = 12
BIG = 800
MOST_READS = 100_000
SECTION = re.compile(r"^## (.+)$")
ITEM = re.compile(r"^(\d+)\. (.+)$")
DETAIL = re.compile(r"^\s+(Proof|Files|Takes): (.+)$")
PLACE = re.compile(r"`([^`\n]+?)(?::(?:\d+[-\u2013])?(\d+))?`")
TAKES = {False: re.compile(r"about (\d+(?:\.\d+)?)(?: to (\d+(?:\.\d+)?))?% of a week"), True: re.compile(r"about \$(\d+(?:\.\d+)?)(?: to \$?(\d+(?:\.\d+)?))?")}
# What these rules see can really go wrong for somebody. The others are about how code is written.
CAN_HURT = {"no-secrets", "no-ignored-errors", "file-must-parse", "breaks-when-it-runs", "no-skipped-tests"}
EXAMPLE = {False: "about 0.5% of a week", True: "about $2"}


@dataclass(frozen=True)
class Kind:
    file: str
    sections: tuple[str, ...]
    branch: str
    job: str
    no_list: str


BUGS = Kind(".git/0slop/slop.json", ("Can hurt", "Gets in the way", STAYS), "slop", "Bug", "There is no list yet. The person has to type /find-slop first. That one only looks.")
CODE = Kind(".git/0slop/clean.json", ("Sloppy code",), "clean", "Small change", "There is no list yet. The person has to type /clean-code first, without anything behind it. That only looks.")
KIND = CODE if sys.argv[1:2] == ["--code"] else BUGS


class Wrong(Exception):
    pass


@dataclass
class Item:
    number: int
    what: str
    section: str
    proof: str = ""
    files: str = ""
    takes: str = ""


def per_token() -> bool:
    return subscription.kind() == "tokens"


def items_in(text: str) -> list[Item]:
    found: list[Item] = []
    section = ""
    for line in text.splitlines():
        if heading := SECTION.match(line):
            section = heading[1].strip()
        elif item := ITEM.match(line):
            found.append(Item(int(item[1]), item[2].strip(), section))
        elif found and (detail := DETAIL.match(line)):
            setattr(found[-1], detail[1].lower(), detail[2].strip())
    return found


def is_private(name: str) -> bool:
    return any(name == one or (one.endswith("/") and name.startswith(one)) for one in SETTINGS.get("private", []))


def wrong_with(main: Path, text: str) -> list[str]:
    """Everything at once, so it gets corrected in one go."""
    items = items_in(text)
    wrong = [f'There is no part called "{name}". Use these, in this order: {", ".join(KIND.sections)}.' for name in sorted({item.section for item in items} - set(KIND.sections))]
    order = [KIND.sections.index(item.section) for item in items if item.section in KIND.sections]
    if order != sorted(order):
        wrong.append(f"The worst comes first: {', '.join(KIND.sections)}.")
    if [item.number for item in items] != list(range(1, len(items) + 1)):
        wrong.append("The numbers have to go 1, 2, 3 through the whole list.")
    for item in items:
        if len(item.what) > LONGEST:
            wrong.append(f"{item.number} is longer than {LONGEST} characters. Say in one line what the person notices.")
        wrong += [f'{item.number} has no line "{name.title()}: ...".' for name in ("proof", "files") if not getattr(item, name)]
        if item.section != STAYS and not TAKES[per_token()].search(item.takes):
            wrong.append(f'{item.number} has no line like "Takes: {EXAMPLE[per_token()]}".')
        wrong += [f"{item.number}: {problem}" for problem in places_that_are_not_there(main, item)]
    return wrong


def places_that_are_not_there(main: Path, item: Item) -> list[str]:
    """A made-up problem often comes with a made-up place."""
    places = PLACE.findall(item.proof)
    if item.proof and not places:
        return ["The proof names no file between backticks, like `app/save.py:40`."]
    wrong = []
    for name, line in places:
        file = main / name
        if is_private(name):
            wrong.append(f"{name} is private, so nobody may look in there.")
        elif re.search(r"\s", name) or "/" not in name and "." not in name:
            continue   # A command or a word, not a file.
        elif not file.exists():
            wrong.append(f"There is no {name}.")
        elif line and int(line) > len(file.read_text(errors="replace").splitlines()):
            wrong.append(f"{name} has no line {line}.")
    return wrong


# ---------- the list, and what became of it


def read(main: Path) -> dict:
    return json.loads((main / KIND.file).read_text()) if (main / KIND.file).exists() else {}


def write(main: Path, kept: dict) -> None:
    write_whole(main / KIND.file, json.dumps(kept, indent=2, ensure_ascii=False))


def save(main: Path, text: str) -> str:
    items = items_in(text)
    if not items:
        raise Wrong('Nothing is on it. Each problem starts with a line like "1. Closing the app loses the last trip", under a part like "## Can hurt". Is really nothing wrong? Then tell the person that, and save nothing.')
    if wrong := wrong_with(main, text):
        raise Wrong("\n".join(wrong))
    write(main, {"round": read(main).get("round", 0) + 1, "at": time.time(), "text": text, "left": {}})
    counts = ", ".join(f"{sum(item.section == name for item in items)} under {name}" for name in KIND.sections)
    said = f"Kept, {len(items)} in all: {counts}. Fixing what needs it takes {total(items)}. That is a guess."
    return f"{said}\n\nShow the person exactly these lines:\n\n{for_the_person(items, {}, {})}"


def total(items: list[Item]) -> str:
    """The lowest and the highest guess of everything that isn't fine as it is."""
    low = high = 0.0
    for item in items:
        if item.section != STAYS and (found := TAKES[per_token()].search(item.takes)):
            low, high = low + float(found[1]), high + float(found[2] or found[1])
    said = f"{low:g} to {high:g}" if high > low else f"{low:g}"
    return f"about ${said}" if per_token() else f"about {said}% of a week"


def fixed(main: Path, kept: dict) -> dict[int, str]:
    """Which numbers are in the app now, and with which job. After an undo, a number is open again by itself."""
    recent = set(git("log", f"--since=@{int(kept['at'])}", "--format=%H", BASE, where=main).splitlines())
    named = re.compile(rf"\b{KIND.branch}{kept['round']}((?:-\d+)+)\b")
    found: dict[int, str] = {}
    for commit, title in jobs_in(main):
        lines = git("log", "-1", "--format=%B", commit, where=main).splitlines() if commit in recent else []
        for numbers in named.findall(" ".join(line for line in lines if line.startswith(JOB))):
            for number in numbers.strip("-").split("-"):
                found.setdefault(int(number), title)
    return found


def standing(main: Path) -> str:
    kept = read(main)
    if not kept:
        return KIND.no_list
    done, items = fixed(main, kept), items_in(kept["text"])
    behind = git("rev-list", "--count", f"--since=@{int(kept['at'])}", BASE, where=main)
    made = time.strftime("%B %d, %H:%M", time.localtime(kept["at"]))
    return "\n".join([f"The list from {made}. {len(done)} of {len(items)} are fixed. {behind} commits came in since then.", "", for_the_person(items, done, kept["left"])])


def for_the_person(items: list[Item], done: dict[int, str], left: dict[str, str]) -> str:
    told = []
    for section in KIND.sections:
        lines = [f"{item.number}. {item.what}{became(item, done, left)}" for item in items if item.section == section]
        told += [f"## {section}", *lines, ""] if lines else []
    return "\n".join(told).rstrip()


def became(item: Item, done: dict[int, str], left: dict[str, str]) -> str:
    if item.number in done:
        return f' FIXED with "{done[item.number]}"'
    return f" LEFT ALONE: {left[str(item.number)]}" if str(item.number) in left else ""


def start(main: Path, numbers: list[int]) -> str:
    """What to fix now. What can stay only gets fixed when the person names its number."""
    kept = read(main)
    if not kept:
        raise Wrong(KIND.no_list)
    items = {item.number: item for item in items_in(kept["text"])}
    if unknown := [str(number) for number in numbers if number not in items]:
        raise Wrong(f"The list has no {', '.join(unknown)}. It goes from 1 to {len(items)}.")
    if reason := theirs.why_not_proven():
        raise Wrong(reason)
    done = fixed(main, kept)
    kept["left"] = {number: why for number, why in kept["left"].items() if int(number) not in numbers}
    todo = [item for item in items.values() if item.number not in done and str(item.number) not in kept["left"] and (item.number in numbers if numbers else item.section != STAYS)]
    if todo and "started" not in kept:
        kept["started"], kept["week"] = time.time(), plan.week_used(main)
        if not plan.current(main):
            plan.start_measuring(main)
    write(main, kept)
    if not todo:
        return f"Nothing is left to fix.\n\n{standing(main)}"
    return "\n\n".join(["Fix these, the worst first. Problems in the same files go in one job, with all their numbers in the name of the branch.", *(as_a_job(item, kept["round"]) for item in todo)])


def as_a_job(item: Item, many: int) -> str:
    return "\n".join([f"{KIND.job}: {item.what}", f"  Branch: job/{KIND.branch}{many}-{item.number}-<short-name>", f"  Files: {item.files}", f"  Proof: {item.proof}", f"  {item.section}. {item.takes}".rstrip()])


def leave(main: Path, number: str, why: str) -> str:
    kept = read(main)
    if number not in {str(item.number) for item in items_in(kept.get("text", ""))}:
        raise Wrong(f"The list has no {number}." if kept else KIND.no_list)
    kept["left"][number] = " ".join(why.split())
    write(main, kept)
    return f"{number} stays as it is, and the list says why."


def finish(main: Path) -> str:
    """Merges only ran the tests about their own change when all of them take long."""
    kept = read(main)
    if not kept:
        raise Wrong(KIND.no_list)
    again = ""
    if fixed(main, kept) and ADDED and theirs.every_command() and not theirs.all_ran(main):
        with merge.throwaway(main) as copy:
            git("worktree", "add", "--quiet", "--detach", str(copy), BASE, where=main)
            good, report = judge(copy, [], every=True)
        if not good:
            raise Wrong(f"All tests together show something that fails. Did one of these fixes break it? Then fix that now, as a bug. Otherwise it goes on the Next list, and the person gets the report first:\n{report}")
        theirs.note_all_ran(main, report)
        again = next((line for line in report.splitlines() if line.startswith(theirs.ALONE)), "")
    return "\n\n".join(filter(None, [standing(main), again, used(main, kept)]))


def used(main: Path, kept: dict) -> str:
    if per_token():
        return f"It cost about ${subscription.cost_since(main, kept['started']):.2f}." if "started" in kept else ""
    now, before = plan.week_used(main), kept.get("week")
    return f"It used about {now - before:.1f}% of a week, with everything else that ran." if now is not None and before is not None and now >= before else ""


# ---------- what the scripts can see


def look(main: Path) -> str:
    names = [name for name in run.project_files(main) if not is_private(name)]
    if KIND == CODE:
        code = [name for name in names if name.endswith(theirs.CODE)]
        app = [name for name in code if not is_test(name)]
        return "\n\n".join(filter(None, [last_time(main), shorter.look(main, app), about_tests(main, names), big_files(main, names)]))
    parts = [last_time(main), about_tests(main, names), about_code(main, names), big_files(main, names), written_down(main)]
    return "\n\n".join(filter(None, parts))


def last_time(main: Path) -> str:
    return f"# The list from before\nLook again if what is open is still true. What was left alone stays off, unless the reason is gone.\n{standing(main)}" if read(main) else ""


def about_tests(main: Path, names: list[str]) -> str:
    code = [name for name in names if name.endswith(theirs.CODE) and not is_test(name)]
    told = []
    if not any(is_test(name) for name in names):
        told.append("There are no tests.")
    elif ADDED:
        noted = theirs.known()
        told.append(theirs.why_not_proven() or f"All tests take {minutes(noted.get('seconds', 0))}.")
        told += ["These failed already before 0Slop came:", *(f"- {name}" for name in noted["tests"])] if noted.get("tests") else []
        told += ["These checks of the project complain:", *(f"- {name}" for name in noted["checks"])] if noted.get("checks") else []
    else:
        told.append("Run them all in the background: python3 checks/go.py")
    # Each one reads all tests, so in a huge project this would take too long.
    tests = len([name for name in names if is_test(name)])
    alone = [name for name in code if not theirs.tests_about(main, name)] if len(code) * tests < MOST_READS else []
    told += [] if len(code) * tests < MOST_READS else ["Which files have no test wasn't looked up, because there are too many."]
    told += [f"No test names these {len(alone)} files, of {len(code)}:", *shown(alone)] if alone else []
    return "\n".join(["# Tests", *told])


def shown(places: list[str]) -> list[str]:
    more = len(places) - MOST_PLACES
    return [f"- {place}" for place in places[:MOST_PLACES]] + ([f"- and {more} more"] if more > 0 else [])


def worst_first(main: Path, places: list[Problem]) -> list[str]:
    """The app before its tests, a place where nobody wrote down why before one with a reason, and one of each file before the second."""
    seen: Counter[str] = Counter()
    order = []
    for place in places:
        lines = (main / place.path).read_text(errors="replace").splitlines()[max(0, place.line - 2) : place.line + 2]
        explained = any(re.search(r"(^|\s)(#|//|/\*)\s*\w", line) for line in lines)
        order.append((is_test(place.path), explained, seen[place.path], place))
        seen[place.path] += 1
    return [f"{place.path}:{place.line} {place.detail}".strip() for *_, place in sorted(order)]


def about_code(main: Path, names: list[str]) -> str:
    """The same checks that new code gets, on all of the old code. A rule about how a new app is built doesn't count in an older one."""
    problems: set[Problem] = set()
    broken = []
    try:
        problems |= secrets_check.find(main, names)
    except ChecksBroken as reason:
        broken.append(f"NOT LOOKED AT: passwords in the code. {reason}")
    for language, endings in run.LANGUAGES.items():
        mine = [name for name in names if name.endswith(endings)]
        if not mine:
            continue
        try:
            if not language.is_installed():
                raise ChecksBroken("The tools for it are not installed. Run: python3 checks/install.py")
            problems |= language.quick(main, mine)
        except ChecksBroken as reason:
            broken.append(f"NOT LOOKED AT: the {len(mine)} files that end in {', '.join(endings)}. {reason}")
    found = defaultdict(list)
    for problem in sorted(problems):
        if not (ADDED and problem.rule in run.OUR_WAY):
            found[problem.rule].append(problem)
    told = [line for rule in sorted(set(found) & CAN_HURT) for line in (f"{run.RULES[rule]['why']} {len(found[rule])} times:", *shown(worst_first(main, found[rule])))]
    habits = [f"- {rule}: {len(found[rule])} times" for rule in sorted(set(found) - CAN_HURT)]
    told += ["Habits that new code may not have. In old code that works they are no problem by themselves:", *habits] if habits else []
    return "\n".join(["# What the checks see", "Most of these are fine. Open the place before you believe it.", *broken, *(told or ["Nothing."])])


def big_files(main: Path, names: list[str]) -> str:
    sizes = {name: len((main / name).read_text(errors="replace").splitlines()) for name in names if name.endswith(theirs.CODE)}
    big = sorted((name for name in sizes if sizes[name] > BIG), key=sizes.__getitem__, reverse=True)
    return "\n".join(["# Very long files", *shown([f"{name}: {sizes[name]} lines" for name in big])]) if big else ""


def written_down(main: Path) -> str:
    """What earlier jobs found and left. It can be old."""
    ideas = [line for line in plan.read(main, plan.NEXT).splitlines() if line.startswith("- ")]
    lines = list(dict.fromkeys([*ideas, *merge.small_bugs(main)]))
    return "\n".join(["# Written down earlier", "An idea for something new isn't a problem. Some bugs are in here twice, in other words. Check if each one is still there.", *lines]) if lines else ""


def main() -> str:
    here, words = main_copy(Path.cwd()), sys.argv[1:]
    words = words[1:] if KIND == CODE else words
    own = computer.python(here)
    # The tools that look at the code are next to 0Slop's own Python.
    # Only once, whatever the paths look like: a .venv can be a link.
    if words == ["--look"] and own.exists() and AGAIN not in os.environ:
        return subprocess.run([str(own), __file__, *sys.argv[1:]], stdout=subprocess.PIPE, text=True, check=True, env={**os.environ, AGAIN: "1"}).stdout.rstrip()
    if not words:
        return standing(here)
    if words == ["--look"]:
        return look(here)
    if words[0] == "--save" and len(words) == 2 and Path(words[1]).is_file():
        return save(here, Path(words[1]).read_text())
    if words[0] == "--start" and all(word.isdigit() for word in words[1:]):
        return start(here, [int(word) for word in words[1:]])
    if words[0] == "--leave" and len(words) == 3 and words[2].strip():
        return leave(here, words[1], words[2])
    if words == ["--finish"]:
        return finish(here)
    sys.exit(__doc__)


if __name__ == "__main__":
    try:
        print(main())
    except Wrong as reason:
        print(f"NOT DONE. {reason}")
        sys.exit(1)
