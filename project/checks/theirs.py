"""Runs the tests and checks of a project that was there before 0Slop. .0slop/project.json says how.

    python3 checks/theirs.py --prove      runs everything on the project as it is now, and notes what already fails
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import computer
import running
from place import ADDED, BASE, HOME, RELEASE, SENDS, SETTINGS, git, is_test, main_copy
from printed import IN, counted, never_ran, said, says_total, skipped, why_skipped
from printed import failures as failures
from running import minutes

KNOWN = HOME / "known.json"
NOTES = HOME / "docs"
TESTS = SETTINGS.get("tests", {})
QUICK = 120
# From here on, a merge doesn't run all tests each time.
LONG = 600
# The files of the working branch when all tests last ran on them.
ALL_RAN = ".git/0slop/all-ran"
SIGN_OF_LIFE = 60
MOST_FILES, MOST_SAID, MOST_SHOWN = 20, 5000, 30
FAIL_NOW = "These fail now, and didn't before:"
# Goes up when counted() gives a test another name than before.
NAMES = 3
# A check of the project may take this long. How long it took before isn't kept.
LONGEST_CHECK = 60 * 60
HAS_NO_TESTS = "This project has no tests that can run. Nothing shows if a change works, or if it broke something else."
ONLY_NEAR = "Only the tests about this change ran"
NO_START = "0Slop doesn't start this by itself. If it is an app, nobody saw it run, so the person has to open it and try the change."
CODE = (".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".vue", ".svelte", ".go", ".rs", ".rb", ".php", ".java", ".kt", ".cs", ".swift", ".c", ".cc", ".cpp", ".dart", ".ex", ".exs", ".cxx", ".lua")
# In these a test can use a file without naming it: the class is enough, or the folder.
BY_CLASS, BY_FOLDER = (".java", ".kt", ".cs", ".swift", ".php"), (".go",)
TESTS_INSIDE = re.compile(r"^\s*#\[(?:cfg\(test\)|(?:\w+::)*test\b)", re.MULTILINE)   # Rust keeps tests in the file itself


def known() -> dict:
    return json.loads(KNOWN.read_text()) if KNOWN.exists() else {}


def how_it_is_tested() -> str:
    return json.dumps([SETTINGS, known()], sort_keys=True)


def link(main: Path, copy: Path) -> None:
    """An agent's copy only has what git knows. 0Slop and the installed packages come from the project's own folder."""
    if copy.resolve() == main.resolve():
        return
    for name in (".0slop", *SETTINGS.get("link", [])):
        here = copy / name
        if (main / name).exists() and not here.exists() and not computer.is_link(here) and here.parent.is_dir():
            computer.link(here, main / name)


def get_packages(main: Path, copy: Path) -> str:
    """Links the packages of the main copy. When this copy asks for other ones, it gets its own. Returns what went wrong."""
    link(main, copy)
    different = [name for name in SETTINGS.get("packages", []) if (copy / name).exists() and (not (main / name).exists() or (copy / name).read_bytes() != (main / name).read_bytes())]
    if not different or copy.resolve() == main.resolve() or not SETTINGS.get("install"):
        return ""
    mark, wanted = Path(git("rev-parse", "--absolute-git-dir", where=copy)) / "0slop-packages", "".join((copy / name).read_text() for name in different)
    if mark.exists() and mark.read_text() == wanted:
        return ""
    for name in SETTINGS.get("link", []):
        if computer.is_link(copy / name):
            (copy / name).unlink()
    ran = subprocess.run(SETTINGS["install"], shell=True, cwd=copy, capture_output=True, text=True)
    if ran.returncode:
        return f"The packages can't be installed:\n{(ran.stdout + ran.stderr)[-3000:]}"
    mark.write_text(wanted)
    return ""


def run(command: str, copy: Path, home: str, limit: float = LONGEST_CHECK) -> tuple[int, str, bool]:
    """In a pretend home folder, so a test can't reach what the app really saved. The last answer is if it had to be stopped."""
    code, shown, endless = running.run(command, copy, running.away_from_home(home, copy.resolve()), limit)
    # Some tools print whole paths, and those are different every time.
    return code, shown.replace(f"{copy.resolve()}/", "").replace(home, "~"), endless


