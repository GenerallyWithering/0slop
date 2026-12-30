"""Runs the tests of a project that was there before 0Slop: never without an end, and one copy at a time when they can't share.

theirs.py says what to run. commands.py uses the first half to suggest what goes in project.json.
"""

from __future__ import annotations

import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import computer
from place import ADDED, SETTINGS
from printed import says_total, stopped

QUEUE = ".git/0slop/tests.lock"
# Five builders at once make every suite slower, so a run may take this many times as long as the first one.
TIMES = 6
SHORTEST = 120
# When nobody knows yet how long it takes.
UNKNOWN = 4 * 60 * 60
LAST_WORDS = 5
# Tests in these can run in several copies at once, unless they start a site.
SHARES = re.compile(
    r"\b(pytest|unittest|go test|cargo test|vitest|jest|mocha|jasmine|ava|react-scripts test|rspec|rake test|phpunit|pest|mvnw?|gradlew?|dotnet test|ctest|swift test|(dart|flutter) test)(?=[\s;)\"']|$)"
    r"|\bnode\b.* --test\b|\bruby -Ilib"
)
STARTS_A_SITE = re.compile(r"\b(playwright|cypress|wdio|nightwatch|testcafe|start-server-and-test|start-test|runserver|docker|docker-compose)\b")
BEHIND = re.compile(r"(?<![&>|])&(?![&>])")
OPENS = re.compile(r"\b(listen|bind|HTTPServer|TCPServer|create_server|make_server|run_server|ListenAndServe|runserver|TcpListener::bind)\b[^\n]*(?<![\d.])[1-9]\d{3,4}(?![\d.])")
SCREEN_SETTINGS = ("playwright.config.ts", "playwright.config.js", "playwright.config.mjs", "playwright.config.cjs", "playwright.config.mts")
PORT = re.compile(r"(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]):(\d{2,5})|\bport:\s*(\d{2,5})|start-(?:server-and-)?test\b.*?:(\d{2,5})")


# 0Slop's own toolbox has tests too, and a test tool that goes through every folder would run them.
TOOLBOX = ".claude/pstack"
TOOLBOX_TESTS = re.compile(r"(^|/)(tests?|__tests__)/|(^|/)test[_-][^/]*$|[^/][._-](test|spec)\.\w+$")


# ---------- can two copies run them at the same time?


def text_of(file: Path) -> str:
    return file.read_text(errors="replace") if file.is_file() else ""


def folder_of(root: Path, command: str) -> Path:
    found = re.search(r"\bcd ([^\s&;]+) *&&", command)
    return root / found[1].strip("'\"") if found else root


def whole(where: Path, command: str, deep: int = 3) -> str:
    """The command, with what "npm test" and "make test" really run."""
    said = command
    try:
        scripts = json.loads(text_of(where / "package.json") or "{}").get("scripts", {})
    except ValueError:
        scripts = {}
    more = [scripts[name] for name in re.findall(r"\b(?:npm|pnpm|yarn|bun)(?: run)? (?:-\S+ )*([\w:.-]+)", command) if isinstance(scripts.get(name), str)]
    for tool, name in re.findall(r"\b(make|just) ([\w-]+)", command):
        recipe = re.search(rf"^{re.escape(name)}\b[^:=\n]*:(?!=)[^\n]*\n((?:[ \t]+[^\n]*(?:\n|\Z))*)", text_of(where / {"make": "Makefile", "just": "justfile"}[tool]), re.MULTILINE)
        more += [recipe[1]] if recipe else []
    return "\n".join([said, *(whole(where, one, deep - 1) for one in more if deep)])


def why_alone(root: Path, commands: list[str], tests: list[str]) -> str:
    """Why these tests can't run in two copies at the same time. Nothing when they can."""
    for command in commands:
        runs = whole(folder_of(root, command), command)
        site = STARTS_A_SITE.search(runs)
        if site:
            return f"{site[1]} starts something that a second copy would use too"
        if BEHIND.search(runs):
            return f"this starts something in the background: {command}"
        if not SHARES.search(runs):
            return f"nobody knows what this starts: {command}"
    opens = next((name for name in tests if OPENS.search(text_of(root / name))), "")
    return f"{opens} opens a fixed port" if opens else ""


def ports(root: Path, commands: list[str]) -> set[int]:
    """Where the tests start a site of their own. Without webServer, somebody else has to start it."""
    found = set()
    for command in commands:
        where = folder_of(root, command)
        runs = whole(where, command)
        settings = "".join(text_of(where / name) for name in SCREEN_SETTINGS) if "playwright" in runs else ""
        found |= {int(next(filter(None, match.groups()))) for match in PORT.finditer((settings if "webServer" in settings else "") + runs)}
    return found


