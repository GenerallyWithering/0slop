"""What the hooks share."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "checks"))

import computer
from place import ADDED, HOME

MAIN = HOME.parent if ADDED else HOME
NOTES = MAIN / ".git/0slop"


def event() -> dict:
    """On Windows, Claude Code can also use PowerShell. Its commands get the names from a Mac here, so the same rules hold."""
    told = json.load(sys.stdin)
    if told.get("tool_name") in ("Bash", "PowerShell") and "command" in told.get("tool_input", {}):
        shell, command = told["tool_name"], told["tool_input"]["command"]
        told["tool_name"], told["tool_input"]["command"] = "Bash", computer.like_a_mac(command, shell == "PowerShell")
    return told


def git(*command: str, where: Path) -> str:
    """The output, or nothing when git says no."""
    return subprocess.run(["git", *command], cwd=where, capture_output=True, text=True).stdout.strip()


def copy_of(path: Path) -> Path | None:
    """The copy of this project that holds the path, or None when it is somewhere else."""
    folder = path if path.is_dir() else path.parent
    while not folder.exists():
        folder = folder.parent
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir", where=folder)
    if not common or Path(common).resolve() != (MAIN / ".git").resolve():
        return None
    return Path(git("rev-parse", "--show-toplevel", where=folder))


def send_back(message: str) -> None:
    """Exit code 2 is how a hook tells Claude Code no. Claude sees the message."""
    print(message, file=sys.stderr)
    sys.exit(2)


def ask(question: str) -> None:
    """Claude Code shows the person the command and this question, also for commands that are allowed otherwise."""
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": question}}))
    sys.exit(0)
