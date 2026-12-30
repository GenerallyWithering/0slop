"""Where 0Slop is, and how this project works.

In a new app 0Slop is part of the project. In a project that was there before, all of it is in .0slop/, git doesn't see it,
and .0slop/project.json says how that project is built. The hooks can run on an old Python, so this file stays simple.
"""

from __future__ import annotations

import fnmatch
import json
import subprocess
from pathlib import Path

from computer import HOME

ADDED = HOME.name == ".0slop"
SETTINGS = json.loads((HOME / "project.json").read_text()) if ADDED and (HOME / "project.json").exists() else {}

# Finished work goes on this branch.
BASE = SETTINGS.get("branch", "main")
# What people download, when that is another branch. Only "release it" changes it.
RELEASE = SETTINGS.get("release", "")
SENDS = SETTINGS.get("send", not ADDED)


def is_test(name: str) -> bool:
    """tests/ in a new app. Other projects say where their tests are, like "tests/" or "*.test.js"."""
    return any(
        name.startswith(where) if where.endswith("/") else fnmatch.fnmatch(name.rpartition("/")[2], where)
        for where in SETTINGS.get("tests", {}).get("where", ["tests/"])
    )


def git(*command: str, where: Path | None = None) -> str:
    return subprocess.run(["git", *command], cwd=where, capture_output=True, text=True, check=True).stdout.strip()


def main_copy(where: Path) -> Path:
    """The project folder itself. Agents work in extra copies of it."""
    return Path(git("rev-parse", "--path-format=absolute", "--git-common-dir", where=where)).parent
