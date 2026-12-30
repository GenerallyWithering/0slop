"""Turns the person's answers into a new project with the kit in it.

    python3 setup.py --tools mac|web              says which tools are missing on this computer. mac is an app for this computer, also on Windows
    python3 setup.py FOLDER ANSWERS.json          sets everything up. SKILL.md shows what goes in ANSWERS.json
"""

from __future__ import annotations

import json
import keyword
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
sys.path.insert(0, str(KIT / "project/checks"))
import computer
import subscription

LEFT_OUT = shutil.ignore_patterns("__pycache__", "node_modules", ".venv", ".DS_Store")
FINE_IN_A_NEW_FOLDER = {".DS_Store", ".claude", ".git"}
GOOD_NAME = re.compile(r"[A-Za-z][A-Za-z0-9 -]{0,39}")
TAKEN = {"app", "checks", "conftest", "tests", *keyword.kwlist, *getattr(sys, "stdlib_module_names", ())}
WANTED = {
    "name": str, "kind": str, "who": str, "purpose": str, "never": list, "data": str, "done": str,
    "features": list, "open": list, "later": list, "decisions": list, "look": list,
}
FEATURE = {"name": str, "week": str, "lines": list}
LONGEST_LINE = 200
WEEK = re.compile(r"\d+(\.\d+)?( to \d+(\.\d+)?)?")
NEW_NODE = "process.exit(parseInt(process.versions.node) < 22 ? 1 : 0)"
HAS_PYTHON = "Python 3.11 or newer: brew install python"
ON_WINDOWS = {
    "git: xcode-select --install": "git: winget install Git.Git",
    HAS_PYTHON: f"Python 3.11 or newer: {computer.GET_PYTHON}",
    "GitHub's own tool: brew install gh": "GitHub's own tool: winget install GitHub.cli",
    "Node 22 or newer: brew install node": "Node 22 or newer: winget install OpenJS.NodeJS.LTS",
}
MADE_FOR = "Windows" if computer.WINDOWS else "Mac"
PYTHONS = ["python3.14", "python3.13", "python3.12", "python3.11"]


class Stopped(Exception):
    pass


def run(command: list[str], where: Path) -> str:
    ran = subprocess.run(command, cwd=where, capture_output=True, text=True)
    if ran.returncode:
        raise Stopped(f"This failed: {' '.join(command)}\n{ran.stdout}{ran.stderr}")
    return ran.stdout.strip()


def works(*command: str) -> bool:
    program = shutil.which(command[0])
    return bool(program) and subprocess.run([program, *command[1:]], capture_output=True).returncode == 0


def missing_tools(kind: str) -> list[str]:
    checks = {
        "git: xcode-select --install": works("git", "--version"),
        HAS_PYTHON: any(map(shutil.which, PYTHONS)) or sys.version_info >= (3, 11),
        "GitHub's own tool: brew install gh": bool(shutil.which("gh")),
        "a GitHub sign-in: gh auth login --web --git-protocol https": works("gh", "auth", "status"),
        "a name for git: git config --global user.name": works("git", "config", "user.name"),
        "an email for git: git config --global user.email": works("git", "config", "user.email"),
    }
    if kind == "web":
        checks["Node 22 or newer: brew install node"] = works("npm", "--version") and works("node", "-e", NEW_NODE)
    missing = [ON_WINDOWS.get(tool, tool) if computer.WINDOWS else tool for tool, there in checks.items() if not there]
    return missing if computer.has_python3() else [computer.NO_PYTHON3, *missing]


