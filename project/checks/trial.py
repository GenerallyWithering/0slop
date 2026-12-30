"""New rules only warn at first. After 10 jobs, a rule that has nothing left to complain about starts to block.

    python3 checks/trial.py      what each new rule caught so far
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from go import git, main_copy, save_in_git, unsaved
from place import BASE

LONG_ENOUGH = 10
MOST_KEPT = 20
BLOCKING = "checks/blocking.toml"
HEADING = "Only warnings, because these rules are new. Fix them, or say why the rule is wrong:"


def notes(main: Path) -> Path:
    return main / ".git/0slop/trial.json"


def read(main: Path) -> dict:
    file = notes(main)
    return json.loads(file.read_text()) if file.exists() else {"jobs": 0, "caught": {}}


def write(main: Path, kept: dict) -> None:
    notes(main).parent.mkdir(exist_ok=True)
    # Agents work at the same time, so nobody may read a half-written file.
    draft = notes(main).with_suffix(f".{os.getpid()}")
    draft.write_text(json.dumps(kept))
    draft.replace(notes(main))


def remember(root: Path, warnings: list) -> None:
    """Keeps the line of code of each warning, because the line numbers move."""
    main = main_copy(root)
    kept = read(main)
    for problem in warnings:
        lines = (root / problem.path).read_text(errors="replace").splitlines()
        code = lines[problem.line - 1].strip() if problem.line <= len(lines) else ""
        caught = kept["caught"].setdefault(problem.rule, [])
        if f"{problem.path}: {code}" not in caught and len(caught) < MOST_KEPT:
            caught.append(f"{problem.path}: {code}")
    if warnings:
        write(main, kept)


def count_job(main: Path, report: str) -> str:
    """Called after each merge, with what the checks said about it. Says which rules may block from now on."""
    kept = read(main)
    kept["jobs"] += 1
    write(main, kept)
    if kept["jobs"] % LONG_ENOUGH:
        return ""
    ready = [rule for rule in on_trial(main) if not re.search(rf":\d+   {rule}$", report, re.MULTILINE)]
    return block(main, ready) if ready else ""


def on_trial(main: Path) -> list[str]:
    text = (main / BLOCKING).read_text()
    # The hooks run with the computer's own Python, which can be too old for tomllib.
    rules = re.findall(r"^\[(.+)\]\ntrial = true\n(?!never_blocks)", (main / "checks/rules.toml").read_text(), re.MULTILINE)
    return [rule for rule in rules if f'"{rule}"' not in text]


def warnings_in(report: str) -> str:
    return report[report.index(HEADING) :] if HEADING in report else ""


def report(main: Path) -> str:
    kept = read(main)
    shown = [f"{rule} caught {len(lines)}:\n" + "\n".join(f"  {line}" for line in lines) for rule, lines in kept["caught"].items()]
    return f"After {kept['jobs']} jobs:\n\n" + ("\n\n".join(shown) or "Nothing caught yet.")


def block(main: Path, rules: list[str]) -> str:
    if git("branch", "--show-current", where=main) != BASE or unsaved(main):
        return ""
    added = "".join(f'\n  "{rule}",' for rule in rules)
    (main / BLOCKING).write_text((main / BLOCKING).read_text().replace("blocking = [", f"blocking = [{added}"))
    save_in_git(main, [BLOCKING], "Let the proven rules block")
    return f"These rules proved themselves, so they block from now on: {', '.join(rules)}"


if __name__ == "__main__":
    print(report(main_copy(Path.cwd())))