def changed(copy: Path) -> list[str]:
    """Every file that is new or different since the working branch, also when it isn't committed yet."""
    start = git("merge-base", BASE, "HEAD", where=copy)
    names = git("diff", "--name-only", "--diff-filter=d", start, where=copy).splitlines()
    names += git("ls-files", "--others", "--exclude-standard", where=copy).splitlines()
    return sorted({name for name in names if not name.startswith("0slop-jobs/") and (copy / name).is_file()})


def changed_lines(copy: Path, name: str) -> set[int] | None:
    """The lines of a file that are new or different. None when the whole file is new."""
    start = git("merge-base", BASE, "HEAD", where=copy)
    if subprocess.run(["git", "cat-file", "-e", f"{start}:{name}"], cwd=copy, capture_output=True).returncode:
        return None
    lines: set[int] = set()
    for found in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", git("diff", "--unified=0", start, "--", name, where=copy), re.MULTILINE):
        lines.update(range(int(found[1]), int(found[1]) + int(found[2] or 1)))
    return lines


def tests_about(copy: Path, name: str) -> list[str]:
    """The tests that take in this file, or name it."""
    path = Path(name)
    stem = path.parent.name if path.stem in ("index", "__init__", "mod", "main") else path.stem
    named = rf"\b{re.escape(stem)}\b"
    takes_in = rf"^.*(import|require|from|include|use|open|read|load).*{named}"
    # A test can also start a script by its name. One plain word in quotes can mean anything, so it needs its ending or an _ in it.
    by_name = rf"[\"'/]{re.escape(stem)}({re.escape(path.suffix)}{'|' if re.search('[_-]', stem) else ''})[\"']"
    word = re.compile(named if path.suffix in BY_CLASS else rf"{takes_in}|{by_name}", re.MULTILINE)
    same_name = re.compile(rf"(^|[_.-])(Test)?{re.escape(stem)}(Tests?|TestCase|Spec|IT)?([_.-]|$)")
    tests = [one for one in git("ls-files", "--cached", "--others", "--exclude-standard", where=copy).splitlines() if is_test(one) and one.endswith(CODE) and (copy / one).is_file()]
    beside = [one for one in tests if path.suffix in BY_FOLDER and Path(one).parent == path.parent]
    inside = [name] if path.suffix == ".rs" and TESTS_INSIDE.search((copy / name).read_text(errors="replace")) else []
    return inside + [one for one in tests if one in beside or same_name.search(Path(one).name) or word.search((copy / one).read_text(errors="replace"))]


def nearby(copy: Path) -> list[str]:
    """The tests that this work changed, and then the ones about the files it changed."""
    names = [name for name in changed(copy) if name.endswith(CODE)]
    mine = [name for name in names if is_test(name) and runs(name)]
    about = [test for name in names if not is_test(name) for test in tests_about(copy, name) if runs(test)]
    return list(dict.fromkeys([*mine, *sorted(about, key=lambda name: (copy / name).stat().st_size)]))[: max(MOST_FILES, len(mine))]


def runs(name: str) -> bool:
    """tests/ also holds helpers. pytest only runs files with these names, and every other tool gets what it asked for."""
    file = Path(name).name
    return not name.endswith(".py") or file.startswith("test_") or file.endswith("_test.py")


def untested(copy: Path) -> list[str]:
    """Code that was there before, was changed, and that no test is about."""
    if not TESTS:
        return []
    return [name for name in changed(copy) if name.endswith(CODE) and not is_test(name) and changed_lines(copy, name) and not tests_about(copy, name)]


def every_command() -> list[str]:
    """What runs all tests. A project with several test tools has a list, because each one has to run."""
    every = TESTS.get("all") or []
    return [every] if isinstance(every, str) else every


@dataclass
class Ran:
    said: str = ""
    failed: Counter[str] = field(default_factory=Counter)
    silent: str = ""              # why this run proves nothing, like a command that stopped before the tests ran
    left_out: int = 0
    reasons: Counter[str] = field(default_factory=Counter)   # why tests were left out
    totals: list[str] = field(default_factory=list)   # the commands that ended with how many tests ran