def wrong_with(answers: dict) -> list[str]:
    """Everything that is missing or can't be used, so it gets fixed in one go."""
    wrong = [f"{key} is missing or isn't a {kind.__name__}" for key, kind in WANTED.items() if not isinstance(answers.get(key), kind)]
    wrong += [f"{key} is not a known answer" for key in answers if key not in WANTED]
    if wrong:
        return wrong
    features = answers["features"]
    wrong = [f"a feature has no {key}" for one in features for key, kind in FEATURE.items() if not isinstance(one, dict) or not isinstance(one.get(key), kind)]
    if wrong:
        return wrong
    if not GOOD_NAME.fullmatch(answers["name"]):
        wrong.append("name may only have English letters, numbers, spaces and dashes, and starts with a letter")
    if answers["kind"] not in ("mac", "web"):
        wrong.append("kind is mac or web")
    lines = [answers[key] for key in ("who", "purpose", "data", "done")]
    lines += [line for key in ("never", "open", "later", "decisions", "look") for line in answers[key]]
    lines += [line for one in features for line in (one["name"], *one["lines"])]
    wrong += [f"not one short line: {line}" for line in lines if not isinstance(line, str) or "\n" in line or len(line) > LONGEST_LINE]
    if not features or not all(one["lines"] for one in features):
        wrong.append("features needs at least one, and each has at least one line")
    wrong += [f"week is a guess like 2 or 1 to 2, not {one['week']}" for one in features if not WEEK.fullmatch(one["week"])]
    return wrong


def package_name(name: str) -> str:
    """The name of the code folder. It can't be the same as something Python already has."""
    package = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return f"{package}_app" if package in TAKEN else package


def put_kit(folder: Path) -> None:
    shutil.copytree(KIT / "project", folder, dirs_exist_ok=True, ignore=LEFT_OUT)
    (folder / ".claude/kit-version").write_text(run(["git", "rev-parse", "HEAD"], KIT) + "\n")


def put_starter(folder: Path, kind: str, name: str) -> None:
    """Copies the starter app, with the real name in every file and file name."""
    package = package_name(name)

    def named(text: str) -> str:
        return re.sub(r"\bAPP\b", package, text.replace("APP_NAME", name))

    start = HERE / "starters" / kind
    skipped = {"__pycache__", "node_modules", ".DS_Store"}
    for source in sorted(start.rglob("*")):
        inside = source.relative_to(start)
        if source.is_file() and not skipped & set(inside.parts):
            target = folder / named(inside.as_posix())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(named(source.read_text()))
            shutil.copymode(source, target)


def bullets(lines: list[str]) -> str:
    return "\n".join(f"- {line}" for line in lines) or "None."


def add_lines(page: Path, lines: list[str]) -> None:
    page.write_text(page.read_text().rstrip("\n") + "\n\n" + bullets(lines) + "\n")


def write_answers(folder: Path, answers: dict) -> None:
    """Each answer goes to one place only."""
    parts = {
        "Who uses it": answers["who"],
        "The one thing it must do": answers["purpose"],
        "What it must never do": bullets(answers["never"]),
        "What it keeps": answers["data"],
        "The first version is done when": answers["done"],
    }
    text = "\n\n".join(f"## {title}\n\n{text}" for title, text in parts.items())
    what = f"A {MADE_FOR} app, in Python with PyQt6." if answers["kind"] == "mac" else "A website, in React and TypeScript."
    (folder / "docs/app.md").write_text(f"# {answers['name']}\n\n{what}\n\n{text}\n")
    reach = ("File, Settings, or Ctrl+," if computer.WINDOWS else "app menu, Settings, or ⌘,") if answers["kind"] == "mac" else "Settings at the top of every page"
    ready = f"Appearance: {reach}. Accent color, font and text size change right away and stay after a restart."
    add_lines(folder / "docs/feature-map.md", [ready])
    if answers["later"]:
        add_lines(folder / "docs/next.md", answers["later"])
    if answers["decisions"]:
        add_lines(folder / "docs/choices.md", answers["decisions"])
    style = "src/" + (f"{package_name(answers['name'])}/ui/style.py" if answers["kind"] == "mac" else "styles/theme.css")
    look = bullets(answers["look"] or ["The defaults: " + (f"a {MADE_FOR} app with cards, large numbers and blue as the accent color, like `example` in pictures/." if answers["kind"] == "mac" else "plain, with cards and one accent color.")])
    (folder / "docs/design.md").write_text(
        f"# The look of this app\n\nOnly what is special here. The rules for every app are in ui-rules.md, the values in {style}.\n\n{look}\n"
    )


