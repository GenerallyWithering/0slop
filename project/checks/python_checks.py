"""The checks for Python and PyQt6."""

from __future__ import annotations

import io
import json
import os
import re
import sys
import tempfile
import tokenize
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import computer
from found import ChecksBroken, Problem, ast_grep, start, start_json, too_long

SETTINGS = Path(__file__).resolve().parent / "python"
PATTERNS = json.loads((SETTINGS.parent / "history-comments.json").read_text())
HISTORY = re.compile("|".join(f"(?i:{one})" for one in PATTERNS["any_case"]) + "|" + "|".join(PATTERNS["exact_case"]))
SCREENS = "tests/screens"
SCREEN = re.compile(r"class (?=\w+(?:Window|Dialog|Page)\(|\w+\(.*\b(?:QMainWindow|QDialog)\b)(\w+)\(")
WINDOW_CODE = ["PyQt6", "PySide6", "AppKit"]

RUFF_RULES = {"S110": "no-ignored-errors", "S112": "no-ignored-errors", "E722": "no-ignored-errors"}
SWITCH_OFF = re.compile(
    r"#\s*(noqa|ruff\s*:|flake8\s*:|type\s*:\s*ignore|pyright\s*:|ty\s*:\s*ignore|pylint\s*:|mypy\s*:|ast-grep-ignore)",
    re.IGNORECASE,
)


def ruff(root: Path, files: list[str]) -> set[Problem]:
    config = ["--config", str(SETTINGS / "ruff.toml"), "--ignore-noqa", "--no-cache", "--output-format", "json"]
    problems = set()
    for item in start_json([str(computer.own_tool("ruff")), "check", *config, "--", *files], root):
        path = Path(item["filename"]).resolve().relative_to(root).as_posix()
        code = item["code"] or ""
        if code.startswith("ANN"):
            if path.startswith("src/"):
                problems.add(Problem(path, item["location"]["row"], "types-match", item["message"]))
            continue
        # The message of a banned name is the rule it breaks.
        rule = item["message"].rpartition(": ")[2] if code == "TID251" else RUFF_RULES.get(code, "file-must-parse")
        problems.add(Problem(path, item["location"]["row"], rule))
    return problems


def comments(root: Path, files: list[str]) -> set[Problem]:
    problems = set()
    for name in files:
        try:
            tokens = list(tokenize.tokenize(io.BytesIO((root / name).read_bytes()).readline))
        except (tokenize.TokenError, SyntaxError):
            problems.add(Problem(name, 1, "file-must-parse"))
            continue
        for token in tokens:
            if token.type == tokenize.COMMENT:
                if SWITCH_OFF.search(token.string):
                    problems.add(Problem(name, token.start[0], "no-switch-off-comments"))
                if HISTORY.search(token.string):
                    problems.add(Problem(name, token.start[0], "no-history-comments"))
    return problems


def is_installed() -> bool:
    return computer.own_tool("ruff").exists()


def quick(root: Path, files: list[str]) -> set[Problem]:
    """The checks that look at one file at a time."""
    grep = ast_grep(computer.own_tool("ast-grep"), SETTINGS / "ast-grep.yml", root, files)
    grep = {problem for problem in grep if problem.rule != "style-file-only" or not problem.path.endswith("/ui/style.py")}
    return ruff(root, files) | grep | comments(root, files) | too_long(root, files)


def pyright(root: Path) -> set[Problem]:
    """With settings of its own, so a project can't loosen them."""
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder).resolve() / "pyrightconfig.json"
        # Pyright quietly checks nothing when this path is not relative.
        source = os.path.relpath(root / "src", file.parent)
        settings = json.loads((SETTINGS / "pyright.json").read_text())
        file.write_text(json.dumps({**settings, "include": [source], "extraPaths": [source]}))
        command = [str(computer.own_tool("pyright")), "--project", str(file), "--pythonpath", sys.executable, "--outputjson"]
        found = json.loads(start(command, root))
    if not found["summary"]["filesAnalyzed"]:
        raise ChecksBroken("Pyright found no files to check.")
    return {
        Problem(Path(item["file"]).relative_to(root).as_posix(), item["range"]["start"]["line"] + 1, "types-match", item["message"])
        for item in found["generalDiagnostics"]
        if item["severity"] == "error"
    }