def run_tests(commands: list[str], copy: Path, seconds: float | None) -> Ran:
    """All of these commands. `seconds` is how long they took before, or None when nobody knows."""
    done = Ran()
    for command in commands:
        with tempfile.TemporaryDirectory() as home:
            code, shown, endless = run(command, copy, home, running.longest(seconds))
        done.said += shown[-MOST_SAID:]
        done.left_out += skipped(shown)
        done.reasons += why_skipped(shown)
        names = counted(shown) if code else Counter()
        done.failed += names
        if says_total(shown):
            done.totals.append(command)
        done.silent = done.silent or running.proves_nothing(command, code, shown, endless, bool(names), copy, seconds, command in known().get("totals", []))
    return done


def new_failures(failed: Counter[str]) -> list[str]:
    """What fails more often than before 0Slop came. A list from an older version has no numbers, and no files for some tests."""
    before = known().get("tests", [])
    times = known().get("times")
    if times is None:
        return sorted(name for name in failed if name not in before and name.rpartition(IN)[0] not in before)
    return sorted(f"{name} (fails {failed[name]} times now, and {times[name]} before)" if name in times else name for name in failed - Counter(times))


def why_alone(copy: Path) -> str:
    """Why only one copy may be tested at a time. project.json can say it, and otherwise the project's own files do."""
    if "alone" in TESTS:
        return "project.json says so" if TESTS["alone"] else ""
    return running.why_alone(copy, every_command(), [name for name in git("ls-files", where=copy).splitlines() if is_test(name) and name.endswith(CODE)])


def test(main: Path, copy: Path, wanted: list[str]) -> tuple[bool, str]:
    """Only these tests, or all of them. What failed before 0Slop came doesn't count."""
    if not every_command():
        return True, HAS_NO_TESTS
    problem = get_packages(main, copy)
    if problem:
        return False, problem
    running.hide_own_tests(main)
    commands = for_these(copy, wanted)
    with running.turn(main, copy, commands, bool(why_alone(copy))) as taken:
        if taken:
            return False, taken
        done = run_tests(commands, copy, known().get("seconds"))
    if done.silent:
        return False, done.silent
    if not done.failed:
        return True, done.said[-1500:]
    new = new_failures(done.failed)
    if not new:
        return True, f"{done.said[-1500:]}\nOnly tests fail that already failed before 0Slop came: {', '.join(sorted(done.failed))}"
    shown = "\n".join(new[:MOST_SHOWN])
    return False, "\n".join(filter(None, [done.said[-5000:], f"{FAIL_NOW}\n{shown}", other_names()]))


def for_these(copy: Path, files: list[str]) -> list[str]:
    """The commands for only these tests, or for all of them when the project can't run one alone."""
    some = TESTS.get("some")
    if not (some and files):
        return every_command()
    groups: dict[Path | None, list[str]] = {}   # By conftest.py: together, `from conftest import` can find the wrong one.
    for file in files:
        helper = next((above for above in Path(file).parents if file.endswith(".py") and (copy / above / "conftest.py").is_file()), None)
        groups.setdefault(helper, []).append(file)
    return [some.replace("{files}", " ".join(map(computer.quote, group))) for group in groups.values()]


def their_checks(copy: Path) -> tuple[bool, str]:
    """The project's own checks. Only what they didn't say before counts. Line numbers move, so numbers don't count."""
    before = known().get("checks", {})
    for command in SETTINGS.get("checks", []):
        with tempfile.TemporaryDirectory() as home:
            code, shown, endless = run(command, copy, home)
        if endless:
            return False, f"This project's own check didn't end, and was stopped after {minutes(LONGEST_CHECK)}: {command}\n{shown[-3000:]}"
        fresh = said(shown, copy) - Counter(before.get(command, {}))
        if code and (fresh or command not in before):
            missing = running.what_is_missing(command, code, shown, copy)
            return False, f"This project's own check fails: {command}\n{missing}{shown[-3000:]}"
    return True, ""


def takes_long() -> bool:
    return known().get("seconds", 0) > LONG


