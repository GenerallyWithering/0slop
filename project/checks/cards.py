"""Reads the job cards in jobs/."""

from __future__ import annotations

import re
from pathlib import Path

from place import ADDED

LONGEST_LINE = 200
JOB = re.compile(r"(Feature|Bug|Small change): (\S.*)")
NOTHING = re.compile(r"[-*\s]*none\b(?! of\b)", re.IGNORECASE | re.MULTILINE)


def part(card: Path, title: str) -> str | None:
    """The text under a heading, or None when the card doesn't have that heading."""
    found = re.search(rf"^## {title}[ \t]*\n(.*?)(?=^## |\Z)", card.read_text(), re.MULTILINE | re.DOTALL)
    return found[1].strip() if found else None


def brief(text: str) -> str:
    """Only the goal and what done looks like. QA doesn't get the dev's notes, so it looks for itself."""
    done = re.search(r"^## Done when.*?(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return "\n\n".join([*re.findall(r"^# .+", text, re.MULTILINE)[:1], done[0].strip() if done else ""])


def features(card: Path) -> list[str]:
    return [line for line in (part(card, "Features") or "").splitlines() if line.startswith("- ")]


def decisions(card: Path) -> list[str]:
    return [line for line in (part(card, "Decisions") or "").splitlines() if line.startswith("- ")]


def next_step(card: Path) -> str:
    """What is left to do, or nothing when the job is done."""
    text = part(card, "Next step") or ""
    return "" if NOTHING.match(text) else text


def job(card: Path) -> tuple[str, str] | None:
    """What kind of job this is, and its name, like ("Feature", "Trip list")."""
    found = JOB.match(part(card, "Job") or "")
    return (found[1], found[2].strip()) if found else None


def jobs(copy: Path) -> list[tuple[str, str]]:
    return list(filter(None, map(job, sorted((copy / "jobs").glob("*.md")))))


def problems(copy: Path) -> str:
    """Why the job cards in this copy can't be used, or nothing."""
    cards = sorted((copy / "jobs").glob("*.md"))
    if not cards:
        return "There is no job card in jobs/. Write one, so the reasons for this job aren't lost."
    for card in cards:
        if not job(card):
            return f"{card.name} needs a '## Job' part with one line: 'Feature: <its name in the plan>', 'Bug: <what is wrong>' or 'Small change: <what>'."
        for title in ("Decisions", "Features", "Next step"):
            if part(card, title) is None:
                return f"{card.name} has no '## {title}' part. Write 'None' under it if there is nothing."
        if any(len(line) > LONGEST_LINE for line in decisions(card)):
            return f"A decision in {card.name} is longer than {LONGEST_LINE} characters. Shorten it to one plain line."
        if ADDED and not re.search(r"`[^`\s]+`", part(card, "Copied from") or ""):
            return f"{card.name} needs a '## Copied from' part: the two or three files that were here before and do something similar, like `app/trips.py`."
    return ""
