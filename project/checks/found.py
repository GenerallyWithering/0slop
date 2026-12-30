"""What the checks share: how they report a problem, and how they start a tool."""

from __future__ import annotations

import json
import shutil
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path

import computer

MOST_LINES = 500
# Another program on this computer ended the tool. Some installers close every Python program, not only their own.
STOPPED = () if computer.WINDOWS else (-signal.SIGTERM, -signal.SIGKILL)


class ChecksBroken(Exception):
    """A tool is missing or crashed, so the result can't be trusted."""


@dataclass(frozen=True, order=True)
class Problem:
    path: str
    line: int
    rule: str
    detail: str = ""


def crashed(command: list[str], result: subprocess.CompletedProcess) -> ChecksBroken:
    """A crash often prints nothing. Then the exit code is the only clue: -11 is a memory error."""
    script = next((Path(word).name for word in command[1:2] if word.endswith((".py", ".js"))), Path(command[0]).name)
    if result.returncode in STOPPED:
        return ChecksBroken(f"Another program on this computer stopped {script}, twice. The code may be fine. Run the checks again.")
    return ChecksBroken(f"{script} crashed with exit code {result.returncode}:\n{result.stderr or result.stdout}")


def run_tool(command: list[str], root: Path, fine: tuple[int, ...], **more) -> subprocess.CompletedProcess:
    if not shutil.which(command[0]):
        raise ChecksBroken(f"{Path(command[0]).name} is not installed. Run: python3 checks/install.py")
    result = subprocess.run(command, cwd=root, capture_output=True, text=True, **more)
    if result.returncode in STOPPED:
        result = subprocess.run(command, cwd=root, capture_output=True, text=True, **more)
    if result.returncode not in fine:
        raise crashed(command, result)
    return result


def start(command: list[str], root: Path, fine: tuple[int, ...] = (0, 1), **more) -> str:
    """What the tool printed. Every tool here exits with 1 when it found something."""
    return run_tool(command, root, fine, **more).stdout


def start_json(command: list[str], root: Path, fine: tuple[int, ...] = (0, 1), **more) -> list | dict:
    """A tool that found nothing prints an empty list. One that prints nothing at all has crashed."""
    result = run_tool(command, root, fine, **more)
    if not result.stdout.strip():
        raise crashed(command, result)
    return json.loads(result.stdout)


def ast_grep(tool: Path, rules: Path, root: Path, files: list[str]) -> set[Problem]:
    found = start_json([str(tool), "scan", "--rule", str(rules), "--json", *files], root)
    return {Problem(Path(item["file"]).as_posix(), item["range"]["start"]["line"] + 1, item["message"]) for item in found}


def too_long(root: Path, files: list[str]) -> set[Problem]:
    counts = {name: (root / name).read_bytes().count(b"\n") for name in files}
    return {Problem(name, MOST_LINES + 1, "short-files", f"It has {n} lines.") for name, n in counts.items() if n > MOST_LINES}
