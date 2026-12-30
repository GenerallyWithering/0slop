"""The plan the person said "go" to. Work starts with it, and a feature is done when every line of it is proven.

    python3 checks/plan.py                    where the plan stands
    python3 checks/plan.py --check            is docs/new-plan.md complete enough to show the person?
    python3 checks/plan.py --start            starts the draft after the person said go with a change, like "Go, only part 1"
    python3 checks/plan.py --next "<idea>"    puts an idea on the Next list
    python3 checks/plan.py --week 9.4         how much of this week's usage is gone now, from the app's own usage tool
"""

from __future__ import annotations

import json
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import subscription
import theirs
import yes
from go import DRAFT, PICTURES, WRITING, alone, git, main_copy, save_in_git, unsaved, write_whole
from place import BASE

PLAN, NEXT = "docs/plan.md", "docs/next.md"
WEEK, READING = ".git/0slop/week.json", ".git/0slop/reading.json"
OLDEST_READING = 30 * 60
LONGEST_LINE = 200
MOST_LINES = 10
FEATURE = re.compile(r"^## \d+\. (.+)$", re.MULTILINE)
USAGE = re.compile(r"^About \d+(\.\d+)?( to \d+(\.\d+)?)?% of a week\.", re.MULTILINE)
DOLLARS = re.compile(r"^About \$\d+(\.\d+)?( to \$?\d+(\.\d+)?)?\.", re.MULTILINE)
LINE = re.compile(r"^- \[([ x])\] (.+)$", re.MULTILINE)
HOW_TO_START = (
    f"Change {DRAFT} to exactly that and nothing more. Then start it yourself: python3 checks/plan.py --start\n"
    "Don't ask them to say go again. Tell them in one line what you changed. Ask only if you can't tell what they meant."
)


class NoPlan(Exception):
    pass


@dataclass(frozen=True)
class Feature:
    name: str
    text: str

    @property
    def lines(self) -> dict[str, bool]:
        """What has to be true when it is finished, and if that is proven."""
        return {line.strip(): mark == "x" for mark, line in LINE.findall(self.text)}

    @property
    def left(self) -> list[str]:
        return [line for line, proven in self.lines.items() if not proven]


def features(text: str) -> list[Feature]:
    parts = re.split(r"^(?=## )", text, flags=re.MULTILINE)
    return [Feature(FEATURE.match(part)[1].strip(), part) for part in parts if FEATURE.match(part)]


def read(copy: Path, name: str = PLAN) -> str:
    return (copy / name).read_text() if (copy / name).exists() else ""


def current(copy: Path) -> Feature | None:
    """The one feature that is being built: the first with something left."""
    return next((feature for feature in features(read(copy)) if feature.left), None)


def wrong_with(draft: str, plan: str) -> list[str]:
    """Everything that is missing, so it gets fixed in one go."""
    found = features(draft)
    if not found:
        return ['It has no features. Each one starts with a heading like "## 1. Trip list".']
    proven = {(old.name, line) for old in features(plan) for line, done in old.lines.items() if done}
    wrong = []
    for feature in found:
        dollars = subscription.kind() == "tokens"
        if not (DOLLARS if dollars else USAGE).search(feature.text):
            wrong.append(f'{feature.name} has no line like "About {"$4" if dollars else "2% of a week"}."')
        if not feature.lines:
            wrong.append(f'{feature.name} has no lines like "- [ ] You can add a trip".')
        wrong += [f"This line is longer than {LONGEST_LINE} characters: {line}" for line in feature.lines if len(line) > LONGEST_LINE]
        wrong += [f"Nothing proved this line yet, so it can't have an x: {line}" for line, done in feature.lines.items() if done and (feature.name, line) not in proven]
    names = [feature.name for feature in found]
    return wrong + [f"Two features are called {name}." for name in sorted({name for name in names if names.count(name) > 1})]


def too_big(draft: str) -> list[str]:
    """One feature with a whole afternoon in it can't be shown, and nobody can say when it is done."""
    return [
        f"{feature.name} has {len(feature.lines)} lines, and the most is {MOST_LINES}. Split it into features that each work without the others. "
        "Then tell the person that it is a lot for one go, which one you would do first, and that they can use that one before the next one starts."
        for feature in features(draft) if len(feature.lines) > MOST_LINES
    ]


