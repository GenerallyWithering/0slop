"""Runs the checks and the tests on this copy of the project, with the tools installed in the main copy.

    python3 checks/go.py                    the checks, then the tests
    python3 checks/go.py FILE...            only the checks, on these files
    python3 checks/go.py --test TEST...     only these tests, like tests/test_save.py or tests/test_save.py::test_twice
    python3 checks/go.py --start            only in a project that was there before: starts its app, away from the real data
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import computer
import theirs
from place import ADDED, BASE, git, main_copy

NO_TESTS = 5
PASSED = ".git/0slop/passed.json"
MOST_PASSES = 40
MOST_WORKERS = 3
WRITTEN_BY_SCRIPTS = ("jobs/", "docs/plan.md", "docs/next.md", "docs/choices.md", "docs/feature-map.md")
DRAFT = "docs/new-plan.md"
PICTURES = "docs/looks/"
# One merge at a time, from start to end. The notes in docs/ only wait for each other, so a go never waits for a merge.
MERGING, WRITING = ".git/0slop/merging.lock", ".git/0slop/writing.lock"


@contextmanager
def alone(main: Path, name: str, busy: str = "") -> Iterator[None]:
    """Only one program at a time gets past this. It is free again when that one ends, also after a crash."""
    (main / name).parent.mkdir(exist_ok=True)
    with (main / name).open("w") as held:
        if not computer.lock(held, wait=not busy):
            print(busy, flush=True)
            computer.lock(held)
        yield


def write_whole(file: Path, text: str) -> None:
    """Who reads this file gets all of the old text or all of the new one, never half of it."""
    file.parent.mkdir(exist_ok=True)
    draft = file.with_suffix(f".{os.getpid()}")
    draft.write_text(text)
    try:
        draft.replace(file)
    except PermissionError:   # Windows says no while another program reads the old one.
        file.write_text(text)
        draft.unlink()


def unsaved(main: Path) -> str:
    """What isn't committed. The plan that the person is still talking about, with its pictures, doesn't count."""
    return git("status", "--porcelain", "--", ".", f":!{DRAFT}", f":!{PICTURES}", where=main)


def save_in_git(main: Path, names: list[str], message: str) -> None:
    """In a project that was there before, git doesn't see 0Slop's files."""
    if ADDED:
        return
    git("add", *names, where=main)
    if git("diff", "--cached", "--name-only", where=main):
        git("commit", "--quiet", "-m", message, where=main)


def same(main: Path, copy: Path, name: str) -> bool:
    mine, theirs = copy / name, main / name
    return not mine.exists() or (theirs.exists() and computer.text_in(mine) == computer.text_in(theirs))


def get_packages(main: Path, copy: Path) -> str:
    """Installs what this copy needs and the main copy doesn't have, so nobody has to ask. Returns what went wrong."""
    if copy.resolve() == main.resolve():
        return ""
    if not same(main, copy, "requirements.txt"):
        pip = [str(computer.python(main)), "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
        with (main / ".git/0slop-install.lock").open("w") as held:
            computer.lock(held)
            ran = subprocess.run([*pip, "-r", str(copy / "requirements.txt")], capture_output=True, text=True)
        if ran.returncode:
            return f"requirements.txt can't be installed:\n{ran.stdout}{ran.stderr}"
    if same(main, copy, "package.json"):
        return ""
    packages, wanted = copy / "node_modules", hashlib.sha256((copy / "package.json").read_bytes()).hexdigest()
    mark = packages / ".for-this-package-json"
    if computer.is_link(packages):
        packages.unlink()
    if mark.exists() and mark.read_text() == wanted:
        return ""
    shutil.rmtree(packages, ignore_errors=True)
    ran = subprocess.run([computer.command("npm"), "install", "--no-fund", "--no-audit", "--loglevel=error"], cwd=copy, capture_output=True, text=True)
    if ran.returncode:
        return f"package.json can't be installed:\n{ran.stdout}{ran.stderr}"
    mark.write_text(hashlib.sha256((copy / "package.json").read_bytes()).hexdigest())
    return ""


def link_packages(main: Path, copy: Path) -> None:
    """Agents' copies use the web packages of the main copy, so nothing gets installed twice."""
    for name in ("node_modules", "checks/web/node_modules"):
        if (main / name).is_dir() and not (copy / name).exists() and (copy / name).parent.is_dir():
            computer.link(copy / name, main / name)


def worth_reading(errors: str) -> str:
    """A crash names the test first and then prints pages of library names. Everything else ends with what matters."""
    crash = errors.find("Fatal Python error")
    return errors[crash : crash + 2000] if crash >= 0 else errors[-2000:]


def several_at_once() -> list[str]:
    """An app's tests ran one after the other on one core of ten. The other agents need the rest. Tests in one file stay together."""
    return ["-n", str(max(1, min(MOST_WORKERS, (os.cpu_count() or 1) // 2))), "--dist", "loadfile"]


def test(copy: Path, wanted: list[str]) -> tuple[bool, str]:
    """Runs the tests in a pretend home folder and without a screen. conftest.py refuses anything else."""
    main = main_copy(copy)
    if ADDED:
        return theirs.test(main, copy, wanted)
    python = computer.python(main)
    problem = get_packages(main, copy)
    if problem:
        return False, problem
    link_packages(main, copy)
    commands = []
    if list((copy / "tests").rglob("test_*.py")) and not all(name.endswith((".ts", ".tsx")) for name in wanted or ["all"]):
        commands.append(([str(python), "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider", *(wanted or ["tests", *several_at_once()])], (0, NO_TESTS)))
    if (copy / "node_modules/.bin/vitest").exists() and not any(".py" in name for name in wanted):
        commands.append(([*computer.web_tool(copy / "node_modules/.bin", "vitest"), "run", "--passWithNoTests", "--exclude", "checks/**", *wanted], (0,)))
    good, report = True, ""
    with tempfile.TemporaryDirectory() as home:
        safe = {**computer.pretend_home(home), "QT_QPA_PLATFORM": "offscreen", "G_KIT_HOME": home}
        for command, fine in commands:
            ran = subprocess.run(command, cwd=copy, capture_output=True, text=True, env={**os.environ, **safe})
            good = good and ran.returncode in fine
            report += ran.stdout[-4000:] + worth_reading(ran.stderr)
    if not wanted and (not commands or (len(commands) == 1 and "No test files found" in report)):
        report += theirs.HAS_NO_TESTS
    return good, report


def fingerprint(main: Path, copy: Path) -> str:
    """The same for the same files and the same rules. The notes that scripts write at a merge don't count."""
    with tempfile.TemporaryDirectory() as folder:
        index = {**os.environ, "GIT_INDEX_FILE": f"{folder}/index"}
        for command in (["read-tree", "HEAD"], ["add", "--all"]):
            subprocess.run(["git", *command], cwd=copy, env=index, capture_output=True, check=True)
        listed = subprocess.run(["git", "ls-files", "--stage"], cwd=copy, env=index, capture_output=True, text=True, check=True).stdout
    kept = [line for line in listed.splitlines() if not line.partition("\t")[2].startswith(WRITTEN_BY_SCRIPTS)]
    rules = hashlib.sha256()
    for file in sorted((main / "checks").rglob("*")):
        if file.is_file() and not {"node_modules", "__pycache__"} & set(file.parts):
            rules.update(file.read_bytes())
    # What else decides in a project that was there before: how it is tested, and where the work started.
    start = git("merge-base", BASE, "HEAD", where=copy) + theirs.how_it_is_tested() if ADDED else ""
    return hashlib.sha256("\n".join([*kept, rules.hexdigest(), start]).encode()).hexdigest()


def passes(main: Path) -> dict:
    """Without this note everything only runs again, so a broken one is no reason to stop."""
    try:
        return json.loads((main / PASSED).read_text())
    except (OSError, ValueError):
        return {}


def passed_before(main: Path, version: str, every: bool) -> str | None:
    """What was said about exactly this version, if it passed. A failure always runs again."""
    said = passes(main).get(version)
    return said["report"] if said and (said["every"] or not every) else None


def remember_pass(main: Path, version: str, every: bool, report: str) -> None:
    (main / PASSED).parent.mkdir(exist_ok=True)
    with (main / PASSED).with_suffix(".lock").open("w") as held:
        computer.lock(held)
        known = passes(main)
        known.pop(version, None)
        known[version] = {"every": every, "report": report}
        write_whole(main / PASSED, json.dumps(dict(list(known.items())[-MOST_PASSES:])))


def judge(copy: Path, files: list[str], tests: bool = True, every: bool = False) -> tuple[bool, str]:
    """Judges a copy with the rules of the main copy, so a branch can't loosen its own rules."""
    main = main_copy(copy)
    python = computer.python(main)
    if not python.exists():
        return False, f"The tools are not installed. Run: python3 {main}/checks/install.py"
    problem = theirs.get_packages(main, copy) if ADDED else get_packages(main, copy)
    if problem:
        return False, problem
    if not ADDED:
        link_packages(main, copy)
    whole = fingerprint(main, copy) if tests and not files else ""
    before = passed_before(main, whole, every) if whole else None
    if before is not None:
        return True, f"These exact files passed everything already, so nothing ran again.\n{before}"
    checks = subprocess.run(
        [str(python), str(main / "checks/run.py"), "--root", str(copy), *files],
        cwd=copy, capture_output=True, text=True,
    )
    if checks.returncode:
        return False, checks.stdout + checks.stderr
    if not tests:
        return True, checks.stdout
    good, report = theirs.judge(main, copy, every) if ADDED else test(copy, [])
    said = f"{report}\n{checks.stdout}"
    if good and whole:
        remember_pass(main, whole, every or not ADDED, said)
    return good, said


if __name__ == "__main__":
    here = Path(git("rev-parse", "--show-toplevel"))
    if sys.argv[1:] == ["--start"] and ADDED:
        sys.exit(theirs.start(main_copy(here), here))
    testing = sys.argv[1:2] == ["--test"]
    named = [name.partition("::")[0] for name in sys.argv[2:]] if testing else sys.argv[1:]
    start = here if testing else Path.cwd()
    # A test can also have another kind of name, like a pattern. A file is a file.
    missing = [name for name in named if not (start / name).is_file() and not (testing and ((start / name).is_dir() or not name.endswith(theirs.CODE)))]
    if missing:
        print(f"NOTHING WAS CHECKED. There is no file called {', '.join(missing)}.")
        sys.exit(1)
    if testing:
        good, report = test(here, sys.argv[2:])
    else:
        names = [Path(name).resolve().relative_to(here).as_posix() for name in sys.argv[1:]]
        good, report = judge(here, names, tests=not names)
    print(report)
    # The tests come first in the report, so a failed one is easy to miss above the checks.
    only_tests = " Look at the tests, the checks are fine." if "\nAll checks pass." in report else ""
    passed = "What ran passes, but not every test ran. See above." if theirs.ONLY_NEAR in report else "Everything passes."
    print("The checks are fine, but nothing was tested." if good and theirs.HAS_NO_TESTS in report else passed if good else f"SOMETHING FAILS. See above.{only_tests}")
    sys.exit(0 if good else 1)
