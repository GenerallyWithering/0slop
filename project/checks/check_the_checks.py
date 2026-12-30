"""Tests every check against its answer sheet, then switches it off to prove the test notices.

    python checks/check_the_checks.py            all of them
    python checks/check_the_checks.py RULE...    only these. ui means the sheets with windows and pages
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec, module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType

import python_checks
import run
import web_checks
from go import link_packages, main_copy

SHEETS = run.HERE / "answer-sheets"
BAD = re.compile(r"(#|//|/\*|<!--) BAD(\s*\*/\}?|\s*-->)?$")


def used() -> list[str]:
    """A web project has no Mac tools installed, and a Mac project has no web tools."""
    there = {"python": find_spec("PyQt6") is not None, "web": (run.HERE / "web/node_modules").is_dir()}
    return [language for language, installed in there.items() if installed]


def sheets(wanted: list[str]) -> list[Path]:
    """One folder for each rule in each language this project uses, like answer-sheets/python/no-timer-fix."""
    found = [sheet for language in used() for sheet in sorted((SHEETS / language).glob("*/"))]
    return [sheet for sheet in found if not wanted or sheet.name in wanted]


def found_in(sheet: Path) -> set[tuple[str, int]]:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve() / "project"
        shutil.copytree(sheet, root)
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        return {(p.path, p.line) for p in run.check(root) if p.rule in (sheet.name, "file-must-parse")}


def expected_in(sheet: Path) -> set[tuple[str, int]]:
    return {
        (file.relative_to(sheet).as_posix(), number)
        for file in sheet.rglob("*")
        if file.is_file()
        for number, line in enumerate(file.read_text().splitlines(), 1)
        if BAD.search(line)
    }


def mistakes(sheet: Path) -> list[str]:
    name = f"{sheet.parent.name}/{sheet.name}"
    if not list(sheet.rglob("*good*")):
        return [f"{name}: the answer sheet needs good code too"]
    expected, found = expected_in(sheet), found_in(sheet)
    missed = [f"{name}: missed {file}:{line}" for file, line in sorted(expected - found)]
    false_alarms = [f"{name}: false alarm at {file}:{line}" for file, line in sorted(found - expected)]
    unnoticed = [] if expected else [f"{name}: switching the check off would go unnoticed"]
    return missed + false_alarms + unnoticed


def screen_mistakes(sheet: Path) -> list[str]:
    """These sheets are windows, not lines. BAD says which rule each one breaks, and GOOD breaks none."""
    windows = import_file(sheet)
    expected = {name: {rule} for name, (_, rule) in windows.BAD.items()} | {name: set() for name in windows.GOOD}
    found = {name: set() for name in expected}
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder).resolve() / python_checks.SCREENS / "sheet.py"
        file.parent.mkdir(parents=True)
        looks = sheet.parent / "looks.py"
        if looks.exists():
            shutil.copy(looks, file.parent.parent / "looks.py")
        file.write_text(sheet.read_text() + "\nSCREENS = {name: build for name, (build, _) in BAD.items()} | GOOD\n")
        for problem in python_checks.screens(Path(folder).resolve()):
            found[re.match(r"In sheet-(\w+): ", problem.detail).group(1)].add(problem.rule)
    return [
        f"{sheet.parent.name}/{sheet.name}: {name} should report {sorted(expected[name])}, but reports {sorted(found[name])}"
        for name in expected
        if expected[name] != found[name]
    ]


def page_mistakes(folder: Path, looks: dict | None = None) -> list[str]:
    """A page breaks the one rule in its name, like hidden_bad_ui-names_2.html, or none."""
    pages = [{"name": page.name, "url": page.as_uri(), "saved": {}} for page in sorted(folder.glob("*.html"))]
    found = {page["name"]: set() for page in pages}
    for name, rule, _ in web_checks.look(folder, pages, looks):
        found[name].add(rule)
    expected = {name: {name.split("_bad_")[1].split("_")[0]} if "_bad_" in name else set() for name in found}
    return [
        f"pages/{name} should report {sorted(expected[name])}, but reports {sorted(found[name])}"
        for name in found
        if expected[name] != found[name]
    ]


def import_file(file: Path) -> ModuleType:
    spec = spec_from_file_location(file.stem, file)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    wanted = sys.argv[1:]
    link_packages(main_copy(run.HERE), run.HERE.parent)
    chosen = [(mistakes, sheet) for sheet in sheets(wanted)]
    if "web" in used() and (not wanted or "ui" in wanted):
        chosen.append((page_mistakes, SHEETS / "pages"))
        chosen.append((lambda folder: page_mistakes(folder, {"largest text": {"size": "150%"}}), SHEETS / "tv"))
    if "python" in used() and (not wanted or "ui" in wanted):
        chosen += [(screen_mistakes, sheet) for sheet in [*sorted((SHEETS / "screens").glob("*.py")), SHEETS / "tv/windows.py"]]
    with ThreadPoolExecutor(4) as pool:
        wrong = [mistake for found in pool.map(lambda job: job[0](job[1]), chosen) for mistake in found]
    if not chosen:
        wrong = ["There is nothing to test. Run checks/install.py first."]
    print("\n".join(wrong) or f"All {len(chosen)} answer sheets match. Languages: {', '.join(used())}.")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