def answers(port: int) -> bool:
    try:
        socket.create_connection(("localhost", port), timeout=1).close()
    except OSError:
        return False
    return True


@contextmanager
def turn(main: Path, root: Path, commands: list[str], alone: bool) -> Iterator[str]:
    """Waits until no other copy tests, when that is needed. Gives the reason when the tests would look at somebody else's site."""
    if not alone:
        yield ""
        return
    (main / QUEUE).parent.mkdir(exist_ok=True)
    with (main / QUEUE).open("w") as held:
        if not computer.lock(held, wait=False):
            # Not on stdout, because Claude Code reads what a hook says there.
            print("Another copy of this project is being tested now. This one waits for its turn.", file=sys.stderr, flush=True)
            computer.lock(held)
        taken = sorted(filter(answers, ports(root, commands)))
        yield "" if not taken else (
            f"NOTHING WAS TESTED. Something answers at localhost:{taken[0]} already, and the tests would look at that and not at this copy. "
            "Did you start it? Then stop it, and run this again. Otherwise tell the person to close it."
        )


# ---------- running with an end


def away_from_home(home: str, copy: Path, more: dict[str, str] | None = None) -> dict[str, str]:
    extra = {name: value.replace("{home}", home).replace("{copy}", str(copy)) for name, value in {**SETTINGS.get("env", {}), **(more or {})}.items()}
    # Tools that were installed for this user are still found: their folders are in PATH, and these two hold their downloads.
    real = Path.home()
    kept = {"PLAYWRIGHT_BROWSERS_PATH": str(computer.browser_downloads(real)), "CARGO_HOME": str(real / ".cargo"), "RUSTUP_HOME": str(real / ".rustup"), "GOMODCACHE": str(real / "go/pkg/mod")}
    caches = real / ("Library/Caches" if sys.platform == "darwin" else ".cache")
    kept.update(GRADLE_USER_HOME=str(real / ".gradle"), MAVEN_USER_HOME=str(real / ".m2"), NUGET_PACKAGES=str(real / ".nuget/packages"), PUB_CACHE=str(real / ".pub-cache"))
    kept.update(MIX_HOME=str(real / ".mix"), HEX_HOME=str(real / ".hex"), GOCACHE=str(caches / "go-build"), COMPOSER_CACHE_DIR=str(caches / "composer"), COREPACK_HOME=str(real / ".cache/node/corepack"))
    kept = {name: folder for name, folder in kept.items() if Path(folder).exists()}
    safe = {**computer.pretend_home(home), "QT_QPA_PLATFORM": "offscreen", "CI": "1", "NO_COLOR": "1"}
    # git doesn't commit without a name, and a test that makes a repo would fail in a pretend home.
    someone = {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in (("NAME", "Test"), ("EMAIL", "test@example.com"))}
    # One old test file that can't load, or one old failure, may not stop pytest before the other tests.
    whole = {"PYTEST_ADDOPTS": f"{os.environ.get('PYTEST_ADDOPTS', '')} -rfEs --continue-on-collection-errors --maxfail=0".strip(), "PYTHONFAULTHANDLER": "1"}
    return {**kept, **os.environ, **someone, **safe, **java_home(home, real), **whole, **extra}


def java_home(home: str, real: Path) -> dict[str, str]:
    """Java asks the computer who you are and doesn't look at HOME. Its downloads stay in the real one."""
    downloads, settings = real / ".m2/repository", real / ".m2/settings.xml"
    maven = [os.environ.get("MAVEN_ARGS", ""), f"-Dmaven.repo.local={downloads}" if downloads.exists() else "", f"-s {settings}" if settings.exists() else ""]
    return {"JAVA_TOOL_OPTIONS": f"{os.environ.get('JAVA_TOOL_OPTIONS', '')} -Duser.home={home}".strip(), "MAVEN_ARGS": " ".join(filter(None, maven))}


def hide_own_tests(main: Path) -> None:
    """Nobody uses the tests of the toolbox, so they go. That works for every tool, in every copy."""
    toolbox = main / TOOLBOX
    for file in toolbox.rglob("*") if ADDED else []:
        if TOOLBOX_TESTS.search(file.relative_to(toolbox).as_posix()) and file.is_file():
            file.unlink(missing_ok=True)


def minutes(seconds: float) -> str:
    return f"about {round(seconds / 60)} minutes" if seconds >= 90 else f"{round(seconds)} seconds"


def longest(seconds: float | None) -> float:
    """How long the tests may take, from how long they took before."""
    return UNKNOWN if seconds is None else max(SHORTEST, seconds * TIMES)


