"""The jobs that are in the app now, and what an undo of the newest one takes out."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path

import qa
from place import BASE, git

JOB, UNDOES = "Job: ", "Undoes: "


def jobs_in(main: Path) -> Iterator[tuple[str, str]]:
    """The jobs that weren't undone, with their titles. The newest comes first."""
    undone = set()
    for entry in git("log", "--format=%H%n%B%x00", BASE, where=main).split("\0"):
        commit, _, message = entry.strip().partition("\n")
        lines = message.splitlines()
        undone |= {line.removeprefix(UNDOES) for line in lines if line.startswith(UNDOES)}
        if commit not in undone and any(line.startswith(JOB) for line in lines):
            yield commit, lines[0]


def parts_of(main: Path, name: str) -> list[str]:
    """The titles of the parts of this feature that are in the app, the newest first."""
    noted = qa.read(main, qa.ON_MAIN)
    return [title for commit, title in jobs_in(main) if noted.get(commit, [""])[0] == name]


def day_of(main: Path, commit: str) -> date:
    return datetime.fromtimestamp(int(git("log", "-1", "--format=%ct", commit, where=main))).date()


def what_stays(main: Path, commit: str) -> str:
    """One undo takes out one job. A feature can be several, and then the rest of it is still there."""
    name = qa.read(main, qa.ON_MAIN).get(commit, [""])[0]
    rest = parts_of(main, name)[1:] if name else []
    if not rest:
        return ""
    named = ", ".join(f'"{title}"' for title in rest)
    return f' That is only the last part of {name}. These parts of it stay: {named}. Each "undo that" takes out one more job, the newest first.'


def what_goes(main: Path, commit: str, title: str) -> str:
    """What an undo does, in words for the person."""
    day = day_of(main, commit)
    when = {0: "today", 1: "yesterday"}.get((date.today() - day).days, f"{day:%A, %B} {day.day}")
    return f'"{title}", from {when}, goes out of the app again.{what_stays(main, commit)} What they saved in the app stays.'