def vulture(root: Path) -> set[Problem]:
    folders = [name for name in ("src", "tests") if (root / name).is_dir()]
    command = [str(computer.own_tool("vulture")), *folders, "--config", str(SETTINGS / "vulture.toml")]
    unused = r"^(src[/\\].+?):(\d+): (unused (?:function|method|class|property) .+|unreachable .+) \("
    found = re.findall(unused, start(command, root, (0, 3)), re.MULTILINE)
    named = [(path.replace("\\", "/"), int(line), what) for path, line, what in found]
    return {Problem(path, below_decorators(root / path, line), "no-dead-code", what) for path, line, what in named}


def below_decorators(file: Path, line: int) -> int:
    lines = file.read_text().splitlines()
    while line < len(lines) and lines[line - 1].lstrip().startswith("@"):
        line += 1
    return line


def module_file(root: Path, module: str) -> str:
    path = Path("src", *module.split("."))
    return (path / "__init__.py" if (root / path).is_dir() else path.with_suffix(".py")).as_posix()


def import_linter(root: Path) -> set[Problem]:
    problems = set()
    for core in (root / "src").glob("*/core"):
        app = core.parent.name
        others = [f"{app}.ui"] if (core.parent / "ui").is_dir() else []
        settings = (SETTINGS / "importlinter.ini").read_text().format(app=app, forbidden="\n    ".join(others + WINDOW_CODE))
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "importlinter.ini"
            file.write_text(settings)
            command = [str(computer.own_tool("lint-imports")), "--config", str(file), "--no-cache"]
            shown = start(command, root, env=computer.environment({"PYTHONPATH": str(root / "src"), "COLUMNS": "1000"}))
        for module, lines in re.findall(r"^\s*-\s+(\S+) -> \S+ \((l\..+)\)$", shown, re.MULTILINE):
            for line in re.findall(r"\d+", lines):
                problems.add(Problem(module_file(root, module), int(line), "core-without-windows"))
    return problems


def screens(root: Path) -> set[Problem]:
    """Opens every screen in tests/screens/ without showing it. See python/look.py."""
    if not list((root / SCREENS).glob("*.py")):
        return set()
    problems = set()
    for screen, rule, detail in json.loads(start([sys.executable, str(SETTINGS / "look.py"), "--root", str(root)], root, (0,))):
        file, _, name = screen.partition("-")
        lines = (root / SCREENS / f"{file}.py").read_text().splitlines()
        line = next((number for number, text in enumerate(lines, 1) if f'"{name}"' in text), 1)
        problems.add(Problem(f"{SCREENS}/{file}.py", line, rule, f"In {screen}: {detail}"))
    return problems


def unlisted_screens(root: Path) -> set[Problem]:
    listed = "\n".join(file.read_text() for file in (root / SCREENS).glob("*.py"))
    return {
        Problem(file.relative_to(root).as_posix(), number, "screens-listed", f"{name.group(1)} is missing.")
        for file in (root / "src").rglob("*.py")
        for number, line in enumerate(file.read_text().splitlines(), 1)
        if (name := SCREEN.match(line)) and not re.search(rf"\b{name.group(1)}\b", listed)
    }


def whole(root: Path) -> set[Problem]:
    """The checks that need the whole project. They don't wait for each other."""
    if not list((root / "src").rglob("*.py")):
        return set()
    with ThreadPoolExecutor() as pool:
        return set().union(*pool.map(lambda find: find(root), (pyright, vulture, import_linter, screens, unlisted_screens)))
