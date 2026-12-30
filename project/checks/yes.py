"""What the person said in their last message about merging, undoing or a rule. on_prompt.py writes it."""

from __future__ import annotations

import json
from pathlib import Path

from go import write_whole

NOTES = ".git/0slop"


def read(main: Path) -> dict:
    """"kind" is "one", "many", "anyway", "allow", "undo", "asked", "wait" or missing.

    "branches" has the version they saw of each branch, and "undo" the job that an undo is about."""
    file = main / NOTES / "yes.json"
    return json.loads(file.read_text()) if file.exists() else {}


def write(main: Path, yes: dict) -> None:
    write_whole(main / NOTES / "yes.json", json.dumps(yes))


def use_up(main: Path) -> None:
    (main / NOTES / "yes.json").unlink(missing_ok=True)
