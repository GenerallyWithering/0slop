"""Which Claude plan this person has, or if they pay for each token. 0Slop adjusts to it. Known once for every project on this computer.

    python3 checks/subscription.py                            what 0Slop knows, and what it does with that
    python3 checks/subscription.py --set pro|max|ultra        when it can't see it by itself, after the person said so
    python3 checks/subscription.py --set tokens --feature 5   pays per token, and one feature may cost at most 5 dollars
    python3 checks/subscription.py --most 8                   how many builders work at once, after the person said that number
    python3 checks/subscription.py --stopped src/app/list.py  forgets a builder that was stopped or cut off, by a file it had
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path

import computer
import yes
from go import write_whole
from place import main_copy

FILE = Path(os.environ.get("ZERO_SLOP_FILE") or Path.home() / ".0slop.json")
WORKING = ".git/0slop/working.json"
FORGOTTEN = 3 * 60 * 60   # An agent that was cut off never says that it stopped.
LOOK_AGAIN = 60 * 60
JUST_NOW = 3 * 60
# The name, how many agents build at once, and what a small feature costs: about 1% of a week on Max, which has 5 times Pro.
KINDS = {
    "pro": ("Claude Pro", 1, "about 5% of a week"),
    "max": ("Claude Max", 5, "about 1% of a week"),
    "ultra": ("Claude Ultra", 99, "about half a % of a week"),
    "tokens": ("no plan, and pays for each token", 3, "a few dollars. Nobody measured it well yet, so say that"),
}
ASK = (
    "0Slop doesn't know which Claude plan this person has. Before anything else, ask it as one question with these choices: Pro ($20 a month), "
    "Max ($100), Ultra ($200), I pay for what I use, I don't know. They can see it in the Claude app under Settings, Billing. A seat in a Team plan "
    "is like Pro, and a premium seat is like Max. Do they pay for what they use? Then also ask how many dollars one feature may cost at most. "
    "Do they not know? Take pro. Then run: python3 checks/subscription.py --set <pro, max, ultra or tokens> [--feature <dollars>]"
)
ASK_MOST = "Ask how many dollars one feature may cost at most. Then run: python3 checks/subscription.py --set tokens --feature <dollars>"
# Dollars for a million tokens, in and out, and what reading from the cache costs next to "in". From Claude's price list, December 2026.
PRICES = [
    (r"(fable|mythos)-5-2", 8, 40, 0.025), (r"(fable|mythos)-5-1", 10, 50, 0.025), (r"fable|mythos", 10, 50, 0.1),
    (r"opus-5-[56]", 4, 20, 0.05), (r"opus", 5, 25, 0.1), (r"sonnet-5-[56]", 2, 10, 0.05), (r"sonnet-5", 2, 10, 0.1), (r"sonnet", 3, 15, 0.1),
    (r"haiku-5", 0.5, 2.5, 0.1), (r"haiku", 1, 5, 0.1), (r"", 10, 50, 0.1),
]


def known() -> dict:
    try:
        return json.loads(FILE.read_text())
    except (OSError, ValueError):
        return {}


def keep(more: dict) -> None:
    """Two chats can note something at the same moment. What is in a list of its own, like the numbers for each plan, is added to it."""
    with FILE.with_suffix(".lock").open("w") as held:
        computer.lock(held)
        now = known()
        added = {name: {**now.get(name, {}), **what} if isinstance(what, dict) else what for name, what in more.items()}
        write_whole(FILE, json.dumps({**now, **added}))


def status() -> dict:
    """Only the fields about the plan. The same answer also has an address and a name, and nobody needs those here."""
    places = [os.environ.get("CLAUDE_CODE_EXECPATH"), shutil.which("claude"), str(Path.home() / ".local/bin/claude")]
    program = next((place for place in places if place and Path(place).is_file()), None)
    if not program:
        return {}
    try:
        said = json.loads(subprocess.run([program, "auth", "status"], capture_output=True, text=True, timeout=10).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}
    return {name: str(said.get(name) or "").lower() for name in ("authMethod", "apiProvider", "subscriptionType", "planTier")}


def seen(said: dict) -> str:
    """The kind of plan, or nothing when it isn't sure. Then a person has to say it."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "tokens"   # Claude Code uses the key, even when there is a plan.
    if said.get("apiProvider") not in (None, "", "firstparty"):
        return "tokens"
    plan, tier = said.get("subscriptionType", ""), said.get("planTier", "")
    if plan == "max":
        return "ultra" if "20x" in tier else "max"
    return plan if plan in ("pro", "ultra") else ""


def kind() -> str:
    """Looks again now and then, because people change their plan. What it sees wins over what someone said once."""
    now = known()
    if time.time() - now.get("looked", 0) > LOOK_AGAIN:
        keep({"seen": seen(status()), "looked": time.time()})
        now = known()
    return now.get("seen") or now.get("said") or ""


