"""How a project that was there before 0Slop gives its app to people, when a plain push isn't its way. merge.py --release uses it."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from place import RELEASE, git


def on_github(main: Path) -> str:
    """The release branch as it is on GitHub now. The one on this computer can be old."""
    name = f"refs/remotes/origin/{RELEASE}"
    subprocess.run(["git", "fetch", "--quiet", "origin", f"+refs/heads/{RELEASE}:{name}"], cwd=main, capture_output=True)
    known = subprocess.run(["git", "rev-parse", "--verify", name], cwd=main, capture_output=True)
    return "" if known.returncode else f"origin/{RELEASE}"


def their_way(main: Path, command: str, tested: str, there: str) -> tuple[bool, str]:
    """Runs the project's own command, with its own locks. It only counts when the branch that people download really moved."""
    before = git("rev-parse", there, where=main)
    ran = subprocess.run(command, shell=True, cwd=main, capture_output=True, text=True, env={**os.environ, "RELEASE_COMMIT": tested})
    on_github(main)
    return not ran.returncode and git("rev-parse", there, where=main) != before, (ran.stdout + ran.stderr)[-3000:]
