"""Suggests how a project is started, tested and checked, from its own files. add.py --look shows it.

Nothing is run here, and nothing is written. A suggestion only counts after theirs.py --prove.
"""

from __future__ import annotations

import json
import re
import shlex
import shutil
import sys
from pathlib import Path

from languages import CHECKERS, ENDINGS, READERS, Place, tests_in, where_tests_are

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "project/checks"))
import running  # noqa: E402

# The file that shows that a folder is a project in this language.
STARTS_WITH = {
    "Python": r"(pyproject\.toml|setup\.py|setup\.cfg|requirements\.txt|Pipfile|manage\.py|pytest\.ini|tox\.ini)",
    "JavaScript": r"package\.json", "Go": r"go\.mod", "Rust": r"Cargo\.toml", "Ruby": r"(Gemfile|Rakefile)", "PHP": r"composer\.json",
    "Java": r"(pom\.xml|build\.gradle(\.kts)?|settings\.gradle(\.kts)?)", "C#": r"[^/]+\.(slnx?|csproj)", "C++": r"CMakeLists\.txt",
    "Swift": r"Package\.swift", "Dart": r"pubspec\.yaml", "Elixir": r"mix\.exs",
}
# The top one of these also builds what is under it. In the other languages a folder can stand on its own.
ONE_FOR_ALL = ("Java", "C#", "C++", "Rust", "Swift")
NOT_THE_APP = re.compile(r"(^|/)(node_modules|vendor|third_party|examples?|fixtures?|testdata|templates?|docs|tests?|e2e|\.\w+)/")
DEEPEST = 2
MOST_PLACES = 8
NOT_FOR_US = re.compile(r"\$\{\{|\b(deploy|publish|release|upload|push|docker|sudo|curl|install)\b|--fix\b|--write\b")
TARGETS = {"test": ("test", "tests", "unit-test", "test-unit"), "check": ("lint", "typecheck", "type-check", "check"), "start": ("dev", "run", "start", "serve")}
TARGET = re.compile(r"^([\w-]+)(?:[ \t][^:=\n]*)?:(?!=)[^\n]*\n((?:[ \t]+[^\n]*(?:\n|\Z))*)", re.MULTILINE)
# These run one test after another, unless this helper is there and used.
ONE_BY_ONE = {"pytest": ("pytest-xdist", r"(^|\s)(-n[ =]?(auto|logical|\d)|--numprocesses)"), "rspec": ("parallel_tests", "parallel_rspec"), "phpunit": ("ParaTest", "paratest")}
MANY_TESTS = 100
FIELDS = ("link", "packages", "install", "checks", "all", "start", "env")


# ---------- what the project runs by itself


def github_runs(text: str) -> list[tuple[str, str]]:
    """Each command in a workflow, and the folder that it runs in. Read as lines, because Python can't read YAML by itself."""
    found = []
    usual = re.search(r"^\s*defaults:\s*\n\s*run:\s*\n(?:\s*shell:.*\n)?\s*working-directory:\s*(\S+)", text, re.MULTILINE)
    lines = text.splitlines()
    step: list[str] = []
    for line in [*lines, "- end:"]:
        if re.match(r"\s*- [\w-]+:", line):
            found += step_runs(step, usual[1] if usual else ".")
            step = []
        step.append(line)
    return found


def step_runs(step: list[str], usual: str) -> list[tuple[str, str]]:
    where = next((line.partition("working-directory:")[2].strip().strip("'\"") for line in step if "working-directory:" in line), usual)
    number = next((number for number, line in enumerate(step) if re.match(r"\s*(- )?run:", line)), None)
    if number is None:
        return []
    first = step[number].partition("run:")[2].strip()
    block = [first]
    if re.fullmatch(r"[|>][-+]?", first):
        edge = step[number].index("run:")
        block = [line.strip() for line in step[number + 1:] if len(line) - len(line.lstrip()) > edge or not line.strip()]
    elif first[:1] in "'\"" and first[:1]:
        block = [first[1:-1]]
    found = []
    for line in re.sub(r"\\\n\s*", "", "\n".join(block)).splitlines():
        for command in map(str.strip, line.split("&&")):
            if command.startswith("cd "):
                where = f"{where}/{command[3:].strip()}"
            elif command and not command.startswith("#"):
                found.append((folder_name(where), command))
    return found


def folder_name(where: str) -> str:
    """ "." is the project itself, and every other folder ends with a slash."""
    parts: list[str] = []
    for part in where.split("/"):
        parts = parts[:-1] if part == ".." else [*parts, part] if part not in ("", ".") else parts
    return "/".join(parts) + "/" if parts else ""


