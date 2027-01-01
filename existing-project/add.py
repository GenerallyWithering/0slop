"""Puts 0Slop in a project that is already there, in a folder of its own. None of the project's files change.

    python3 add.py --look FOLDER              what is in this project. Changes nothing
    python3 add.py FOLDER ANSWERS.json        adds 0Slop
    python3 add.py --update FOLDER            the newest 0Slop, with the same answers and notes
    python3 add.py --remove FOLDER            takes 0Slop out again
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import commands
from languages import tests_in

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "project/checks"))
import computer  # noqa: E402

PARTS = Path(__file__).resolve().parent / "parts"
MARK = "# 0Slop. Taken out again with: add.py --remove"
SLOP = ".0slop"
THEIR_OWN = ("docs", "release.sh", "project.json", "known.json", "page.json", "checks/exceptions.toml", "checks/blocking.toml")
NOTES = ("plan.md", "next.md", "choices.md", "feature-map.md", "ui-rules.md", "good-code.md")
SKILLS = ("work", "no-ai-design-slop", "audit-ai-design-slop")
AGENTS = ("dev", "front-end", "qa", "wander")
OWN_PAGE, OWN_SETTINGS = "CLAUDE.local.md", ".claude/settings.local.json"
RULE_FILES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules", ".cursor/rules", ".github/copilot-instructions.md", "CONTRIBUTING.md", "AI_POLICY.md", "AI.md", ".github/CONTRIBUTING.md", ".editorconfig")
PACKAGES = ("package.json", "pyproject.toml", "requirements.txt", "requirements-dev.txt", "go.mod", "Cargo.toml", "Gemfile", "composer.json", "pom.xml", "build.gradle", "build.gradle.kts", "Package.swift", "pubspec.yaml", "mix.exs", "Makefile", "justfile")
RELEASES = re.compile(r"main|master|prod|production|stable|live|releases?([/-].*)?")
# Folders and files with these names are only named, never opened.
PRIVATE_FOLDER = re.compile(r"private|secrets?|credentials?|passwords?|therapy|journals?|diary|diaries|medical", re.IGNORECASE)
PRIVATE_FILE = re.compile(r"\.env(rc)?(?!.*(example|sample|template|dist)$)(\..+)?|(secrets?|credentials?|passwords?)\.(json|ya?ml|toml|ini|txt|env)|.+\.(pem|key|p12)|id_(rsa|ed25519)", re.IGNORECASE)
WANTED = {"branch": str, "release": str, "release_with": str, "send": bool, "message_end": str, "guarded": list, "private": list, "link": list, "install": str, "packages": list, "env": dict, "start_env": dict, "start": str, "checks": list, "tests": dict}

# In a project of their own, 0Slop's files have other places than in a new app.
MOVED = [
    (re.compile(r"(?<![\w/.\\-])checks/"), f"{SLOP}/checks/"),
    (re.compile(r"(?<![\w/.\\-])docs/(?=(project|plan|new-plan|next|choices|feature-map|ui-rules|good-code|design|app)\.md|looks/)"), f"{SLOP}/docs/"),
    (re.compile(r"(?<![\w/.\\-])\.claude/pstack"), f"{SLOP}/.claude/pstack"),
    (re.compile(r"(?<![\w/.\\-])\.venv/bin/python"), f"{SLOP}/.venv/bin/python"),
    (re.compile(r'(?<![\w/.\\-])jobs/|(?<=")jobs(?=")'), lambda found: "0slop-" + found[0]),
]
STAYS = ("checks/install.py", "checks/place.py")


class Stopped(Exception):
    pass


def git(where: Path, *command: str) -> str:
    ran = subprocess.run(["git", *command], cwd=where, capture_output=True, text=True)
    if ran.returncode:
        raise Stopped(f"git {' '.join(command)} failed:\n{ran.stderr}")
    return ran.stdout.strip()


def says(where: Path, *command: str) -> str:
    """The output, or nothing when git says no."""
    return subprocess.run(["git", *command], cwd=where, capture_output=True, text=True).stdout.strip()


# ---------- looking


def look(folder: Path) -> str:
    """The facts that a script can find. What they mean is for the one who reads them."""
    top = says(folder, "rev-parse", "--show-toplevel")
    if not top:
        return "This folder isn't in git, so nothing could be undone. Offer to start with: git init, and one commit of everything as it is."
    if Path(top).resolve() != folder.resolve():
        return f"git's project starts higher up, in {top}. Open that folder instead."
    # With -z, git doesn't put a name with an accent between quotes.
    every, others = ([name for name in git(folder, "ls-files", "-z", *more).split("\0") if name] for more in ((), ("--others", "--directory")))
    private = looks_private([*every, *others])
    files = [name for name in every if not any(name == one or (one.endswith("/") and name.startswith(one)) for one in private)]
    kinds = Counter(Path(name).suffix or Path(name).name for name in files)
    tops = Counter(name.partition("/")[0] + "/" for name in files if "/" in name)
    tests = tests_in(files)
    default = says(folder, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    shown = {
        "Branch": f"{says(folder, 'branch', '--show-current') or 'none'}, and it has {len(every)} files",
        "Not saved in git": says(folder, "status", "--short") or "Nothing",
        "Other branches": ", ".join(says(folder, "for-each-ref", "--sort=-committerdate", "--count=12", "--format=%(refname:short)", "refs/heads").splitlines()),
        "On GitHub": f"{'yes' if says(folder, 'remote') else 'no'}. {f'People get {default} when they download it' if default and says(folder, 'remote') else maybe_released(folder)}",
        "Another way to release": own_release(folder) or "Nothing seen",
        "Other chats here": other_chats(folder) or "None in the last half hour",
        "Kinds of files": ", ".join(f"{name} {count}" for name, count in kinds.most_common(12)),
        "Folders": ", ".join(f"{name} {count}" for name, count in tops.most_common(20)),
        "Rules that are there": ", ".join(name for name in RULE_FILES if (folder / name).exists()) or "None",
        "How it is built": ", ".join(name for name in files if Path(name).name in PACKAGES and name.count("/") < 3) or "Nothing found",
        "What GitHub runs": ", ".join(name for name in files if name.startswith(".github/workflows/")) or "Nothing",
        "git hooks": hooks(folder),
        "Tests": f"{len(tests)}, like {', '.join(tests[:6])}" if tests else "None found",
        "Installed packages": ", ".join(name for name in (".venv", "venv", "node_modules", "vendor") if (folder / name).is_dir()) or "None here",
        "Biggest files": ", ".join(biggest(folder, files)),
        "Looks private. Don't read these without asking": ", ".join(private) or "Nothing",
        "The last changes": says(folder, "log", "-8", "--format=%s"),
        "In the way of 0Slop": ", ".join(in_the_way(folder)) or "Nothing",
        "How it is started, tested and checked": commands.show(folder, files),
    }
    return "\n".join(f"{name}: {value}" for name, value in shown.items())


def looks_private(names: list[str]) -> list[str]:
    """The highest folder, or the file, whose name says that it is private."""
    found = set()
    for name in names:
        *above, last = name.split("/")
        at = next((number for number, part in enumerate(above, 1) if PRIVATE_FOLDER.fullmatch(part)), 0)
        if at:
            found.add("/".join(above[:at]) + "/")
        elif PRIVATE_FILE.fullmatch(last):
            found.add(name)
    return sorted(found)


def maybe_released(folder: Path) -> str:
    """Without GitHub nothing says what people download, but a name can."""
    names = says(folder, "for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads", "refs/remotes/origin").splitlines()
    here = says(folder, "branch", "--show-current")
    maybe = sorted({name.removeprefix("origin/") for name in names if RELEASES.fullmatch(name.removeprefix("origin/"))} - {here})
    return f"Maybe people get the app from {' or '.join(maybe)}. Ask, before finished work goes there" if maybe else ""


def hooks(folder: Path) -> str:
    used = says(folder, "config", "core.hooksPath")
    there = [f"{name}/" for name in (".githooks", ".husky") if (folder / name).is_dir() and not used.startswith(name)]
    return (used or "the normal ones") + (f". {' and '.join(there)} is there too, but git doesn't use it on this computer. Read what it checks" if there else "")


def own_release(folder: Path) -> str:
    """What would refuse a plain push to the branch that people download."""
    used = Path(says(folder, "config", "core.hooksPath") or ".git/hooks")
    lock = next((place for place in (folder / used / "pre-push", folder / ".husky/pre-push") if place.is_file()), None)
    told = [f"{lock.relative_to(folder) if lock.is_relative_to(folder) else lock} runs before every push. Read what it lets through"] if lock else []
    default = says(folder, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if default and default != f"origin/{says(folder, 'branch', '--show-current')}" and says(folder, "rev-list", "--count", f"HEAD..{default}") not in ("", "0"):
        told.append(f"{default} has commits that this branch doesn't have. Find out how they are made")
    return ". ".join(told)


def other_chats(folder: Path) -> str:
    """The hooks count in every open chat, also one that is in the middle of something."""
    name = re.sub(r"[^A-Za-z0-9]", "-", str(folder))
    chats = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")) / "projects" / name
    busy = [one for one in chats.glob("*.jsonl") if time.time() - one.stat().st_mtime < 30 * 60]
    return f"{len(busy)} chats worked here in the last half hour, this one too. Ask the person if the others are done, before you add anything" if len(busy) > 1 else ""


def biggest(folder: Path, files: list[str]) -> list[str]:
    code = [name for name in files if (folder / name).is_file() and Path(name).suffix in (".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".rb", ".php", ".java", ".cs", ".swift", ".vue")]
    return sorted(code, key=lambda name: -(folder / name).stat().st_size)[:6]


def ours(folder: Path) -> list[str]:
    """Everything outside .0slop/ that 0Slop adds."""
    agents = [f".claude/agents/{name}.md" for name in (*AGENTS, "style")]
    return [*agents, *(f".claude/skills/{name}" for name in SKILLS)]


def in_the_way(folder: Path) -> list[str]:
    return [name for name in (SLOP, "0slop-jobs", *ours(folder)) if (folder / name).exists()]


# ---------- adding


def wrong_with(folder: Path, answers: dict) -> list[str]:
    wrong = [f"The answers have no '{name}', or it isn't a {kind.__name__}." for name, kind in WANTED.items() if not isinstance(answers.get(name), kind)]
    if wrong:
        return wrong
    if says(folder, "branch", "--show-current") != answers["branch"]:
        wrong.append(f"The project has to be on the working branch, {answers['branch']}. Make it with: git switch -c {answers['branch']}")
    if answers["release"] == answers["branch"]:
        wrong.append("People download the working branch. Pick another branch to work on, or leave release empty.")
    if answers["release"] and not says(folder, "rev-parse", "--verify", f"refs/heads/{answers['release']}"):
        github = says(folder, "rev-parse", "--verify", f"refs/remotes/origin/{answers['release']}")
        there = f" It is only on GitHub. Get it with: git branch {answers['release']} origin/{answers['release']}" if github else ""
        wrong.append(f"There is no branch called {answers['release']} on this computer.{there}")
    if says(folder, "status", "--porcelain"):
        wrong.append("There is work that isn't saved in git yet. Commit it first, or ask the person what to do with it.")
    tests = answers["tests"]
    if tests and not (isinstance(tests.get("where"), list) and tests["where"] and tests.get("all") and isinstance(tests["all"], (str, list))):
        wrong.append('tests needs "where", like ["tests/"], and "all", the command that runs everything, or a list of them.')
    if tests.get("some") and "{files}" not in tests["some"]:
        wrong.append('tests.some needs {files} in it, like "pytest -q {files}".')
    wrong += [f"{name} is linked into every copy, but it has files that git keeps. Only folders with installed packages belong there." for name in answers["link"] if says(folder, "ls-files", name)]
    return wrong


def moved(text: str) -> str:
    for old, new in MOVED:
        text = old.sub(new, text)
    return text


def put_files(folder: Path) -> None:
    """0Slop's own files, with the paths they have here. What belongs to the project stays when it is there already."""
    home = folder / SLOP
    for name in git(KIT, "ls-files", "project/checks", "project/.claude/hooks", "project/requirements-dev.txt").splitlines():
        inside = name.removeprefix("project/")
        if inside.startswith("checks/answer-sheets/") or inside == "checks/check_the_checks.py":
            continue
        target = home / inside
        if inside in THEIR_OWN and target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        text = (KIT / name).read_bytes()
        if inside.endswith((".py", ".md", ".toml")):
            text = (text.decode() if inside in STAYS else moved(text.decode())).encode()
        target.write_bytes(text)
    for name in NOTES:
        (home / "docs").mkdir(exist_ok=True)
        if not (home / "docs" / name).exists():
            (home / "docs" / name).write_text(moved((KIT / "project/docs" / name).read_text()))
    (home / "CLAUDE.md").write_text(moved((PARTS / "CLAUDE.md").read_text()))
    (folder / ".claude/agents").mkdir(parents=True, exist_ok=True)
    branch = json.loads((home / "project.json").read_text())["branch"]
    base = f"- Every job starts from the branch `{branch}`. What it changed: `git diff {branch}...`\n"
    more = {"dev": "dev.md", "front-end": "dev.md", "qa": "test.md", "wander": "test.md"}
    for name in AGENTS:
        text = (KIT / f"project/.claude/agents/{name}.md").read_text() + (PARTS / more[name]).read_text() + base
        (folder / f".claude/agents/{name}.md").write_text(moved(text.replace("git diff main...", f"git diff {branch}...")))
    (folder / ".claude/agents/style.md").write_text(moved((PARTS / "agents/style.md").read_text()).rstrip() + f"\n\n{base}")
    for name in SKILLS:
        shutil.copytree(KIT / "project/.claude/skills" / name, folder / ".claude/skills" / name, dirs_exist_ok=True)
        page = folder / ".claude/skills" / name / "SKILL.md"
        page.write_text(moved(page.read_text() + ((PARTS / "work.md").read_text() if name == "work" else "")))


