"""Before an agent that writes code starts: is its job in the plan, and is it that feature's turn?"""

import re

import kit
from cards import JOB
from jobs import agents_at_work, building

import plan
import subscription
from place import SETTINGS

BUILDERS = ("dev", "front-end")
TEST_FOLDERS = [where.rstrip("/") for where in SETTINGS.get("tests", {}).get("where", ["tests/"]) if where.endswith("/")]
TESTERS = ("qa", "wander", "style")
PART = re.compile(r"Part \d+ of (?!1\b)\d+: \S|Part 1 of 1,? because \S")


def first_lines(prompt: str) -> list[str]:
    """What kind of job it is, and which part."""
    return [line.strip("*# ") for line in prompt.splitlines() if line.strip("*# ")][:2]


def why_not(prompt: str) -> str:
    first, part = [*first_lines(prompt), "", ""][:2]
    job = JOB.match(first)
    if not job:
        return (
            "Start the prompt with one line that says what kind of job this is: 'Feature: <its name in the plan>', "
            "'Bug: <what is wrong>', or 'Small change: <what>' for something tiny that the person asked for themselves."
        )
    if not PART.match(part):
        return (
            "The second line says which part of the work this is: 'Part 1 of 3: <files it may change>'. Split the work over as many agents as "
            "there are parts that don't change the same files, and start them at the same time. Only when that can't be done: "
            "'Part 1 of 1, because <why it can't be split>: <files it may change>'."
        )
    files = subscription.files_in(kit.MAIN, part)
    if not files:
        return (
            "The second line has to name the files or folders that this builder may change, like src/app/ui/list.py. "
            "A script uses them to check that two builders never work in the same file."
        )
    whole = next((name for name in files if name.rstrip("/") in TEST_FOLDERS), "")
    if whole:
        return (
            f"This part takes the whole folder {whole}, and every builder needs a test there, so nobody else could start. "
            "Name the exact test files in it, and give the new ones a name now."
        )
    if job[1] != "Feature":
        return ""
    feature = plan.current(kit.MAIN)
    if not feature:
        return "Nothing in the plan is left to build. New features need a plan that the person said go to. See the work skill."
    if job[2].strip() != feature.name:
        return f"One feature at a time. {feature.name} comes first. For a new idea: python3 checks/plan.py --next \"<idea>\""
    return ""


event = kit.event()
asked = event["tool_input"]
prompt = asked.get("prompt", "")
reason = why_not(prompt) if asked.get("subagent_type") in BUILDERS else ""
if not reason and asked.get("subagent_type") in BUILDERS:
    if not agents_at_work():
        subscription.nobody_works(kit.MAIN)
    lines = first_lines(prompt)
    reason = subscription.why_not_start(kit.MAIN, "\n".join(lines), subscription.files_in(kit.MAIN, lines[1]))
if reason:
    kit.send_back(f"Blocked. {reason}")
if "agent_id" not in event and asked.get("subagent_type") in (*BUILDERS, *TESTERS):
    kit.NOTES.mkdir(exist_ok=True)
    building(event["session_id"]).touch()
