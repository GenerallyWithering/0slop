"""Reads the reports of QA and of the wanderer, and remembers which version of a branch they looked at."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import cards
import computer
import plan
import subscription
from go import git, judge, tests_come_first
from place import BASE, is_test
from theirs import HAS_NO_TESTS

NOTES = ".git/0slop/qa.json"
CAN_WAIT = ".git/0slop/can-wait.json"
PROVEN = ".git/0slop/proven.json"
COULD_NOT = ".git/0slop/could-not-test.json"
WANDERED = ".git/0slop/wandered.json"
# The wanderer's own version, for each version that it looked at.
TOGETHER = ".git/0slop/together.json"
# The parts of a feature that are on main: the commit there, the feature, and the version that went in.
ON_MAIN = ".git/0slop/parts.json"
SCREENS = (".css", ".scss", ".html", ".tsx", ".jsx", ".vue", ".svelte", ".swift")
SMALL = ": small bug."
IMPORTS = re.compile(r"-\s*(from|import)\b")
PARTS = ("Result", "Bugs", "Can wait", "Tried and worked", "Could not test")
LOOK_LINE = re.compile(r"^- .+: first you see .+\. Finished: (yes|no)\b")
PLAN_LINE = re.compile(r"^- \[([ x])\] (.+?)(?:\s+Test: `?([^\s`]+?)`?\.?)?$")


def read(main: Path, name: str = NOTES) -> dict:
    return json.loads((main / name).read_text()) if (main / name).exists() else {}


def note(main: Path, name: str, versions: list[str], what: bool | str | list[str]) -> None:
    """Several QA agents can look at one version. When one of them proved a bug, another can't make it ready again."""
    (main / name).parent.mkdir(exist_ok=True)
    with (main / name).with_suffix(".lock").open("w") as held:
        computer.lock(held)
        known = read(main, name)
        draft = (main / name).with_suffix(".draft")
        draft.write_text(json.dumps({**known, **{version: False if known.get(version) is False else what for version in versions}}))
        draft.replace(main / name)


def last_said(main: Path, branch: str, name: str) -> list[str]:
    """From QA's last report about this work: what can wait, or which lines of the plan it proved."""
    noted = read(main, name)
    return next((noted[version] for version in git("rev-list", f"{BASE}..{branch}", where=main).splitlines() if version in noted), [])


def part(report: str, title: str) -> str | None:
    found = re.search(rf"^## {title}[ \t]*\n(.*?)(?=^## |\Z)", report, re.MULTILINE | re.DOTALL)
    return found[1].strip() if found else None


def versions_in(copy: Path) -> list[str]:
    """QA's own version, and the last commit of each branch that it started from."""
    refs = git("for-each-ref", "--merged", "HEAD", "--no-merged", BASE, "--format=%(objectname)", "refs/heads", where=copy)
    return [git("rev-parse", "HEAD", where=copy), *refs.splitlines()]


def changed_app(copy: Path) -> list[str]:
    """What QA changed outside tests/."""
    own = git("branch", "--show-current", where=copy)
    refs = git("for-each-ref", "--merged", "HEAD", "--no-merged", BASE, "--format=%(objectname) %(refname:short)", "refs/heads", where=copy)
    before = [version for version, name in map(str.split, refs.splitlines()) if name != own]
    if not before:
        return []
    ours = git("log", "--name-only", "--format=", "HEAD", "--not", BASE, *before, where=copy).splitlines()
    return sorted({name for name in ours if name and not is_test(name)})


def changed_tests(copy: Path) -> list[str]:
    """Tests that main already has, and that this work changed or removed. More screens in a list don't count."""
    rows = [line.split("\t") for line in git("diff", "--no-renames", "--diff-filter=a", "--numstat", f"{BASE}...HEAD", where=copy).splitlines()]
    return [name for _, removed, name in rows if is_test(name) and not (name.startswith("tests/screens/") and only_adds(copy, name, removed))]


def only_adds(copy: Path, name: str, removed: str) -> bool:
    """Another import for more screens is fine too."""
    if removed == "0":
        return True
    lines = git("diff", f"{BASE}...HEAD", "--", name, where=copy).splitlines()
    return all(IMPORTS.match(line) for line in lines if line.startswith("-") and not line.startswith("---"))


