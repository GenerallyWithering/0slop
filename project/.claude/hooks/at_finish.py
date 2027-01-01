"""When an agent wants to finish: sends it back while a check or test fails, or work isn't committed."""

import json
import re
import subprocess
import sys
import threading
from pathlib import Path

import kit
import computer
import shaky
import style
import subscription
import theirs
import times
from cards import problems
from go import DRAFT, PICTURES, fingerprint, judge, passes, tests_come_first
from jobs import open_jobs, why_go_on, write_now

from place import BASE, SENDS, is_test
from qa import problem_in as problem_in_report
from trial import warnings_in

MOST_TRIES = 3
# Claude Code stops an agent after ten silent minutes.
MOST_WAITING = 8 * 60
TITLE = "## Result"
LOOKS = ("qa", "wander", "style")
BUILDERS = ("dev", "front-end")
HAND_IN_WORK = (*BUILDERS, *LOOKS)


def problem_in(copy: Path) -> str:
    unsaved = kit.git("status", "--porcelain", "--", ".", f":!{DRAFT}", *([f":!{PICTURES}"] if copy == kit.MAIN else []), where=copy)
    ahead = kit.git("log", f"{BASE}..HEAD", "--oneline", where=copy)
    if not unsaved and not ahead:
        return ""
    good, report = judge(copy, [], since=0 if tests_come_first() else None)
    if not good:
        return report
    if unsaved:
        return f"Commit your work on a branch first. Not committed yet:\n{unsaved}"
    return problems(copy) or style.no_test_yet(copy) or steady(copy) or new_warnings(warnings_in(report))


def steady(copy: Path) -> str:
    return shaky.problem_in(copy, since=0 if tests_come_first() else None)


def wait_for_tests(copy: Path) -> bool:
    """It started them, and wants to end while they run. Says if they still run after the longest wait."""
    folder = Path(kit.git("rev-parse", "--absolute-git-dir", where=copy))

    def until_free() -> None:
        for file in filter(Path.exists, (folder / "finishing.lock", folder / "judging.lock")):
            with file.open("a") as held:
                computer.lock(held)

    waits = threading.Thread(target=until_free, daemon=True)
    waits.start()
    waits.join(MOST_WAITING)
    return waits.is_alive()


def answered(copy: Path) -> bool:
    known = passes(kit.MAIN)
    said = known.get(fingerprint(kit.MAIN, copy))
    return bool(said) and (not said.get("good", True) or not shaky.new_tests(copy) or shaky.version_of(copy) in known)


def tests_first(copy: Path) -> str:
    """Slow tests can't run here: Claude Code stops the agent after ten silent minutes, and then what they said was lost."""
    nothing_new = not kit.git("status", "--porcelain", where=copy) and not kit.git("log", f"{BASE}..HEAD", "--oneline", where=copy)
    if not tests_come_first() or event.get("agent_type") == "style" or nothing_new and event.get("agent_type") not in LOOKS:
        return ""
    still_busy = wait_for_tests(copy)
    asked = kit.NOTES / f"untested-{who}"
    if answered(copy):
        asked.unlink(missing_ok=True)
        return ""
    times_asked = int(asked.read_text()) if asked.exists() else 0
    if times_asked >= MOST_TRIES and not still_busy:
        asked.unlink()
        builder_is_done()
        print(json.dumps({"systemMessage": f"NOT TESTED. {event.get('agent_type') or 'This chat'} ended {MOST_TRIES + 1} times without the tests. Its result doesn't count. Run this in {copy}, and then send a tester: python3 .0slop/checks/go.py --finish"}))
        sys.exit()
    theirs.link(kit.MAIN, copy)
    kit.NOTES.mkdir(exist_ok=True)
    asked.write_text(str(times_asked + 1))
    return (
        "You are not done yet: nobody tested exactly these files. Run this now: python3 .0slop/checks/go.py --finish\n"
        "Start it in the background, with a timeout of two hours (7200000), or Claude Code stops it while the others test. Then run the same command again: that one "
        "waits for the first and gives the same answer, and nothing runs twice. Never stop it, and change nothing until it says what it found.\n"
        + ("A test that shows a bug may fail. Then end with your whole report again." if event.get("agent_type") in LOOKS else "Fix what fails, commit it, and run it again. Then end with what you said before.")
    )