def hide(folder: Path) -> None:
    """git has its own list of what to ignore on this computer. It isn't one of the project's files."""
    exclude = folder / ".git/info/exclude"
    exclude.parent.mkdir(exist_ok=True)
    links = json.loads((folder / SLOP / "project.json").read_text())["link"]
    names = [SLOP, *ours(folder), ".claude/worktrees/", OWN_PAGE, OWN_SETTINGS, *links]
    show(folder)
    before = exclude.read_text() if exclude.exists() else ""
    (folder / ".git/0slop").mkdir(exist_ok=True)
    exclude.write_text(before + ("" if before.endswith("\n") or not before else "\n") + "\n".join([MARK, *(f"/{name}" for name in names), MARK]) + "\n")


def show(folder: Path) -> None:
    exclude = folder / ".git/info/exclude"
    if exclude.exists():
        exclude.write_text(re.sub(rf"{re.escape(MARK)}\n.*?{re.escape(MARK)}\n", "", exclude.read_text(), flags=re.DOTALL))


def keep_old(folder: Path) -> None:
    """The person's own version goes back when 0Slop is taken out."""
    for name in (OWN_PAGE, OWN_SETTINGS):
        kept = folder / ".git/0slop/before-0slop" / name
        if (folder / name).exists():
            kept.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(folder / name, kept)


