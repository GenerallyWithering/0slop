"""Lets one file break one rule, after the person says yes. Run it once to ask, and again after they say "allow it".

    python3 checks/allow.py FILE RULE "Why the rule is wrong here"
    python3 checks/allow.py --take-back FILE RULE      needs no yes, since it only makes things stricter
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yes
from go import git, main_copy, save_in_git, unsaved
from place import BASE

EXCEPTIONS = "checks/exceptions.toml"


def save(main: Path, text: str, message: str) -> str:
    """Commits the new list to main. Returns why it can't, or nothing."""
    if git("branch", "--show-current", where=main) != BASE or unsaved(main):
        return f"NOT CHANGED. {main} has to be on {BASE}, with nothing unsaved in it."
    (main / EXCEPTIONS).write_text(text)
    save_in_git(main, [EXCEPTIONS], message)
    return ""


def entry(path: str, rule: str) -> str:
    return f"\n[[exception]]\npath = {json.dumps(path, ensure_ascii=False)}\nrule = {json.dumps(rule)}\n"


def take_back(path: str, rule: str) -> str:
    main = main_copy(Path.cwd())
    text = (main / EXCEPTIONS).read_text()
    before, found, after = text.partition(entry(path, rule))
    if not found:
        return f"NOT CHANGED. There is no exception for {path} and {rule}."
    rest = after.partition("\n")[2]   # without its reason
    return save(main, before + rest, f"{path} must follow {rule} again") or f"{path} must follow {rule} again."


def allow(path: str, rule: str, reason: str) -> str:
    main = main_copy(Path.cwd())
    rules = re.findall(r"^\[(.+)\]$", (main / "checks/rules.toml").read_text(), re.MULTILINE)
    if rule not in rules or not reason.strip() or path.startswith("/"):
        return f"NOT ALLOWED. Give a file inside the project, a reason, and one of these rules: {', '.join(rules)}"
    wanted = {"path": path, "rule": rule, "reason": reason}
    said = yes.read(main)
    if said.get("kind") != "allow" or said.get("asked") != wanted:
        (main / yes.NOTES).mkdir(exist_ok=True)
        (main / yes.NOTES / "asked.json").write_text(json.dumps(wanted))
        return f'NOT ALLOWED YET. Tell the person that {path} would be allowed to break {rule}, and why. They can say "allow it".'
    added = entry(path, rule) + f"reason = {json.dumps(reason, ensure_ascii=False)}\n"
    problem = save(main, (main / EXCEPTIONS).read_text() + added, f"Allow {path} to break {rule}")
    if problem:
        return problem
    yes.use_up(main)
    (main / yes.NOTES / "asked.json").unlink()
    return f"{path} may now break {rule}."


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    answer = take_back(*sys.argv[2:]) if sys.argv[1] == "--take-back" else allow(*sys.argv[1:])
    print(answer)
    sys.exit(1 if answer.startswith("NOT") else 0)
