"""Gives an agent the open jobs and the decisions, when a chat starts and after it was shortened or cleared."""

import json
from pathlib import Path

import kit
import theirs
from cards import brief
from jobs import open_jobs, write_now
from place import ADDED

import person
import plan

MOST = 9500   # Claude Code cuts anything over 10,000 characters

event = kit.event()
jobs = open_jobs()
write_now(jobs)
copy = kit.copy_of(Path(event["cwd"])) if ADDED else None
if copy:
    theirs.link(kit.MAIN, copy)
is_qa = event.get("agent_type") == "qa"


def give(context: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event["hook_event_name"], "additionalContext": context}}))


if event.get("agent_type") == "wander":
    give(person.who())
    raise SystemExit   # It has to look with fresh eyes, so it hears nothing else.
parts = ["# The plan\n\n" + plan.standing(kit.MAIN)]
if (kit.MAIN / plan.DRAFT).exists():
    parts.append(f"{plan.DRAFT} is a plan that the person hasn't said go to yet.")
models = Path.home() / ".claude/rules/pstack-models.md"
if "agent_id" not in event:
    parts.append("# The person's own models for pstack's roles\n\n" + (models.read_text() if models.is_file() else "None."))
page = kit.HOME / "docs" / "project.md"
if ADDED and page.exists():
    parts.append(page.read_text())
parts += ["# Decisions so far\n\n" + (kit.MAIN / "docs/choices.md").read_text()]
parts += [f"# Open job on {name}\n\n{brief(text) if is_qa else text}" for name, text in jobs.items()]
pstack = kit.MAIN / ".claude/pstack/skills"
if pstack.is_dir():
    parts.insert(0, f"pstack's skills are in {pstack}/<name>/SKILL.md. Read one when your instructions name it.")
else:
    parts.insert(0, f"pstack is missing. Tell the person, and run: python3 {kit.MAIN}/checks/install.py")
parts.insert(0, person.who() if "agent_id" in event else person.what_to_know())
context = "\n\n".join(parts)
if len(context) > MOST:
    context = context[:MOST - 100] + "\n\nThis was cut off. NOW.md lists every open job. Read the card you need."
give(context)
