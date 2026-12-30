"""Runs the new tests a few more times. A test that sometimes fails on the same version stops every merge after it."""

import time
from pathlib import Path

import theirs
from go import fingerprint, passed_before, remember_pass, test

from place import BASE, git, is_test, main_copy

MORE_TIMES = 3
# Slow tests run fewer times, or one job waits for minutes.
ENOUGH = 90


def new_tests(copy: Path) -> list[str]:
    """Test files that this work made or changed."""
    names = git("diff", "--name-only", "--diff-filter=d", f"{BASE}...HEAD", where=copy).splitlines()
    return [name for name in names if is_test(name) and name.endswith(theirs.CODE) and theirs.runs(name)]


def problem_in(copy: Path) -> str:
    """Only after everything passed once: then a failure now means that a test is shaky."""
    tests, main = new_tests(copy), main_copy(copy)
    version = f"steady {fingerprint(main, copy)}"
    if not tests or passed_before(main, version, every=False) is not None:
        return ""
    began = time.monotonic()
    for turn in range(1, MORE_TIMES + 1):
        good, report = test(copy, tests)
        if not good:
            return (
                f"These new tests passed before, and failed when they ran {turn} more time{'s' if turn > 1 else ''} on the same version: {', '.join(tests)}\n"
                "Such a test stops everybody's merge later. Find out what it doesn't wait for. Let the test wait until it can see that the screen or the file "
                f"is ready, never for a fixed time. Can the person run into it too? Then it is a bug in the app.\n{report}"
            )
        if time.monotonic() - began > ENOUGH:
            break
    remember_pass(main, version, every=False, report="")
    return ""