def plan_lines(main: Path, copy: Path, report: str) -> tuple[list[str], str]:
    """The lines of the plan that QA proved, and what is wrong with that part of the report."""
    feature = plan.current(main)
    if not feature or ("Feature", feature.name) not in cards.jobs(copy):
        return [], ""
    said = {}
    for found in filter(None, map(PLAN_LINE.match, (part(report, "Plan") or "").splitlines())):
        said[found[2]] = (found[1] == "x", found[3] or "")
    missing = [line for line in feature.left if line not in said]
    if missing:
        listed = "\n".join(f"- [ ] {line}" for line in missing)
        return [], f"Under Plan, answer each of these lines, word for word. Proven is: - [x] <line> Test: <tests/file.py::name>\n{listed}"
    proven = {line: test for line, (done, test) in said.items() if done and line in feature.left}
    for line, test in proven.items():
        file, _, name = test.partition("::")
        if not is_test(file) or not (copy / file).is_file() or not name or name.split("::")[-1].split("[")[0] not in (copy / file).read_text():
            return [], f'This line needs a test that is really there, like "Test: tests/test_trips.py::test_add": {line}'
    return list(proven), ""


def looks(copy: Path, report: str) -> tuple[bool, str]:
    """Does every screen of a new feature look finished? A test can't see that, so QA has to say it for each one."""
    if not changes_a_screen(copy) or ("Feature" not in {kind for kind, _ in cards.jobs(copy)}):
        return True, ""
    found = [LOOK_LINE.match(line) for line in (part(report, "Looks") or "").splitlines() if line.startswith("- ")]
    if not found or None in found:
        return True, "Under Looks, write a line for every screen that changed: - <screen>: first you see <what>. Finished: yes. Or: Finished: no, <what is missing next to the example>."
    return all(line[1] == "yes" for line in found if line), ""


def problem_in(main: Path, copy: Path, report: str, wanders: bool = False) -> str:
    """Why this report can't be used, or nothing. A bug needs a test that fails, and "Ready" needs tests that pass."""
    missing = [title for title in PARTS if part(report, title) is None]
    if missing:
        return f"End with the report from your instructions. These parts are missing: {', '.join(missing)}."
    result = part(report, "Result").lower()
    if not result.startswith(("ready", "not ready")):
        return 'The result has to be "Ready" or "Not ready".'
    small = [line for line in part(report, "Can wait").splitlines() if line.startswith("- ")]
    if any(SMALL not in line for line in small) or not (small or part(report, "Can wait").lower().startswith("none")):
        return f'Under Can wait, write "None", or lines like: - <feature>{SMALL} <what happens>. Should: <what should happen>.'
    if git("status", "--porcelain", where=copy):
        return "Commit your tests first."
    if changed_app(copy):
        return "You can only change tests. Undo your changes to: " + ", ".join(changed_app(copy))
    unnamed = [name for name in changed_tests(copy) if name not in (part(report, "Changed tests") or "")]
    if unnamed and not wanders:
        return "This work changed tests that were there before. Under Changed tests, say for each if that is right, and why: " + ", ".join(unnamed)
    proven, problem = ([], "") if wanders else plan_lines(main, copy, report)
    if problem:
        return problem
    ready = result.startswith("ready")
    finished, problem = (True, "") if wanders else looks(copy, report)
    if problem:
        return problem
    if ready and not finished:
        return "A screen that doesn't look finished isn't ready. Write Not ready."
    good, shown = judge(copy, [], since=0 if tests_come_first() else None)
    if ready and not good:
        return f"You wrote Ready, but this fails:\n{shown}"
    if not ready and good and finished and HAS_NO_TESTS not in shown:
        return "You wrote Not ready, but every test passes. Write a test that fails because of the bug, or move the bug to Can wait."
    if wanders:
        note(main, WANDERED, versions_in(copy), "fine" if ready else "bugs")
        note(main, WANDERED, [git("rev-parse", "HEAD", where=copy)], "fine" if ready else "tests")
        note(main, TOGETHER, versions_in(copy), git("rev-parse", "HEAD", where=copy))
        return ""
    note(main, NOTES, versions_in(copy), ready)
    note(main, CAN_WAIT, versions_in(copy), small)
    note(main, PROVEN, versions_in(copy), proven)
    note(main, COULD_NOT, versions_in(copy), [line for line in part(report, "Could not test").splitlines() if line.startswith("- ") and not cards.NOTHING.match(line)])
    return ""