def all_now(copy: Path, finishes: bool) -> bool:
    """Do all tests run at this merge? When they take long, the ones about the change are enough, until a feature is finished."""
    if not takes_long() or finishes or (SENDS and not RELEASE):
        return True
    changes = git("diff", "--name-only", git("merge-base", BASE, "HEAD", where=copy), where=copy).splitlines()
    touched = {name for name in changes if not name.endswith(".md")}
    # Nothing shows who used a file that is gone, and new packages reach everything.
    reaches_far = touched.difference(changed(copy)) or touched.intersection(SETTINGS.get("packages", []))
    return bool(touched) and bool(reaches_far or not nearby(copy))


def note_all_ran(main: Path, report: str) -> None:
    if takes_long() and ONLY_NEAR not in report:
        (main / ALL_RAN).write_text(git("rev-parse", f"{BASE}^{{tree}}", where=main))


def all_ran(main: Path) -> bool:
    """Did all tests run on the working branch as it is now? Quick ones run at every merge."""
    note = main / ALL_RAN
    return not takes_long() or (note.exists() and note.read_text() == git("rev-parse", f"{BASE}^{{tree}}", where=main))


def judge(main: Path, copy: Path, every: bool) -> tuple[bool, str]:
    """All tests, or only the ones about the change, unless all of them are quick."""
    good, shown = their_checks(copy)
    if not good:
        return False, shown
    if every or known().get("seconds", 0) <= QUICK or not TESTS.get("some"):
        good, shown = test(main, copy, [])
        more = "\nAll tests ran now. The merges before this only ran the tests about their own change, so an earlier job can be the reason too."
        return good, shown + ("" if good or not takes_long() else more)
    near = nearby(copy)
    good, shown = test(main, copy, near) if near else (True, "No test is about this change.")
    later = "All of them run before it is merged."
    if takes_long():
        later = f"All of them take {minutes(known()['seconds'])}, so they run when a feature is finished and before a release. To run them now: python3 checks/go.py --test"
    return good, f"{shown}\n{ONLY_NEAR}, in {len(near)} files{' (never more for one job)' if len(near) >= MOST_FILES else ''}. {later}"


@contextmanager
def busy(step: str) -> Iterator[None]:
    """Says what happens now, and that it still happens. Also when nobody reads it live, so it goes out right away."""
    print(step, flush=True)
    began, done = time.monotonic(), threading.Event()

    def tell() -> None:
        while not done.wait(SIGN_OF_LIFE):
            print(f"Still busy, {minutes(time.monotonic() - began)} now: {step.partition('.')[0]}", flush=True)

    teller = threading.Thread(target=tell, daemon=True)
    teller.start()
    try:
        yield
    finally:
        done.set()
        teller.join()


def misses_a_mistake(copy: Path, before: Counter[str], seconds: float) -> tuple[str, str]:
    """Breaks one file on purpose. Tests that still pass look at other code than this copy, so they would prove nothing.

    Returns why nothing is proven, and otherwise what was tried."""
    names = [name for name in git("ls-files", where=copy).splitlines() if name.endswith(CODE) and not is_test(name) and (copy / name).stat().st_size > 20]
    broken = {one.partition("::")[0] for one in before}
    blocked = ""
    for name in sorted(names, key=lambda one: -(copy / one).stat().st_size)[:40]:
        tests = [one for one in tests_about(copy, name) if runs(one) and Path(name).stem in Path(one).name][:MOST_FILES]
        if not tests:
            continue
        if broken.issuperset(tests):
            blocked = blocked or name
            continue
        kept = (copy / name).read_bytes()
        (copy / name).write_text("0slop broke this file on purpose ((( to see if the tests notice\n")
        done = run_tests(for_these(copy, tests), copy, seconds)
        (copy / name).write_bytes(kept)
        if done.silent or done.failed - before:
            return "", f"{name} was broken on purpose in an extra copy, and the tests noticed."
        return (
            f"NOT PROVEN. {name} was broken on purpose in an extra copy of the project, and its tests still pass: {', '.join(tests)}\n"
            "So they test the code in another folder. That happens when the project itself is installed in the shared packages. "
            'Point the tests at the copy, like "env": {"PYTHONPATH": "{copy}/src"}, or take that folder out of link.', ""
        )
    if blocked:
        return (
            f"NOT PROVEN. In a fresh copy of the project, every test about {blocked} fails already, so nothing would show what broke.\n"
            "Do they pass in the project's own folder? Then something is missing in the copy that git doesn't have, like a file that the installation makes. "
            "Add it to link in project.json.", ""
        )
    return "", "No test has the name of a file in the app, so nobody tried if the tests notice a mistake. Try that yourself in a copy."