def rules_broken_in_tests(copy: Path) -> str:
    """A tester's test may fail, because that is how it shows a bug. It still has to follow the rules, or the next agent has to clean it up."""
    files = kit.git("diff", "--name-only", "--diff-filter=d", f"{BASE}...HEAD", where=copy).splitlines()
    files = [name for name in files if is_test(name)]
    good, report = judge(copy, files, tests=False) if files else (True, "")
    return "" if good else f"Fix this in the tests you wrote, commit it, and end with your whole report again:\n{report}"


def new_warnings(warnings: str) -> str:
    """A warning only holds the agent back once."""
    seen = kit.NOTES / f"warned-{who}"
    if not warnings or (seen.exists() and seen.read_text() == warnings):
        return ""
    kit.NOTES.mkdir(exist_ok=True)
    seen.write_text(warnings)
    return warnings


def send(copy: Path) -> str:
    """Puts the finished branch on GitHub as a backup, if the project is there. Returns what went wrong."""
    branch = kit.git("branch", "--show-current", where=copy)
    if not SENDS or branch in ("", BASE) or not kit.git("remote", where=copy) or not kit.git("log", f"{BASE}..HEAD", "--oneline", where=copy):
        return ""
    pushed = subprocess.run(["git", "push", "--quiet", "origin", branch], cwd=copy, capture_output=True, text=True)
    return pushed.stderr if pushed.returncode else ""


def report_in(event: dict) -> str:
    """Its report. Some agents hand it in first, and then end with one more sentence."""
    last = event.get("last_assistant_message") or ""
    transcript = Path(event.get("agent_transcript_path") or "/nowhere")
    if TITLE in last or not transcript.is_file():
        return last
    for line in reversed(transcript.read_text(errors="replace").splitlines()):
        entry = json.loads(line) if TITLE in line else {}
        content = entry.get("message", {}).get("content") if entry.get("type") == "assistant" else None
        for part in content if isinstance(content, list) else []:
            words = [part.get("text"), *(part.get("input") or {}).values()]
            found = next((text for text in words if isinstance(text, str) and TITLE in text), None)
            if found:
                return found[found.index(TITLE):]
    return last


def builder_is_done() -> None:
    if copy and copy != kit.MAIN:
        computer.drop_links(copy)   # Claude Code can delete this copy now.
    if event.get("agent_type") in BUILDERS:
        subscription.stopped(kit.MAIN, event.get("agent_transcript_path") or "")


event = kit.event()
if "agent_id" in event and event.get("agent_type", "dev") not in HAND_IN_WORK:
    raise SystemExit   # A helper that looks something up. The agent that started it hands in the work.
who = event.get("agent_id") or event["session_id"]
write_now(open_jobs())
copy = kit.copy_of(Path(event["cwd"]))
tries_file = kit.NOTES / f"tries-{who}"
first = tests_first(copy) if copy else ""
if first:
    kit.send_back(first)
if copy and event.get("agent_type") in LOOKS:
    problem = style.problem_in(kit.MAIN, copy, report_in(event)) if event["agent_type"] == "style" else rules_broken_in_tests(copy) or problem_in_report(kit.MAIN, copy, report_in(event), event["agent_type"] == "wander")
    if not problem and event["agent_type"] == "qa" and re.search(r"## Result\s+Ready\b", report_in(event)):
        problem = steady(copy)
else:
    problem = problem_in(copy) if copy else ""
if not problem:
    tries_file.unlink(missing_ok=True)
    builder_is_done()
    not_sent = send(copy) if copy else ""
    if not_sent:
        print(json.dumps({"systemMessage": f"This branch is only on this computer, because GitHub said no:\n{not_sent}"}))
    go_on = "" if "agent_id" in event or event.get("stop_hook_active") else "\n\n".join(filter(None, [times.made_up(kit.MAIN, event.get("last_assistant_message") or ""), why_go_on(who)]))
    if go_on:
        kit.send_back(go_on)
else:
    tries = int(tries_file.read_text()) + 1 if tries_file.exists() else 1
    if tries > MOST_TRIES:
        tries_file.unlink()
        builder_is_done()
        print(json.dumps({"systemMessage": f"Stopped after {MOST_TRIES} tries. This is still broken:\n{problem}"}))
    else:
        kit.NOTES.mkdir(exist_ok=True)
        tries_file.write_text(str(tries))
        kit.send_back(
            f"You can't finish yet (try {tries} of {MOST_TRIES}).\n\n{problem}\n\n"
            "If you can't fix it, tell the person plainly what is still broken and what you tried."
        )