def targets(root: Path, at: str) -> list[tuple[str, str, str]]:
    """From a Makefile or a justfile: what kind of target it is, how to call it, and what it does."""
    found = []
    for file, tool in (("Makefile", "make"), ("justfile", "just")):
        page = root / at / file
        made = {name: lines for name, lines in TARGET.findall(page.read_text(errors="replace"))} if page.is_file() else {}
        for kind, names in TARGETS.items():
            name = next((name for name in names if name in made), "")
            if name:
                found.append((kind, f"{tool} {name}", made[name]))
    return found


# ---------- the places with code


def places(root: Path, files: list[str]) -> list[Place]:
    found: list[tuple[str, str]] = []
    for language, pattern in STARTS_WITH.items():
        ats = sorted({name[: found_at.start(1)] for name in files if (found_at := re.search(rf"(?:^|/)({pattern})$", name)) and not NOT_THE_APP.search(name)}, key=lambda at: (at.count("/"), at))
        for at in ats:
            above = [other for kind, other in found if kind == language and at.startswith(other)]
            has_code = any(name.startswith(at) and name.endswith(ENDINGS[language]) for name in files)
            # Many projects have a script of their own with the name setup.py.
            if [name for name in files if re.fullmatch(rf"{re.escape(at)}{pattern}", name)] == [f"{at}setup.py"] and not re.search("setuptools|distutils", (root / at / "setup.py").read_text(errors="replace")):
                continue
            if at.count("/") <= DEEPEST and has_code and not (above and (language in ONE_FOR_ALL or is_workspace(root, above[-1], language))):
                found.append((language, at))
    if not any(language == "Python" for language, _ in found) and any(re.search(r"(^|/)(test_\w+|\w+_test)\.py$", name) for name in files):
        found.append(("Python", ""))
    if not found:
        plain = next((language for language in ("Python", "JavaScript", "PHP", "Ruby", *(["C++"] if "Makefile" in files else [])) if any(name.endswith(ENDINGS[language]) for name in files)), "")
        pages = sorted((name[: -len("index.html")] for name in files if re.search(r"(^|/)index\.html$", name)), key=len)
        found = [("JavaScript", pages[0])] if plain == "JavaScript" and pages else [(plain, "")] if plain and plain != "JavaScript" else []
    return [read(root, at, language, files, [other for kind, other in found if kind == language and other != at and other.startswith(at)]) for language, at in found[:MOST_PLACES]]


def is_workspace(root: Path, at: str, language: str) -> bool:
    """The top package.json also runs the ones under it."""
    top = root / at / "package.json"
    return language == "JavaScript" and ((root / at / "pnpm-workspace.yaml").exists() or (top.exists() and '"workspaces"' in top.read_text(errors="replace")))


def read(root: Path, at: str, language: str, files: list[str], nested: list[str]) -> Place:
    mine = [name[len(at):] for name in files if name.startswith(at) and not any(name.startswith(other) for other in nested)]
    made = targets(root, at)
    # "make test" is for this language when it calls a tool of this language. The recipe says so.
    commands = [(f"{call}  # {' '.join(lines.split())}", "Makefile" if call.startswith("make") else "justfile") for kind, call, lines in made if kind != "start"]
    for name in files:
        if re.match(r"\.github/workflows/[^/]+\.ya?ml$", name):
            text = (root / name).read_text(errors="replace")
            commands += [(command, name) for where, command in github_runs(text) if where == at and not NOT_FOR_US.search(command)]
    place = Place(root, at, language, mine, commands)
    READERS[language](place)
    place.all = [command.partition("  # ")[0] for command in place.all]
    place.checks = [command.partition("  # ")[0] for command in place.checks]
    starts = [call for kind, call, _ in made if kind == "start"]
    if starts and not place.start and not any(note.startswith("Start: ") for note in place.notes):
        place.take("start", starts[0], "Makefile")
    where = where_tests_are(place)
    # Rust keeps small tests inside the code, so there may be no file for them.
    place.where = where or ([f"{at}tests/"] if place.all else [])
    return place


# ---------- putting it together


def inside(place: Place, command: str) -> str:
    return f"(cd {shlex.quote(place.at)} && {command})" if place.at else command