def add_next(copy: Path, ideas: list[str]) -> None:
    known = read(copy, NEXT)
    fresh = [f"- {idea}" for idea in dict.fromkeys(" ".join(idea.split()) for idea in ideas) if f"- {idea}\n" not in known]
    if fresh:
        (copy / NEXT).write_text(known.rstrip("\n") + "\n" + ("" if "\n- " in known else "\n") + "\n".join(fresh) + "\n")


def ready_to_write(main: Path) -> str:
    if git("branch", "--show-current", where=main) != BASE or unsaved(main):
        return f"{main} has to be on {BASE}, with nothing unsaved in it."
    return ""


def go_after_a_change(main: Path) -> dict:
    """The person's go counts for the draft they saw, plus what they said about it. It lasts until their next message."""
    return {"kind": "go", "draft": read(main, DRAFT)}


def start_changed(main: Path) -> str:
    """Starts a plan the person said go to with a change. What was in the draft they saw and isn't built now moves to the Next list."""
    answer = yes.read(main)
    if answer.get("kind") != "go":
        raise NoPlan("The person didn't say go to this draft in their last message.")
    kept = {feature.name for feature in features(read(main, DRAFT))}
    later = [f"{feature.name}: {line}" for feature in features(answer["draft"]) if feature.name not in kept for line in feature.left]
    said = approve(main, later)
    yes.use_up(main)
    return said


def approve(main: Path, later: list[str] | None = None) -> str:
    """Makes the draft the plan, after the person said "go". What the old plan didn't finish moves to the Next list."""
    with alone(main, WRITING):
        return make_it_the_plan(main, later)


def make_it_the_plan(main: Path, later: list[str] | None) -> str:
    draft, old = read(main, DRAFT), read(main)
    wrong = wrong_with(draft, old) or list(filter(None, [ready_to_write(main), theirs.why_not_proven()]))
    if wrong:
        raise NoPlan("\n".join(wrong))
    kept = {feature.name for feature in features(draft)}
    dropped = [f"{feature.name}: {line}" for feature in features(old) if feature.name not in kept for line in feature.left]
    dropped += [line for line in later or [] if line not in dropped]
    (main / PLAN).write_text(draft)
    (main / DRAFT).unlink()
    add_next(main, dropped)
    save_in_git(main, [PLAN, NEXT, *([PICTURES] if (main / PICTURES).is_dir() and any((main / PICTURES).iterdir()) else [])], "Agree on a plan")
    start_measuring(main)
    moved = "\nThese moved to the Next list:\n" + "\n".join(dropped) if dropped else ""
    return f"This is the plan now. Build it, one feature at a time.{moved}\n\n{standing(main)}"


def tick(copy: Path, lines: list[str]) -> list[str]:
    """Marks lines of the current feature as proven. Returns the ones that were still open."""
    feature = current(copy)
    fresh = [line for line in lines if feature and line in feature.left]
    text = read(copy)
    for line in fresh:
        before, _, after = text.partition(feature.text)
        text = before + feature.text.replace(f"- [ ] {line}", f"- [x] {line}") + after
        feature = next(one for one in features(text) if one.name == feature.name)
    if fresh:
        (copy / PLAN).write_text(text)
    return fresh


def open_again(copy: Path, before: str) -> None:
    """After an undo. What wasn't proven in the plan from before that job isn't proven now. The rest of the plan stays."""
    old = {feature.name: feature.left for feature in features(before)}
    text = read(copy)
    for feature in features(text):
        now = feature.text
        for line in old.get(feature.name, []):
            now = re.sub(rf"^- \[x\] {re.escape(line)}[ \t]*$", lambda found: found[0].replace("[x]", "[ ]", 1), now, flags=re.MULTILINE)
        text = text.replace(feature.text, now)
    if text != read(copy):
        (copy / PLAN).write_text(text)


# ---------- how much of a week it really used