def prove(main: Path) -> str:
    """The commands in project.json have to work before anything is built on them."""
    noted: dict = {"tests": [], "times": {}, "checks": {}, "seconds": 0, "names": NAMES, "totals": []}
    tried, done, last, alone = "", Ran(), known().get("seconds"), ""
    running.hide_own_tests(main)
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder).resolve() / "before"
        git("worktree", "add", "--quiet", "--detach", str(copy), BASE, where=main)
        try:
            link(main, copy)
            for command in SETTINGS.get("checks", []):
                with busy(f"The project's own check: {command}"), tempfile.TemporaryDirectory() as home:
                    code, shown, endless = run(command, copy, home)
                if code in (126, 127) or endless:
                    what = "doesn't end" if endless else "can't start"
                    return f"NOT PROVEN. This check {what}: {command}\n{running.what_is_missing(command, code, shown, copy)}{shown[-2000:]}"
                if code:
                    noted["checks"][command] = said(shown, copy)
            if every_command():
                alone = why_alone(copy)
                with running.turn(main, copy, every_command(), bool(alone)) as taken:
                    if taken:
                        return f"NOT PROVEN. {taken}"
                    began = time.monotonic()
                    with busy(f"All tests of the project, one time. {f'Last time that took {minutes(last)}' if last else 'Nobody knows yet how long that takes. In a large project it can be an hour'}."):
                        done = run_tests(every_command(), copy, None)
                    noted["seconds"] = round(time.monotonic() - began)
                    noted.update(tests=sorted(done.failed), times=done.failed, totals=done.totals)
                    if done.silent:
                        return f"NOT PROVEN. {done.silent}"
                    again = f"only the tests about it, at most {MOST_FILES} files" if TESTS.get("some") else f"all tests again, {minutes(noted['seconds'])}"
                    with busy(f"Breaks one file on purpose in an extra copy, to see if the tests notice. This runs {again}."):
                        missed, tried = misses_a_mistake(copy, done.failed, noted["seconds"])
                if missed:
                    return f"{missed}\nThe tests said:\n{done.said[-1500:]}"
        finally:
            computer.drop_links(copy)
            subprocess.run(["git", "worktree", "remove", "--force", str(copy)], cwd=main, capture_output=True)
            shutil.rmtree(copy, ignore_errors=True)
    KNOWN.write_text(json.dumps(noted, indent=2, ensure_ascii=False))
    failing = "\n".join(f"- {name}{f' ({times} times)' if times > 1 else ''}" for name, times in sorted(done.failed.items())) or "None."
    noisy = "\n".join(f"- {command}" for command in noted["checks"]) or "None."
    took = f"All tests took {noted['seconds']} seconds. {tried}\nTests that already fail:\n{failing}" if every_command() else HAS_NO_TESTS
    return "\n".join(filter(None, [f"PROVEN. {took}", never_ran(done.left_out, done.reasons), what_long_means(), one_at_a_time(alone), f"Checks that already complain:\n{noisy}", never_started()]))


def one_at_a_time(why: str) -> str:
    """Written down, so it stays the same, and the person or the lead can change it."""
    if not why:
        return ""
    if "alone" not in TESTS:
        file = HOME / "project.json"
        settings = json.loads(file.read_text())
        settings["tests"]["alone"] = True
        file.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    return f"These tests run in one copy at a time, because {why}. Builders who finish together wait for each other. Is that not needed? Then put \"alone\": false under tests in .0slop/project.json. Tell the person."


def other_names() -> str:
    """0Slop gave some failed tests another name before. Then an old failure looks like a new one."""
    if not known().get("tests") or known().get("names") == NAMES:
        return ""
    return "0Slop names failed tests in a better way now, so its list of old failures has to be made again: python3 checks/theirs.py --prove"