def own(folder: Path, name: str) -> str:
    kept = folder / ".git/0slop/before-0slop" / name
    return kept.read_text() if kept.exists() else ""


def settings(folder: Path) -> None:
    """Claude Code's settings for this computer only. The project's own settings stay as they are."""
    old = json.loads(own(folder, OWN_SETTINGS) or "{}")
    new = json.loads((KIT / "project/.claude/settings.json").read_text().replace('$CLAUDE_PROJECT_DIR/.claude/hooks', f'$CLAUDE_PROJECT_DIR/{SLOP}/.claude/hooks'))
    rules = old.get("permissions", {})
    allow = [*rules.get("allow", []), *(one.replace("checks/", f"{SLOP}/checks/") for one in new["permissions"]["allow"])]
    hooks = {name: [*old.get("hooks", {}).get(name, []), *new["hooks"].get(name, [])] for name in {**old.get("hooks", {}), **new["hooks"]}}
    # A copy of an agent has these files in another place, so the rule holds everywhere. protect_checks.py looks at commands.
    private = json.loads((folder / SLOP / "project.json").read_text()).get("private", [])
    deny = [*rules.get("deny", []), *(f"Read(//**/{name}{'**' if name.endswith('/') else ''})" for name in private)]
    if deny:
        rules = {**rules, "deny": deny}
    both = {**old, "worktree": {**old.get("worktree", {}), **new["worktree"]}, "permissions": {**rules, "allow": list(dict.fromkeys(allow))}, "hooks": hooks}
    (folder / OWN_SETTINGS).write_text(json.dumps(both, indent=2) + "\n")
    page = own(folder, OWN_PAGE)
    (folder / OWN_PAGE).write_text(f"{page.rstrip()}\n\n@{SLOP}/CLAUDE.md\n".lstrip())