def together(found: list[Place]) -> dict:
    """The same names as in project.json. What isn't here is for the one who reads the project."""
    every = [inside(place, command) for place in found for command in place.all]
    every = list(dict.fromkeys(every))
    # The names of the test files start at the project's folder, so one alone only runs from there.
    tested = [place for place in found if place.all]
    some = tested[0].some if len(every) == 1 and len(tested) == 1 and not tested[0].at else ""
    tests = {"where": list(dict.fromkeys(where for place in tested for where in place.where)), "all": every[0] if len(every) == 1 else every, "some": some} if every else {}
    if why_alone(found):
        tests["alone"] = True
    env: dict[str, str] = {}
    for place in found:
        for name, value in place.env.items():
            env[name] = f"{env[name]}:{value}" if name in env else value
    return {
        "link": [f"{place.at}{name}" for place in found for name in place.link],
        "packages": [f"{place.at}{name}" for place in found for name in place.packages],
        "install": " && ".join(inside(place, place.install) for place in found if place.install),
        "env": env,
        "start": next((inside(place, place.start) for place in found if place.start), ""),
        "checks": list(dict.fromkeys(inside(place, command) for place in found for command in place.checks)),
        "tests": tests,
    }


def why_alone(found: list[Place]) -> str:
    """Why only one copy may be tested at a time."""
    commands = [inside(place, command) for place in found for command in place.all]
    return running.why_alone(found[0].root, commands, [f"{place.at}{name}" for place in found for name in place.tests()]) if commands else ""


def not_here(place: Place) -> list[str]:
    """Tools that this needs and that this computer doesn't have."""
    words = [re.sub(r"^((\w+=\S+|\{|\() )*", "", command).split()[0] for line in [*place.all, *place.checks, place.start, place.install] for command in line.split(" && ") if command]
    return sorted({word for word in words if re.fullmatch(r"[\w-]+", word) and word not in ("cd", "for", "bad") and not shutil.which(word)})


def one_by_one(place: Place) -> list[str]:
    many = len(tests_in(place.files))
    if many < MANY_TESTS:
        return []
    settings = " ".join([*place.all, *map(place.read, ("pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini", "composer.json"))])
    return [
        f"  The {many} files with tests run one after another. {helper} can run them at the same time. Offer it, and never add it without a yes."
        for tool, (helper, used) in ONE_BY_ONE.items() if re.search(rf"\b{tool}\b", " ".join(place.all)) and not re.search(used, settings, re.MULTILINE)
    ]


def about(place: Place) -> str:
    lines = [f"{place.language} in {place.at or 'the project folder'}"]
    for name in FIELDS:
        value = getattr(place, name)
        if value:
            shown = value if isinstance(value, str) else json.dumps(value) if isinstance(value, dict) else ", ".join(value) if name in ("link", "packages") else " and ".join(value)
            lines.append(f"  {'tests' if name == 'all' else name}: {shown}   (from {place.from_file.get(name) or 'its files'})")
    if not place.all:
        lines.append(f"  No tests that can run{', but these look like tests: ' + ', '.join(place.tests()[:3]) if place.tests() else ''}. Then nothing shows if a change works. Tell the person that.")
    if not place.start and not any(note.startswith("Start: ") for note in place.notes):
        lines.append("  No start found. Is it an app? Then look how it starts. Leave start empty if you can't find it, and tell the person.")
    if not place.checks:
        language = "Kotlin" if place.language == "Java" and place.like(r"\.kt$") and not place.like(r"\.java$") else place.language
        lines.append(f"  No checker. You can offer this free one. Never add it without a yes: {CHECKERS[language]}")
    missing = not_here(place)
    if missing:
        lines.append(f"  Not on this computer, so this can't run here yet: {', '.join(missing)}")
    return "\n".join([*lines, *one_by_one(place), *(f"  {note}" for note in place.notes)])


def show(root: Path, files: list[str]) -> str:
    """What add.py --look says about the commands."""
    found = places(root, files)
    if not found:
        made = {kind: call for kind, call, _ in reversed(targets(root, ""))}
        said = ", ".join(f"{kind}: {call}" for kind, call in made.items())
        return f"\n0Slop doesn't know this language yet. {f'Its Makefile has {said}.' if said else 'Nothing says how it is tested.'} Find the commands yourself, or leave tests empty and tell the person."
    starts = [inside(place, place.start) for place in found if place.start]
    more = f"\nThere is more than one start. start can only have one, so pick what the person opens: {' or '.join(starts)}" if len(starts) > 1 else ""
    alone = why_alone(found)
    if alone:
        more += f"\nThe tests run in one copy at a time, because {alone}. That is \"alone\" under tests. Builders who finish together wait for each other, so take it out if it isn't needed."
    return "\n" + "\n".join(map(about, found)) + f"\nTogether, for project.json. This is a guess from the files above, and only counts after theirs.py --prove:\n{json.dumps(together(found), indent=2, ensure_ascii=False)}{more}"
