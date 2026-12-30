"""Runs every check on a project and prints what broke and how to fix it.

    python checks/run.py                     everything
    python checks/run.py src/app/window.py   only these files, with the quick checks
    python checks/run.py --root <folder>     another copy of the project
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tomllib
from pathlib import Path

import python_checks
import secrets_check
import theirs
import web_checks
from found import ChecksBroken, Problem
from place import ADDED

import trial

HERE = Path(__file__).resolve().parent
# The answer sheets break the rules on purpose. public/ holds files that other tools made.
NOT_OURS = ("checks/answer-sheets/", "checks/web/", "public/")
RULES = tomllib.loads((HERE / "rules.toml").read_text())
MOST_PAGE_LINES = 60
LANGUAGES = {python_checks: (".py", ".pyw"), web_checks: (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".css", ".scss")}
# These are about how a new app is built. A project that was there before has its own way.
OUR_WAY = {"style-file-only", "types-match", "one-page", "no-use-effect", "short-files"}
# Their own checker may need such a comment, so it is only pointed out.
ONLY_POINTED_OUT = {"no-switch-off-comments"}


def only_warns(rule: str) -> bool:
    if ADDED and rule in ONLY_POINTED_OUT:
        return True
    turned_on = tomllib.loads((HERE / "blocking.toml").read_text())["blocking"]
    return RULES[rule].get("trial", False) and rule not in turned_on


def show(problem: Problem) -> str:
    rule = RULES[problem.rule]
    detail = f"\n{problem.detail}" if problem.detail else ""
    return f"{problem.path}:{problem.line}   {problem.rule}\n{rule['why']}{detail}\nFix: {rule['fix']}"


def project_files(root: Path) -> list[str]:
    """Every file git tracks or would track. Ignored files can't be committed, so they don't count."""
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    listed = subprocess.run(command, cwd=root, capture_output=True, text=True, check=True).stdout
    names = sorted(set(listed.split("\0")) - {""})
    return [name for name in names if (root / name).is_file() and not name.startswith(NOT_OURS)]


def allowed() -> set[tuple[str, str]]:
    listed = tomllib.loads((HERE / "exceptions.toml").read_text()).get("exception", [])
    if any(not item.get("reason") for item in listed):
        raise ChecksBroken("An exception in checks/exceptions.toml has no reason.")
    return {(item["path"], item["rule"]) for item in listed}


def too_long_to_load(root: Path) -> set[Problem]:
    """Every chat reads CLAUDE.md, so it has to stay about one page."""
    page = root / "CLAUDE.md"
    lines = len(page.read_text().splitlines()) if page.exists() else 0
    return {Problem("CLAUDE.md", MOST_PAGE_LINES + 1, "one-page", f"It has {lines} lines.")} if lines > MOST_PAGE_LINES else set()


def new_problems(root: Path, files: list[str] | None) -> list[Problem]:
    """In a project that was there before, only lines that are new or changed have to follow the rules."""
    work = theirs.changed(root)
    names = work if files is None else [name for name in files if name in work]
    if not names:
        return []
    problems = secrets_check.find(root, names)
    for language, endings in LANGUAGES.items():
        mine = [name for name in names if name.endswith(endings)]
        if mine and language.is_installed():
            problems |= language.quick(root, mine)
    lines = {name: theirs.changed_lines(root, name) for name in names}
    skip = allowed()
    return sorted(
        problem for problem in problems
        if problem.rule not in OUR_WAY and (problem.path, problem.rule) not in skip
        and (lines[problem.path] is None or problem.line in lines[problem.path])
    )


def check(root: Path, files: list[str] | None = None) -> list[Problem]:
    root = root.resolve()
    if ADDED:
        return new_problems(root, files)
    names = project_files(root) if files is None else [name for name in files if not name.startswith(NOT_OURS)]
    problems = secrets_check.find(root, names) | too_long_to_load(root)
    for language, endings in LANGUAGES.items():
        mine = [name for name in names if name.endswith(endings)]
        if mine:
            problems |= language.quick(root, mine)
            if files is None and not any(problem.rule == "file-must-parse" for problem in problems):
                problems |= language.whole(root)
    skip = allowed()
    return sorted(problem for problem in problems if (problem.path, problem.rule) not in skip)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="*")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    options = parser.parse_args()
    try:
        problems = check(options.root, options.files or None)
    except ChecksBroken as broken:
        print(broken)
        return 2
    warnings = [problem for problem in problems if only_warns(problem.rule)]
    broken = [problem for problem in problems if problem not in warnings]
    trial.remember(options.root, warnings)
    print("\n\n".join(map(show, broken)) or "All checks pass.")
    if warnings:
        print(f"\n{trial.HEADING}\n")
        print("\n\n".join(map(show, warnings)))
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