def install(folder: Path) -> None:
    ran = subprocess.run([sys.executable, str(folder / SLOP / "checks/install.py")], capture_output=True, text=True)
    if ran.returncode:
        raise Stopped(f"0Slop's tools can't be installed:\n{ran.stdout}{ran.stderr}")
    web = folder / SLOP / "checks/web"
    if shutil.which("npm") and re.search(r"\.(jsx?|[mc]js|tsx?)$", git(folder, "ls-files"), re.MULTILINE):
        ran = subprocess.run([computer.command("npm"), "ci", "--no-fund", "--no-audit", "--loglevel=error"], cwd=web, capture_output=True, text=True)
        if ran.returncode:
            raise Stopped(f"0Slop's tools for JavaScript can't be installed:\n{ran.stdout}{ran.stderr}")


def add(folder: Path, answers: dict) -> str:
    if Path(says(folder, "rev-parse", "--show-toplevel") or folder.parent).resolve() != folder:
        raise Stopped(look(folder))
    clash = in_the_way(folder)
    if clash:
        raise Stopped(f"These are there already, and 0Slop would need the same names: {', '.join(clash)}")
    wrong = wrong_with(folder, answers)
    if wrong:
        raise Stopped("\n".join(wrong))
    before = says(folder, "status", "--porcelain", "--ignored")
    try:
        (folder / SLOP).mkdir()
        (folder / SLOP / "project.json").write_text(json.dumps({name: answers[name] for name in WANTED}, indent=2, ensure_ascii=False) + "\n")
        new_folders = [name for name in (".claude", ".claude/agents", ".claude/skills") if not (folder / name).exists()]
        (folder / SLOP / "added.json").write_text(json.dumps(new_folders))
        keep_old(folder)
        put_files(folder)
        hide(folder)
        settings(folder)
        install(folder)
        if says(folder, "status", "--porcelain"):
            raise Stopped(f"git sees files that it shouldn't:\n{says(folder, 'status', '--porcelain')}")
    except BaseException:
        remove(folder)
        if says(folder, "status", "--porcelain", "--ignored") != before:
            print("Something is left behind. Compare: git status --ignored", file=sys.stderr)
        raise
    return "0Slop is in the project. git sees no change. Next: python3 .0slop/checks/theirs.py --prove"