def what_long_means() -> str:
    if not takes_long():
        return ""
    if not TESTS.get("some"):
        return "All tests take long, and tests.some in project.json is empty. So all of them run each time that an agent is done. Fill it in if one file can be tested alone."
    if SENDS and not RELEASE:
        return "All tests take long, and still run at every merge, because each merge goes to GitHub, where people may download it. With a release branch, most merges only run the tests about their change."
    return "All tests take long. So a merge only runs the ones about its change. All of them run when a feature is finished, and before a release."


def never_started() -> str:
    return "" if SETTINGS.get("start") or not ADDED else NO_START


def not_tested(report: str) -> str:
    """What nobody can test here, from what the tests said. The person hears it at every merge, or finished sounds like it works."""
    near = next((line for line in report.splitlines() if line.startswith(ONLY_NEAR)), "")
    missing = "\n".join(filter(None, [HAS_NO_TESTS if HAS_NO_TESTS in report else "", near, never_started()]))
    return f"NOT TESTED. Tell the person this, in plain words, before you say that it is done:\n{missing}" if missing else ""


def why_not_proven() -> str:
    if not ADDED or (KNOWN.exists() and not other_names()):
        return ""
    if KNOWN.exists():
        return other_names()
    return "Nobody ran this project's own tests yet, so nothing would show what broke. First run: python3 checks/theirs.py --prove"


def start(main: Path, copy: Path) -> int:
    """Runs until it is stopped. The pretend home folder stays, so what was saved is there the next time."""
    if not SETTINGS.get("start"):
        print(f"project.json doesn't say how this app starts. {NO_START}")
        return 1
    problem = get_packages(main, copy)
    if problem:
        print(problem)
        return 1
    home = Path(tempfile.gettempdir()) / f"0slop-start-{copy.name}"
    home.mkdir(exist_ok=True)
    print(f"What the app saves goes to {home}", flush=True)
    return subprocess.run(SETTINGS["start"], shell=True, cwd=copy, env=running.away_from_home(str(home), copy.resolve(), SETTINGS.get("start_env"))).returncode


def install(main: Path, before: str) -> str:
    names = SETTINGS.get("packages", [])
    if names and SETTINGS.get("install") and git("diff", "--name-only", before, BASE, "--", *names, where=main):
        ran = subprocess.run(SETTINGS["install"], shell=True, cwd=main, capture_output=True, text=True)
        if ran.returncode:
            return f"NOT INSTALLED. The app may not start. This failed:\n{(ran.stdout + ran.stderr)[-3000:]}"
    return "If the app is open, quit it and open it again."


def remember_notes(main: Path, commit: str) -> None:
    """git doesn't have the notes, so an undo needs the ones from before."""
    if ADDED:
        shutil.copytree(main / ".0slop/docs", main / ".git/0slop/before" / commit, dirs_exist_ok=True)


def notes_from_before(main: Path, commit: str) -> str:
    """Puts back what only merges write. Returns the plan of then: the person can have said go to another one since."""
    old = main / ".git/0slop/before" / commit
    if not ADDED or not old.is_dir():
        return ""
    for name in ("feature-map.md", "choices.md"):
        if (old / name).exists():
            shutil.copyfile(old / name, main / ".0slop/docs" / name)
    return (old / "plan.md").read_text() if (old / "plan.md").exists() else ""


def bring_notes(main: Path, copy: Path) -> None:
    """The merge writes in a copy of the notes first, so a merge that is refused changes nothing."""
    if ADDED:
        shutil.copytree(main / ".0slop/docs", copy / ".0slop/docs")


def keep_notes(main: Path, copy: Path) -> None:
    if ADDED and (copy / ".0slop").is_dir() and not computer.is_link(copy / ".0slop"):
        shutil.copytree(copy / ".0slop/docs", main / ".0slop/docs", dirs_exist_ok=True)


if __name__ == "__main__":
    if sys.argv[1:] != ["--prove"] or not ADDED:
        sys.exit(__doc__)
    result = prove(main_copy(Path.cwd()))
    print(result)
    sys.exit(0 if result.startswith("PROVEN") else 1)