def most() -> float | None:
    """The dollars that one feature may cost."""
    return known().get("feature") if kind() == "tokens" else None


def together() -> int:
    """How many build at once. The number that this person picked only counts for the plan they had then."""
    now = kind() or "pro"
    return known().get("together", {}).get(now, KINDS[now][1])


def what_to_know() -> str:
    """For the chat, when it starts."""
    now = kind()
    if not now:
        return ASK
    (name, _, small), builders = KINDS[now], together()
    many = "as many builders at once as there are separate parts" if builders > 9 else f"at most {builders} builder{'s' if builders > 1 else ''} at once"
    told = f"This person has {name}. That means {many}. A small feature takes {small}."
    told += " Another number, only when they say one: python3 checks/subscription.py --most <number>."
    if now == "pro":
        told += " Before a feature starts, say how much of the week is left, if you can see it. Wander is only needed when a screen changes."
    if now == "tokens":
        told += " In the plan, write dollars: 'About $3 to $5.' "
        told += f"One feature may cost at most ${most():g}. A script stops new agents there." if most() else ASK_MOST
    return told


# ---------- how many build at once


@contextmanager
def working(main: Path):
    """The builders that work now: when each one started, the first two lines of its job, and the files it has."""
    file = main / WORKING
    file.parent.mkdir(exist_ok=True)
    with file.with_suffix(".lock").open("w") as lock:
        computer.lock(lock)
        began = json.loads(file.read_text()) if file.exists() else []
        began = [one for one in began if isinstance(one, dict) and time.time() - one["at"] < FORGOTTEN]
        yield began
        write_whole(file, json.dumps(began))


def why_not_start(main: Path, job: str, files: list[str]) -> str:
    """Notes this builder and its files, or says why it has to wait."""
    now = kind()
    if now == "tokens":
        used, limit = spent(main), most()
        if limit is None:
            return ASK_MOST
        if used >= limit:
            return (
                f"This feature cost about ${used:.2f} so far, and they said at most ${limit:g}. Tell them what is done and what is left, and ask how many dollars "
                "it may cost now. After they say a number: python3 checks/subscription.py --set tokens --feature <that number>"
            )
    name, builders = KINDS.get(now, KINDS["pro"])[0], together()
    cut_off = "Was that one stopped or cut off? Then run this first: python3 checks/subscription.py --stopped"
    with working(main) as began:
        for one in began:
            both = next((mine for mine in files for other in one["files"] if same(mine, other)), None)
            if both:
                return (
                    f"Another builder works in {both} now: {' / '.join(one['job'].splitlines())}, since {time.strftime('%H:%M', time.localtime(one['at']))}. Two builders in one file undo each other's work. "
                    f"Give this one other files, and name the files instead of a whole folder. Or start it when that one is done: you get a message then, so there is nothing to look up. {cut_off} {one['files'][0]}"
                )
        if len(began) >= builders:
            return (
                f"With {name}, {builders} can build at once, or the usage runs out halfway. Start this one when another one is done. "
                f"The person doesn't have to do anything. {cut_off} <a file it had>"
            )
        began.append({"at": time.time(), "job": job, "files": files})
    return ""


def files_in(main: Path, part: str) -> list[str]:
    """The files and folders that this line names. What is between brackets only explains one."""
    found = []
    for item in re.split(r"[,;:&]|\sand\s", re.sub(r"\s\([^)]*\)", "", computer.names_inside(main, part))):
        whole = item.strip().strip("`'\"")
        named = [word.strip("`'\"").rstrip(".") for word in item.split() if "/" in word or re.search(r"\w\w\.[A-Za-z]|\.[A-Za-z]\w", word)]
        found += [whole] if whole and os.path.exists(main / whole) else named
    return list(filter(None, map(computer.one_name, found)))


def same(one: str, other: str) -> bool:
    """The same file, or one is a folder with the other in it. A Mac doesn't see capitals, and a folder like [id] is not a pattern."""
    one, other = one.lower(), other.lower()
    pairs = [(one, other.replace("[", "[[]")), (other, one.replace("[", "[[]"))]
    return "." in (one, other) or any(fnmatchcase(name, place) or fnmatchcase(name, f"{place}/*") for name, place in pairs)


def nobody_works(main: Path) -> None:
    """An agent that was refused or cut off may not hold up the next one."""
    with working(main) as began:
        began[:] = [one for one in began if time.time() - one["at"] < JUST_NOW]


def asked(chat: str) -> str:
    """What people and agents told this agent, from Claude Code's own notes about it."""
    said = []
    for line in Path(chat).read_text(errors="replace").splitlines() if chat and Path(chat).is_file() else []:
        entry = json.loads(line) if '"user"' in line else {}
        content = entry["message"]["content"] if entry.get("type") == "user" else []
        said += [content] if isinstance(content, str) else [part.get("text") or "" for part in content]
    return "\n".join(said)