def update(folder: Path) -> str:
    if not (folder / SLOP / "project.json").exists():
        raise Stopped(f"{folder} has no 0Slop in it.")
    if computer.agents_at_work(says(folder, "worktree", "list", "--porcelain")):
        raise Stopped("Agents are working in this project now. Update it when they are done.")
    answers = json.loads((folder / SLOP / "project.json").read_text())
    fresh = [name for name in WANTED if name not in answers]
    (folder / SLOP / "project.json").write_text(json.dumps({**{name: WANTED[name]() for name in fresh}, **answers}, indent=2, ensure_ascii=False) + "\n")
    put_files(folder)
    hide(folder)
    settings(folder)
    install(folder)
    new = f"\nNew in project.json, and empty for now: {', '.join(fresh)}. SKILL.md says what goes there." if fresh else ""
    return "This project has the newest 0Slop. Start a new chat, so Claude loads it." + new


# ---------- taking it out


def unfinished(folder: Path) -> list[str]:
    """Agents' copies with work in them that isn't saved. Those are never thrown away."""
    copies = [line.partition(" ")[2] for line in says(folder, "worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")]
    return [copy for copy in copies if f"{folder.as_posix()}/.claude/worktrees/" in copy and says(Path(copy), "status", "--porcelain")]


def remove(folder: Path) -> str:
    if not (folder / SLOP).is_dir():
        raise Stopped(f"{folder} has no 0Slop in it.")
    left = unfinished(folder)
    if left:
        raise Stopped("Work in these copies isn't saved yet:\n" + "\n".join(left))
    for line in says(folder, "worktree", "list", "--porcelain").splitlines():
        copy = line.partition(" ")[2]
        if line.startswith("worktree ") and f"{folder.as_posix()}/.claude/worktrees/" in copy:
            says(folder, "worktree", "unlock", copy)
            computer.drop_links(Path(copy))
            says(folder, "worktree", "remove", copy)
    note = folder / SLOP / "added.json"
    new_folders = json.loads(note.read_text()) if note.exists() else []
    for name in ours(folder):
        file = folder / name
        shutil.rmtree(file) if file.is_dir() else file.unlink(missing_ok=True)
    for name in (OWN_PAGE, OWN_SETTINGS):
        kept = folder / ".git/0slop/before-0slop" / name
        (folder / name).unlink(missing_ok=True)
        if kept.exists():
            shutil.copyfile(kept, folder / name)
    show(folder)
    computer.remove(folder / SLOP)
    shutil.rmtree(folder / ".git/0slop", ignore_errors=True)
    (folder / ".git/0slop-install.lock").unlink(missing_ok=True)
    worktrees = folder / ".claude/worktrees"
    for place in (worktrees, *(folder / name for name in reversed(new_folders))):
        if place.is_dir() and not any(place.iterdir()):
            place.rmdir()
    branches = says(folder, "for-each-ref", "--format=%(refname:short)", "refs/heads/job", "refs/heads/qa", "refs/heads/wander").splitlines()
    kept = f"\nThese branches still have work that wasn't finished, so they stay: {', '.join(branches)}" if branches else ""
    return f"0Slop is out. Your files are as they were, and finished work stays.{kept}"


def main() -> str:
    words = sys.argv[1:]
    if len(words) != 2:
        sys.exit(__doc__)
    if words[0] == "--look":
        return look(Path(words[1]).resolve())
    if words[0] == "--update":
        return update(Path(words[1]).resolve())
    if words[0] == "--remove":
        return remove(Path(words[1]).resolve())
    return add(Path(words[0]).resolve(), json.loads(Path(words[1]).read_text()))


if __name__ == "__main__":
    try:
        print(main())
    except Stopped as reason:
        print(f"NOT DONE. {reason}")
        sys.exit(1)