def changes_a_screen(copy: Path, span: str = f"{BASE}...HEAD") -> bool:
    names = git("diff", "--name-only", span, where=copy).splitlines()
    return any(name.endswith(SCREENS) or "/ui/" in name or name.startswith("tests/screens/") for name in names)


def why_not_ready(main: Path, copy: Path, branch: str, version: str) -> str:
    """What still has to be proven before this can go in without asking the person."""
    said = read(main).get(version)
    if not said:
        return "QA found bugs. Send its branch and its report to a dev, then QA again." if said is False else "QA hasn't looked at this version. Send qa first."
    if all(kind != "Feature" for kind, _ in cards.jobs(copy)):
        return ""
    parts = {commit: version for commit, (name, version) in read(main, ON_MAIN).items() if ("Feature", name) in cards.jobs(copy)}
    if subscription.kind() == "pro" and not any(changes_a_screen(copy, span) for span in (f"{BASE}...HEAD", *(f"{commit}^..{commit}" for commit in parts))):
        return ""
    noted = read(main, WANDERED)
    newest = next((commit for commit in git("rev-list", "--date-order", f"{BASE}..{branch}", where=main).splitlines() if commit in noted), "")
    if noted.get(newest) == "bugs":
        return "The wanderer found bugs. Get them fixed, split over several agents where that works. Then QA and wander again, at the same time."
    if not finishes(main, copy, branch):
        return ""
    if newest and saw_all(main, read(main, TOGETHER).get(newest, newest), version, parts):
        return ""
    return (
        f"After this merge the feature is finished, and nobody just clicked around in all of it together yet. Send wander first. "
        f"Give it this branch and {BASE}, and it takes in both."
    )


def finishes(main: Path, copy: Path, branch: str) -> bool:
    """Is every line of the feature proven after this merge? A part that comes in later still has to be seen, so that counts too."""
    feature = plan.current(main)
    names = {name for kind, name in cards.jobs(copy) if kind == "Feature"}
    return not feature or names != {feature.name} or set(feature.left) <= set(last_said(main, branch, PROVEN))


def remember_part(main: Path, copy: Path, version: str, commit: str) -> None:
    """After the merge. Before a feature is finished, the wanderer has to see all of its parts."""
    for kind, name in cards.jobs(copy):
        if kind == "Feature":
            note(main, ON_MAIN, [commit], [name, version])


def saw_all(main: Path, seen: str, version: str, parts: dict[str, str]) -> bool:
    """Had the wanderer this work and every part that is on main? It has a part when it has its job card, or the commit on main."""
    try:
        later = git("rev-list", f"{seen}..{BASE}", where=main).splitlines()
        known, *needed = [
            set(git("ls-tree", "--name-only", one, "jobs/", where=main).splitlines())
            for one in (seen, version, *(merged for commit, merged in parts.items() if commit in later))
        ]
    except subprocess.CalledProcessError:
        return False   # Git cleaned up what it looked at.
    return set().union(*needed) <= known


def verdict(main: Path, branch: str, version: str) -> str:
    said = {True: "QA says it is ready.", False: "QA says it is NOT ready.", None: "QA hasn't looked at this version."}
    small = last_said(main, branch, CAN_WAIT)
    waiting = ["Small bugs that go on the list in docs/feature-map.md. Tell the person:", *small] if small else []
    unsure = last_said(main, branch, COULD_NOT)
    open_ends = ["NOT TESTED. QA couldn't try this. Tell the person, in plain words:", *unsure] if unsure else []
    return "\n".join([f"{branch}: {said[read(main).get(version)]}", *waiting, *open_ends])