def stopped(main: Path, chat: str = "") -> None:
    """Forgets the builder with these notes. Without them the oldest one goes, so nobody waits for nothing."""
    told = asked(chat)
    with working(main) as began:
        gone = next((one for one in began if not told or all(line in told for line in one["job"].splitlines())), None)
        if gone:
            began.remove(gone)


def forget(file: str) -> str:
    main = main_copy(Path.cwd())
    with working(main) as began:
        gone = next((one for one in began if any(same(file, name) for name in one["files"])), None)
        if not gone:
            return f"No builder that works now has {file}. They have: {', '.join(name for one in began for name in one['files']) or 'nothing'}."
        began.remove(gone)
    return f"Forgotten: {' / '.join(gone['job'].splitlines())}. Its files are free again."


# ---------- what it costs for someone who pays per token


def price(message: dict) -> float:
    usage, model = message.get("usage") or {}, message.get("model", "")
    if model == "<synthetic>":
        return 0
    into, out, cached = next(numbers for name, *numbers in PRICES if re.search(name, model))
    written = usage.get("cache_creation") or {}
    hour = written.get("ephemeral_1h_input_tokens") or 0
    minutes = (usage.get("cache_creation_input_tokens") or 0) - hour
    tokens_in = (usage.get("input_tokens") or 0) + 1.25 * minutes + 2 * hour + cached * (usage.get("cache_read_input_tokens") or 0)
    searches = (usage.get("server_tool_use") or {}).get("web_search_requests") or 0
    fast = 2 if usage.get("speed") == "fast" else 1
    return fast * (tokens_in * into + (usage.get("output_tokens") or 0) * out) / 1_000_000 + searches / 100


def cost_since(main: Path, since: float) -> float:
    """Adds up what Claude Code noted about this project and its copies. It is close to the bill, but not the bill."""
    chats = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")) / "projects"
    name = re.sub(r"[^A-Za-z0-9]", "-", str(main))
    messages: dict[str, float] = {}
    for file in [one for folder in chats.glob(f"{name}*") if folder.name == name or folder.name.startswith(f"{name}--") for one in folder.rglob("*.jsonl")]:
        if file.stat().st_mtime < since:
            continue
        for line in file.read_text(errors="replace").splitlines():
            if '"usage"' not in line:
                continue
            try:
                entry = json.loads(line)
                at = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp()
                message = entry["message"]
                # One message is written down several times while it grows. The last time has all of it.
                if at >= since and message.get("usage"):
                    messages[message["id"]] = max(price(message), messages.get(message["id"], 0))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    return sum(messages.values())


def spent(main: Path) -> float:
    """Since this feature started."""
    note = main / ".git/0slop/week.json"
    since = json.loads(note.read_text()).get("since") if note.exists() else None
    return cost_since(main, since) if since else 0


def set_it(words: list[str]) -> str:
    if words[0] not in KINDS or len(words) not in (1, 3) or (len(words) == 3 and (words[1] != "--feature" or not re.fullmatch(r"\d+(\.\d+)?", words[2]))):
        sys.exit(__doc__)
    limit = float(words[2]) if len(words) == 3 else None
    if limit is not None and most() is not None and limit > most() and not they_said(limit):
        return f"NOT CHANGED. More money needs the person's word. Ask them, and only use a number that is in their answer. It stays at ${most():g}."
    keep({"said": words[0], **({"feature": limit} if limit is not None else {})})
    return what_to_know()


def pick(number: int) -> str:
    """More builders use up the plan sooner, so only the person picks the number."""
    now = kind() or "pro"
    name, usual, _ = KINDS[now]
    if number < 1:
        return "NOT CHANGED. At least 1 builder has to work."
    if not they_said(number):
        return f"NOT CHANGED. Only the person picks this number. Ask how many, and only use a number that is in their answer. It stays at {together()}."
    keep({"together": {now: number}})
    if number <= usual:
        return f"From now on, at most {number} build at once."
    sooner = "the money for a feature is gone sooner" if now == "tokens" else "the limit of their plan is reached sooner, and then all work stands still until it starts again"
    return f"From now on, at most {number} build at once. Tell the person honestly: the usual number with {name} is {usual}. With {number}, {sooner}."


def they_said(number: float) -> bool:
    try:
        return number in yes.read(main_copy(Path.cwd())).get("numbers", [])
    except (OSError, subprocess.CalledProcessError):
        return False


if __name__ == "__main__":
    if sys.argv[1:2] == ["--set"] and len(sys.argv) > 2:
        print(set_it(sys.argv[2:]))
    elif sys.argv[1:2] == ["--most"] and len(sys.argv) == 3 and re.fullmatch(r"\d{1,2}", sys.argv[2]):
        print(pick(int(sys.argv[2])))
    elif sys.argv[1:2] == ["--stopped"] and len(sys.argv) == 3:
        print(forget(sys.argv[2]))
    elif len(sys.argv) == 1:
        print(what_to_know())
    else:
        sys.exit(__doc__)