def family(first: int) -> list[int]:
    """This program and everything that it started, also what is in a group of its own."""
    listed = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout
    pairs = [tuple(map(int, line.split())) for line in listed.splitlines()]
    found = [first]
    for one in found:
        found += [number for number, parent in pairs if parent == one and number not in found]
    return found


def stop_all(started: subprocess.Popen) -> None:
    if computer.WINDOWS:
        computer.stop(started)
    else:
        everyone = family(started.pid)
        # Python and Go then say which line they were at. The shell above them stays, or it would be gone before they are done.
        computer.send(everyone[1:] or everyone, signal.SIGABRT)
        try:
            started.wait(LAST_WORDS)
        except subprocess.TimeoutExpired:
            pass   # They get no more time.
        computer.send(everyone, signal.SIGKILL)
        computer.stop_group(started)
    started.wait()


@contextmanager
def ended_along() -> Iterator[None]:
    """When this script is stopped, the tests stop too. They are in a group of their own, so that doesn't happen by itself."""
    kinds = [getattr(signal, name) for name in ("SIGTERM", "SIGHUP") if hasattr(signal, name)]
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def end(number: int, _: object) -> None:
        sys.exit(128 + number)

    before = {kind: signal.signal(kind, end) for kind in kinds}
    try:
        yield
    finally:
        for kind, what in before.items():
            signal.signal(kind, what)


def run(command: str, where: Path, env: dict[str, str], limit: float) -> tuple[int, str, bool]:
    """Its code, what it said, and if it had to be stopped. What it says goes to a file, because a program that stays behind keeps a pipe open."""
    with tempfile.TemporaryFile("w+", errors="replace") as out, tempfile.TemporaryFile("w+", errors="replace") as wrong, ended_along():
        started = subprocess.Popen(command, shell=True, cwd=where, stdout=out, stderr=wrong, stdin=subprocess.DEVNULL, env=env, start_new_session=not computer.WINDOWS)
        try:
            code, endless = started.wait(limit), False
        except subprocess.TimeoutExpired:
            code, endless = 1, True
        finally:
            if started.poll() is None:
                stop_all(started)
            else:
                computer.stop_group(started)
        out.seek(0)
        wrong.seek(0)
        return code, f"{out.read()}\n{wrong.read()}", endless


def was_running(shown: str) -> str:
    """The test that didn't end, if the tool said which one."""
    python = re.search(r'File "([^"\n]+)", line \d+ in (test\w*)', shown)
    if python:
        return f"{python[1]}::{python[2]}"
    others = re.findall(r"^[\w./-]+\.(Test\w+)\(|^test (.+) has been running for over", shown, re.MULTILINE)
    return next(filter(None, others[-1])) if others else ""


def what_is_missing(command: str, code: int, shown: str, copy: Path) -> str:
    """What to do when the tests can't even start."""
    program = code in (126, 127) or re.search(r"(command not found|: not found)$|is not recognized as", shown, re.MULTILINE)
    package = re.search(r"No module named '?[\w.]+|Cannot find (module|package) '[^'./]", shown)
    if not program and not package:
        return ""
    gone = [name for name in SETTINGS.get("link", []) if not (copy / name).exists()]
    if gone or package:
        how = f"Run this in the project's own folder: {SETTINGS['install']}" if SETTINGS.get("install") else "The project's own pages say how."
        return f"Packages of this project are missing{': ' + ', '.join(gone) if gone else ''}. Install the packages first. {how}\n"
    return f"This command in .0slop/project.json doesn't exist on this computer: {command}\nInstall the program that it needs, or correct the command.\n"


def proves_nothing(command: str, code: int, shown: str, endless: bool, named: bool, copy: Path, seconds: float | None, had_total: bool) -> str:
    end = f"\n{shown[-4000:]}"
    if endless:
        test = was_running(shown)
        which = f"This test was running: {test}" if test else f"The tool didn't say which test it was. This command never ended: {command}"
        before = f" All tests took {minutes(seconds)} before." if seconds else ""
        return f"The tests don't end. They were stopped after {minutes(longest(seconds))}.{before}\n{which}{end}"
    if not code:
        early = had_total and not says_total(shown)
        return f"The tests stopped early and called that fine. They always say how many ran, and now they didn't. A test or the code ends the program: {command}{end}" if early else ""
    why = stopped(shown, code)
    if why:
        return f"The tests stopped before all of them ran, so nothing shows what else is broken: {why}\n{command}{end}"
    if named:
        return ""
    return f"{what_is_missing(command, code, shown, copy)}The tests stopped with code {code}, and no test was named as the reason: {command}{end}"
