"""When an agent wants to finish: sends it back while a check or test fails, or work isn't committed."""

import json
import re
import subprocess
from pathlib import Path

import kit
import computer
import shaky
import style
import subscription
import times
from cards import problems
from go import DRAFT, PICTURES, judge
from jobs import open_jobs, why_go_on, write_now

from place import BASE, SENDS, is_test
from qa import problem_in as problem_in_report
from trial import warnings_in

MOST_TRIES = 3
TITLE = "## Result"
LOOKS = ("qa", "wander", "style")
BUILDERS = ("dev", "front-end")
HAND_IN_WORK = (*BUILDERS, *LOOKS)


def problem_in(copy: Path) -> str:
    unsaved = kit.git("status", "--porcelain", "--", ".", f":!{DRAFT}", *([f":!{PICTURES}"] if copy == kit.MAIN else []), where=copy)
    ahead = kit.git("log", f"{BASE}..HEAD", "--oneline", where=copy)
    if not unsaved and not ahead:
        return ""
    good, report = judge(copy, [])
    if not good:
        return report
    if unsaved:
        return f"Commit your work on a branch first. Not committed yet:\n{unsaved}"
    return problems(copy) or style.no_test_yet(copy) or shaky.problem_in(copy) or new_warnings(warnings_in(report))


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
if copy and event.get("agent_type") in LOOKS:
    problem = style.problem_in(kit.MAIN, copy, report_in(event)) if event["agent_type"] == "style" else rules_broken_in_tests(copy) or problem_in_report(kit.MAIN, copy, report_in(event), event["agent_type"] == "wander")
    if not problem and event["agent_type"] == "qa" and re.search(r"## Result\s+Ready\b", report_in(event)):
        problem = shaky.problem_in(copy)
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
