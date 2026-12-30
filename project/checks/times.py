"""When is it done? Only from how long earlier features really took, with testing and fixing in it. Never a guess.

    python3 checks/times.py                 how long this feature can take, or that nobody knows yet
    python3 checks/times.py --by 20:30      before you tell the person that time. Run it in the background: it wakes you when the time has passed
"""

from __future__ import annotations

import json
import re
import sys
import threading
import time
from pathlib import Path

import plan
from go import main_copy, write_whole

TOOK, PROMISE = ".git/0slop/took.json", ".git/0slop/promise.json"
MOST_MOVES = 2
LOOKS_EVERY = 20
DAY = 24 * 60 * 60
CLOCK = re.compile(r"(\d{1,2}):(\d\d)")
NOBODY_KNOWS = (
    "No feature was timed here yet, so nobody knows. Tell the person exactly that: you don't know yet. "
    "Say what is left, that testing often finds bugs, and that you tell them after each step."
)
NEW_TIME = r"(about |around |roughly |maybe )?(\d{1,2}(:\d\d)? ?[ap]\.?m\b|\d{1,2}:\d\d|(\d+|an?|one|two|three|four|five|six|a few)( ?(to|or|-|\u2013) ?\w+)? (more )?(minutes|hours?)\b)"
GIVES_A_TIME = re.compile(rf"\b(ready|done|finished|finish|installed)\b[^.?!\n]{{0,40}}\b(by|around|in|before|until|at about) {NEW_TIME}|\beta\b[^.?!\n]{{0,30}}?{NEW_TIME}|\banother {NEW_TIME}", re.IGNORECASE)
WAS_BEFORE = re.compile(r"\b(was|were|took|got|yesterday)\b", re.IGNORECASE)


def note(main: Path, name: str, empty: object) -> object:
    return json.loads((main / name).read_text()) if (main / name).exists() else empty


def say(seconds: float) -> str:
    minutes = max(1, round(seconds / 60))
    return f"{minutes} minutes" if minutes < 90 else f"{minutes / 60:.1f} hours"


def finished(main: Path, name: str) -> str:
    """Called when the last line of a feature is merged and installed. The clock ran since the go."""
    since = plan.since(main, name)
    feature = next(one for one in plan.features(plan.read(main)) if one.name == name)
    if not since:
        return ""
    took = time.time() - since
    write_whole(main / TOOK, json.dumps([*note(main, TOOK, []), {"feature": name, "lines": len(feature.lines), "seconds": took}]))
    return f"From the go until now it took {say(took)}, with testing and fixing."


def between(main: Path, feature: plan.Feature) -> tuple[float, float] | None:
    """The fastest and the slowest it can take, if each line takes as long as in the features before."""
    each = [one["seconds"] / one["lines"] for one in note(main, TOOK, [])]
    return (min(each) * len(feature.lines), max(each) * len(feature.lines)) if each else None


def estimate(main: Path, feature: plan.Feature) -> str:
    known, count = between(main, feature), len(note(main, TOOK, []))
    if not known:
        return f"{feature.name}: {NOBODY_KNOWS}"
    fast, slow = map(say, known)
    range_ = f"about {slow}" if fast == slow else f"{fast} to {slow}"
    return f"{feature.name}: {range_}, from go to installed, with testing and fixing. That comes from {count} finished feature{'s' if count > 1 else ''}{', so it is rough' if count < 3 else ''}. Say it as a range, never only the fast end."


def standing(main: Path) -> str:
    feature = plan.current(main)
    if not feature:
        return "Nothing is being built."
    since = plan.since(main, feature.name)
    return "\n".join(filter(None, [estimate(main, feature), f"It has been running for {say(time.time() - since)}." if since else "", moved(main, feature.name)]))


def moved(main: Path, name: str) -> str:
    """After two times that weren't true, a third one is worth nothing."""
    if times_moved(main, name) < MOST_MOVES:
        return ""
    return f"{MOST_MOVES} times that you gave for {name} have passed already. Don't give another one. Say that you don't know, what is left, and what can still go wrong."


def times_moved(main: Path, name: str) -> int:
    told = note(main, PROMISE, {})
    return told["moved"] + (told["by"] < time.time()) if told.get("feature") == name else 0


def next_time(clock: str) -> float | None:
    """When the clock shows this again. More than half a day away means that it has passed already."""
    found = CLOCK.fullmatch(clock)
    if not found or int(found[1]) > 23 or int(found[2]) > 59:
        return None
    now = time.time()
    today = time.localtime(now)
    then = time.mktime((*today[:3], int(found[1]), int(found[2]), 0, 0, 0, -1))
    then = then if then > now else then + DAY
    return then if then - now < DAY / 2 else None


def why_not_promise(main: Path, feature: plan.Feature | None, by: float | None) -> str:
    if not by:
        return "Write the time like 20:30, and it has to be within the next 12 hours."
    if not feature:
        return "Nothing is being built, so there is no time to give."
    known, since = between(main, feature), plan.since(main, feature.name)
    if not known or not since:
        return NOBODY_KNOWS
    if moved(main, feature.name):
        return moved(main, feature.name)
    slow = since + known[1]
    if by < slow - 60:
        return f"That is too early. The slowest feature until now took so long that this one can last until {time.strftime('%H:%M', time.localtime(slow))}. Give that time, or a later one."
    return ""


def promise(main: Path, clock: str) -> str:
    """Waits until the time that the person heard. Claude Code tells the lead when this ends, so nobody has to ask why it's late."""
    feature, by = plan.current(main), next_time(clock)
    problem = why_not_promise(main, feature, by)
    if problem:
        return f"DON'T SAY THIS TIME. {problem}"
    write_whole(main / PROMISE, json.dumps({"feature": feature.name, "by": by, "moved": times_moved(main, feature.name)}))
    print(f"Noted. You can tell the person {clock}, and that a bug can still move it.", flush=True)
    while time.time() < by:
        threading.Event().wait(min(LOOKS_EVERY, max(0.1, by - time.time())))   # An alarm clock: only the time itself can end it.
        now = plan.current(main)
        if not now or now.name != feature.name or note(main, PROMISE, {}).get("by") != by:
            return "This time doesn't count anymore. There is nothing to tell the person."
    return (
        f"LATE. You told the person {clock}, and {feature.name} isn't finished. Tell them now, before they ask: that it is late, why, and what is left. "
        f"{moved(main, feature.name) or 'A new time only from: python3 checks/times.py'}"
    )


def made_up(main: Path, said: str) -> str:
    """The lead told the person a time that no script looked at."""
    feature, told = plan.current(main), note(main, PROMISE, {})
    if not feature or (told.get("feature") == feature.name and told["by"] > time.time()):
        return ""
    found = next((sentence for sentence in re.split(r"(?<=[.?!])\s|\n", said) if GIVES_A_TIME.search(sentence) and not WAS_BEFORE.search(sentence)), "")
    if not found:
        return ""
    return (
        f'You gave the person a time that nobody checked: "{found.strip()}"\n{standing(main)}\n'
        "Tell them in one line what is true. To give a clock time, first run python3 checks/times.py --by <HH:MM> in the background."
    )


if __name__ == "__main__":
    here = main_copy(Path.cwd())
    if len(sys.argv) == 1:
        print(standing(here))
    elif sys.argv[1] == "--by" and len(sys.argv) == 3:
        answer = promise(here, sys.argv[2])
        print(answer)
        sys.exit(1 if answer.startswith("DON'T") else 0)
    else:
        sys.exit(__doc__)