def costs(guess: str) -> str:
    return f"About ${guess}." if subscription.kind() == "tokens" else f"About {guess}% of a week."


def write_plan(folder: Path, answers: dict) -> None:
    """The plan waits as a draft. The person talks about it in the next chat, and it starts when they say go."""
    parts = [f"# {answers['name']}: the first version"]
    for number, feature in enumerate(answers["features"], 1):
        lines = "\n".join(f"- [ ] {line}" for line in feature["lines"])
        parts.append(f"## {number}. {feature['name']}\n{costs(feature['week'])}\n\n{lines}")
    if answers["open"]:
        parts.append(f"## Still to talk about\n\n{bullets(answers['open'])}")
    (folder / "docs/new-plan.md").write_text("\n\n".join(parts) + "\n")


def prove(folder: Path) -> None:
    """Every check has to catch its planted mistakes, and the starter app has to pass all of them."""
    python = str(computer.python(folder))
    run([python, "checks/check_the_checks.py"], folder)
    run([python, "checks/go.py"], folder)


def put_on_github(folder: Path, name: str) -> str:
    if not works("gh", "auth", "status"):
        return "It is NOT on GitHub, because GitHub's tool isn't signed in."
    repo = re.sub(r"[ -]+", "-", name.lower())
    made = subprocess.run(["gh", "repo", "create", repo, "--private", "--source", ".", "--push"], cwd=folder, capture_output=True, text=True)
    if made.returncode:
        return f"It is NOT on GitHub:\n{made.stderr}"
    return f"It is on GitHub as a private repo: {made.stdout.strip()}"


def set_up(folder: Path, answers: dict) -> str:
    wrong = wrong_with(answers)
    if wrong:
        raise Stopped("The answers need fixing:\n" + bullets(wrong))
    folder.mkdir(parents=True, exist_ok=True)
    there = sorted({item.name for item in folder.iterdir()} - FINE_IN_A_NEW_FOLDER)
    if there:
        raise Stopped(f"{folder} isn't empty, so nothing was changed. It has: {', '.join(there[:5])}")
    if (folder / ".git").exists() and works("git", "-C", str(folder), "rev-parse", "HEAD"):
        raise Stopped(f"{folder} already has a git history, so nothing was changed.")
    before = set(folder.iterdir())
    try:
        make(folder, answers)
    except Exception:
        for item in set(folder.iterdir()) - before:
            computer.remove(item) if item.is_dir() else item.unlink()
        raise
    return f"{folder} is ready. Every check works, and the starter app passes them.\n{put_on_github(folder, answers['name'])}"


def make(folder: Path, answers: dict) -> None:
    put_kit(folder)
    put_starter(folder, answers["kind"], answers["name"])
    write_answers(folder, answers)
    run([sys.executable, "checks/install.py"], folder)
    run(["git", "init", "--quiet"], folder)
    run(["git", "symbolic-ref", "HEAD", "refs/heads/main"], folder)
    run(["git", "add", "--all"], folder)
    run(["git", "commit", "--quiet", "-m", f"Start {answers['name']}"], folder)
    prove(folder)
    write_plan(folder, answers)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    if sys.argv[1] == "--tools":
        missing = missing_tools(sys.argv[2])
        if not works(sys.executable, str(KIT / "project/checks/install.py"), "--pstack"):
            missing.append("pstack, which could not be downloaded. Is there internet?")
        if any("winget" in tool for tool in missing):
            missing.append(computer.OPEN_AGAIN)
        print("Missing:\n" + bullets(missing) if missing else "Every tool is there.")
        return
    try:
        print(set_up(Path(sys.argv[1]).expanduser().resolve(), json.loads(Path(sys.argv[2]).read_text())))
    except Stopped as reason:
        sys.exit(f"STOPPED. {reason}")


if __name__ == "__main__":
    main()
