"""Reads what test tools print: which tests failed, and how many were skipped."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

COLORS = re.compile(r"\x1b\[[\d;?]*[A-Za-z]")
FAILED_TAP = r"^\s*not ok \d+ -? ?(?!.* # (?:TODO|SKIP))(.+?)(?: # time=.*)?$"
# How each test tool names a test that failed. Times and line numbers move, so they stay out of the name.
FAILED = [
    r"^\s*● (?!Console$)(.+)$",                            # Jest
    r"^\s*(?:FAIL|×|✕|✗|✖)\s+(?!failing tests:|.* # (?:TODO|SKIP))(.+?)(?:\s+\(?[\d.]+ ?m?s\)?)?$",   # Vitest, Node, AVA
    r"^\s*--- FAIL: (\S+)",                                # Go
    r"^test (.+) \.\.\. FAILED$",                          # Rust
    FAILED_TAP,
    r"^rspec \S+ # (.+)$",                                 # RSpec
    r"^(?:Failure|Error): (test.*?\([\w:]+\))",            # test-unit for Ruby
    r"^\d+\) (\S+::.+)$",                                  # PHPUnit
    r"^\s+FAILED {2}(\S+ > .+)$",                          # Pest
    r"^\[ERROR\]\s+(?!Tests run)(\S.*?)(?: --)?\s+Time elapsed: .*<<< (?:FAILURE|ERROR)!",   # Maven
    r"^\[ERROR\] {3}([\w$]+\.[^\s:]+)",                    # Maven, at the end, with the class
    r"^(\S.* > .+) FAILED$",                               # Gradle
    r"^> Task (\S+) FAILED$",                              # Gradle, also when it can't be built
    r"^\s*Failed (.+?) \[",                                # .NET
    r"^failed (?!with )(.+?) \([\d\w ]+\)$",               # .NET 10, with its new test platform
    r"^\s+\d+ - (.+) \((?:Failed|Timeout|Not Run|SEGFAULT|ILLEGAL|INTERRUPT|NUMERICAL|OTHER_FAULT|Subprocess aborted)\)",   # CTest
    r"^\[  FAILED  \] ([^\s,]+\.[^\s,]+)",                 # GoogleTest
    r"Test Case '(.+?)' failed",                           # Swift, XCTest
    r"^\S+\s+Test (?!run with |case passing )(.+?) failed after",   # Swift Testing
    r"^ {2}(\S+_test\.dart: .+)$",                         # Dart
    r"^\s*\d+\) ((?:test|property|doctest) .+ \([\w.]+\))$",   # Elixir
]
# These names say where the test is, so the same name is the same test. Printed twice is still one.
FAILED_ONCE = [
    r"^(?:FAILED|ERROR) (?!\()(\S.*?)(?: - .*)?$",         # pytest
    r"^\s*\d+\) ((?:\[.+?\] › )?\S+?)(?::\d+)+( › .+?)[\s─]*$",   # Playwright
    r"^(?:FAIL|ERROR): (.+)$",                             # unittest
]
# These need more than one line.
FAILED_BLOCKS = [
    r"^ +\d+\) (?!Failure:|Error:)(\S.*(?:\n {7,}\S.*)*):\n",               # Mocha
    r"^\d+\) (.+)\n {2}Message:",                                           # Jasmine
    r"^(?:\s*\d+\) )?(?:Failure|Error):\n(\S.*?#test_.+?)(?: \[.*\])?:$",   # Minitest
]
# PHPUnit also numbers the tests that it skipped or has something to say about.
NOT_FAILED = r"^There (?:was|were) \d+ (?!failure|error).*?(?=^--$|^There |^\S*!$|\Z)"

# Between the name of a test and its file, for tools that print the file on another line.
IN = ", in "
# These tools didn't get to all tests, so what they didn't say means nothing. A tool that also goes on after this isn't here.
STOPPED = re.compile(
    r"^!+ (?:Interrupted: \d+ errors? during collection|stopping after \d+ failures?) !+$"   # pytest
    r"|^error(?:\[E\d+\])?: could not compile .*"                 # Rust
    r"|^.*process didn't exit successfully: (?!.*\(exit status: 101\)).*"                 # Rust, when a test ends the program
    r"|^0 examples, .*errors? occurred outside of examples$"      # RSpec
    r"|^\[ERROR\] COMPILATION ERROR.*"                            # Maven
    r"|^.*The forked VM terminated without .*"                    # Maven, when a test ends the program
    r"|^.*Process 'Gradle Test Executor \d+' finished with non-zero exit value.*"
    r"|^Build FAILED\.$|^.*(?:Test host process crashed|The active test run was aborted).*"   # .NET
    r"|^.*unexpected signal code \d+.*"                           # Swift
    r"|^== Compilation error in file .*"                          # Elixir
    r"|^\s*Testing stopped early after \d+ maximum allowed failures.*"   # Playwright
    r"|^Bail out!.*",                                             # TAP
    re.MULTILINE,
)
# What a tool always says when it is done, also when everything passes.
TOTAL = re.compile(r"^=*\s*(?:\d+ \w+, )*\d+ (?:passed|failed|skipped|passing|failing)\b|^Ran \d+ tests? in|^[#ℹ] tests \d|^test result:|^\s*Tests:? +\d|^\d+ (?:examples?|specs?|runs|tests), ", re.MULTILINE)

SKIPPED = re.compile(r"(\d+) (?:skipped|skips|ignored|pending)\b|\b[Ss]kipped[ :=]+(\d+)|^\S+ \+\d+ ~(\d+)")
# These tools give a total for each part of the project. The other ones end with one for everything.
TOTAL_OF_A_PART = re.compile(r"test result:|(Passed|Failed|Skipped)!")


def failures(output: str) -> set[str]:
    return set(counted(output))


def counted(output: str) -> Counter[str]:
    """The tests that failed, and how many times each name did. Two files can have a test with the same name."""
    text = re.sub(NOT_FAILED, "", plain(output), flags=re.MULTILINE | re.DOTALL)
    lines = text.splitlines()
    found: Counter[str] = Counter()
    # One test can fit two of these, so they aren't added up.
    for one in FAILED:
        found |= Counter("".join(match.groups()).strip() for line in lines if (match := re.search(one, line)))
    for one in FAILED_ONCE:
        found |= Counter({"".join(match.groups()).strip() for line in lines if (match := re.search(one, line))})
    for one in FAILED_BLOCKS:
        # Minitest counts its tests, so a new one gives the others another number.
        found |= Counter(re.sub(r"#test_\d{4}_", "#test_", " ".join(match[1].split())) for match in re.finditer(one, text + "\n", re.MULTILINE))
    found |= Counter(ticked(text))
    placed = [*in_node(lines), *in_jest(lines), *in_go(lines)]
    for name, _ in placed:
        found.pop(name, None)
    found |= Counter(f"{name}{IN}{file}" for name, file in placed)
    found |= Counter(halfway(lines))
    # Gradle's test task without a test: the tests crashed, and that is never an old failure.
    return Counter() if all(re.fullmatch(r"(:[\w-]+)*:\w*[tT]est", name) for name in found) else found


def plain(output: str) -> str:
    return "\n".join(COLORS.sub("", line).rstrip() for line in output.splitlines())


def in_node(lines: list[str]) -> Iterator[tuple[str, str]]:
    """Node says the file on the line above a test in its list, and under it in the other way that it prints."""
    name = ""
    for above, line in zip(["", *lines], lines):
        place, failed = re.match(r"test at (.+?):\d+:\d+$", above), re.match(FAILED_TAP, line)
        listed = re.match(r"✖ (?!.* # (?:TODO|SKIP))(.+?)(?: \([\d.]+ms\))?$", line)
        if place and listed:
            yield listed[1], place[1]
        name = failed[1] if failed else "" if line.strip() == "..." else name
        under = re.match(r"\s+location: '(.+?):\d+:\d+'$", line)
        if name and under:
            yield name, under[1]


def in_jest(lines: list[str]) -> set[tuple[str, str]]:
    file, found = "", set()
    for line in lines:
        header = re.match(r"FAIL (?:.* )?([^\s>]+\.\w+)(?: \([\d.]+ m?s\))?$", line)
        failed = re.match(r"\s*● (?!Console$)(.+)$", line)
        file = header[1] if header else file
        if failed and file:
            found.add((failed[1], file))
    return found


def go_packages(lines: list[str]) -> Iterator[tuple[str, list[str]]]:
    """Each Go package that failed, with what it printed. Its name comes last."""
    said: list[str] = []
    for line in lines:
        end = re.match(r"(ok  |FAIL|\?   )\t(\S+)(\t[\d.]+s)?", line)
        if end and end[1] == "FAIL" and end[3]:
            yield end[2], said
        said = [] if end else [*said, line]


def in_go(lines: list[str]) -> set[tuple[str, str]]:
    return {(match[1], package) for package, said in go_packages(lines) for line in said if (match := re.match(r"\s*--- FAIL: (\S+)", line))}


def halfway(lines: list[str]) -> list[str]:
    """Go says FAIL by itself after the last test of a package. Without that, one test ended the program, and the ones after it never ran."""
    return [f"{package} stopped before all its tests ran" for package, said in go_packages(lines) if "FAIL" not in said]


def stopped(output: str, code: int) -> str:
    """The line that says that not all tests ran. Then "only old failures" would be a guess."""
    found = STOPPED.search(plain(output))
    if code and found:
        return found[0].strip()
    # How a shell says that a program was ended from outside, or crashed.
    return f"A program crashed, with code {code}" if code < 0 or 128 < code < 160 else ""


def says_total(output: str) -> bool:
    return bool(TOTAL.search(plain(output)))


def skipped(output: str) -> int:
    """How many tests the tool says that it left out."""
    lines = [COLORS.sub("", line).strip() for line in output.splitlines()]
    found = [(line, int(next(filter(None, match.groups())))) for line in lines if not line.startswith(("Test Suites", "Test Files")) and (match := SKIPPED.search(line))]
    parts = [number for line, number in found if TOTAL_OF_A_PART.match(line)]
    return sum(parts) if parts else found[-1][1] if found else 0


def why_skipped(output: str) -> Counter[str]:
    """The reasons that pytest prints for tests it left out. Other tools only say how many."""
    found: Counter[str] = Counter()
    for times, reason in re.findall(r"^SKIPPED \[(\d+)\] .+?:\d+: (.+)$", plain(output), re.MULTILINE):
        found[reason.strip()] += int(times)
    return found


def never_ran(left_out: int, reasons: Counter[str]) -> str:
    if not left_out:
        return ""
    why = "The reasons:" + "".join(f"\n- {reason} ({times} times)" for reason, times in reasons.most_common(5)) if reasons else "Find out why."
    return f"""{left_out} {'test was' if left_out == 1 else 'tests were'} skipped. A skipped test proves nothing. {why}
Is something missing on this computer? Install it now, add it to "install" in project.json, and run this again. Tell the person what still isn't tested."""


def ticked(text: str) -> set[str]:
    """PHPUnit's list with ticks and crosses. The class stands above its tests."""
    found, above = set(), ""
    for line in text.splitlines():
        above = line if line[:1].strip() else above
        if line.startswith(" ✘ "):
            found.add(f"{above}: {line[3:]}")
    return found


def said(shown: str, copy: Path) -> Counter:
    plain = COLORS.sub("", shown).replace(str(copy.resolve()), "").replace(str(copy), "")
    return Counter(line for line in (re.sub(r"\d+", "0", line).strip() for line in plain.splitlines()) if line)