def week_used(main: Path) -> float | None:
    """The app's own number if the lead just read it, or the one in Claude Code's settings. None when both are old, never a guess."""
    if (main / READING).exists():
        told = json.loads((main / READING).read_text())
        if time.time() - told["at"] < OLDEST_READING:
            return float(told["used"])
    try:
        kept = json.loads((Path.home() / ".claude.json").read_text())["cachedUsageUtilization"]
        fresh = time.time() - kept["fetchedAtMs"] / 1000 < OLDEST_READING
        return float(kept["utilization"]["seven_day"]["utilization_precise"]) if fresh else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def start_measuring(main: Path) -> None:
    feature = current(main)
    if feature or subscription.kind() == "tokens":
        name = feature.name if feature else ""
        write_whole(main / WEEK, json.dumps({"feature": name, "at": week_used(main), "since": since(main, name) or time.time()}))


def since(main: Path, name: str) -> float | None:
    """When the work on this feature began: at the go, or when the one before it was finished."""
    began = json.loads((main / WEEK).read_text()) if (main / WEEK).exists() else {}
    return began.get("since") if name and began.get("feature") == name else None


def measured(main: Path, name: str) -> str:
    """How much this feature moved the weekly limit. Other chats count too."""
    began = json.loads((main / WEEK).read_text()) if (main / WEEK).exists() else {}
    if subscription.kind() == "tokens":
        return f"It cost about ${subscription.spent(main):.2f}." if began.get("feature") == name else "What it cost isn't known."
    now, before = week_used(main), began.get("at")
    if began.get("feature") != name or now is None or before is None or now < before:
        return "How much of a week it really used isn't known."
    return f"It really used about {now - before:.1f}% of a week, with everything else that ran."


def standing(main: Path) -> str:
    text = read(main)
    feature = current(main)
    if not features(text):
        return "There is no plan yet."
    if not feature:
        return "Every line of the plan is proven. Plan the next thing with the person. Their ideas are in docs/next.md."
    done = [one.name for one in features(text) if not one.left]
    after = [one.name for one in features(text) if one.left and one != feature]
    shown = [f"Now: {feature.name}. {len(feature.lines) - len(feature.left)} of {len(feature.lines)} lines are proven. Left:"]
    shown += [f"- {line}" for line in feature.left]
    return "\n".join([*shown, f"Finished: {', '.join(done) or 'none yet'}", f"After this: {', '.join(after) or 'nothing'}"])


def main() -> int:
    here = main_copy(Path.cwd())
    if sys.argv[1:] == ["--check"]:
        wrong = wrong_with(read(here, DRAFT), read(here)) + too_big(read(here, DRAFT))
        import times   # It takes in this file.

        print("\n".join(wrong or [f"{DRAFT} is complete. How long it can take:", *(times.estimate(here, one) for one in features(read(here, DRAFT)))]))
        return 1 if wrong else 0
    if sys.argv[1:] == ["--start"]:
        try:
            print(start_changed(here))
        except NoPlan as reason:
            print(f"NOT STARTED. {reason}")
            return 1
        return 0
    if sys.argv[1:2] == ["--next"] and len(sys.argv) == 3 and sys.argv[2].strip():
        with alone(here, WRITING):
            problem = ready_to_write(here)
            if not problem:
                add_next(here, [sys.argv[2]])
                save_in_git(here, [NEXT], "Add to the Next list")
        print(f"NOT ADDED. {problem}" if problem else "It is on the Next list.")
        return 1 if problem else 0
    if sys.argv[1:2] == ["--week"] and len(sys.argv) == 3 and re.fullmatch(r"\d+(\.\d+)?", sys.argv[2]):
        write_whole(here / READING, json.dumps({"at": time.time(), "used": float(sys.argv[2])}))
        began = json.loads((here / WEEK).read_text()) if (here / WEEK).exists() else {}
        if began and began["at"] is None and time.time() - (here / WEEK).stat().st_mtime < OLDEST_READING:
            start_measuring(here)
        print("Noted.")
        return 0
    if len(sys.argv) > 1:
        sys.exit(__doc__)
    print(standing(here))
    return 0


if __name__ == "__main__":
    sys.exit(main())
