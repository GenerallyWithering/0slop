"""Before an edit or a command: protects the checks and the main branch.

A script that an agent writes can still get around this. merge.py is the second lock, because it looks at the result.
"""

import re
import shlex
from pathlib import Path

import destroys
import kit
import theirs
from place import ADDED, BASE, RELEASE, SETTINGS, is_test

GUARDED = ("checks/", ".claude/", "conftest.py", ".github/", "docs/plan.md")
PRIVATE = [name.rstrip("/") for name in SETTINGS.get("private", [])]
THEIR_RULES = tuple(SETTINGS.get("guarded", []))
ONLY_TESTS = ("qa", "wander", "style")
INTO = r"(\.0slop\.json|\bchecks/|\bdocs/plan\.md|\.git/|\.claude/(?!worktrees|skills/verify-))"
WRITES_TO_GUARDED = re.compile(
    # Only the file right after ">" counts, and only the files of that one command.
    rf"(?<![-=])>\|?\s*[^\s;|&<>]*{INTO}"
    rf"|(\btee\b|\bsed\s+-i|\brm\b|\bmv\b|\bcp\b|\btruncate\b)[^|;&\n]*{INTO}"
)
# Where the output goes. It ends at a ; or && that sticks to it, or the next command would belong to this one.
WRITES_TO = re.compile(r"""\d?>>?[&|]?\s*("[^"]*"|'[^']*'|[^\s;&|()<>"']+)""")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1")
SHELL = re.compile(r"\b(ba|z)?sh\b(?!\S*\.)")
RUNS_ITS_TEXT = re.compile(rf"{SHELL.pattern}|\b(python[\d.]*|node)\s+(-\s*)?<<")
LEAD_ONLY = re.compile(r"\b(merge|allow|plan|slop)\.py\b|\bchecks\.(merge|allow|plan|slop)\b")
ONLY_READS = re.compile(r"\s*(cat|head|tail|grep|wc|ls|cd|git\s+(log|show|diff|blame)|sed\s+-n\s+['\"]?[\d,$]+p['\"]?)(\s[^<>`$&]*)?")
BY_NAME = re.compile(r"(^|[;&|(]\s*|\bsudo\s+|\bxargs\s+)(killall|pkill)\b")
SHOWS_A_WINDOW = re.compile(r"(?s)\bpython.*QApplication\(|(^|[;&|]\s*)open\s|\bpython[\d.]*\s+(\S*\bsrc/|\S*__main__\.py)")
ITS_BRANCHES = "|".join(re.escape(name) for name in (BASE, RELEASE) if name)
OPENS_A_PICTURE = re.compile(r"(^|[;&|]\s*)(open|start|xdg-open)\s[^;&|]*\.(png|jpe?g|html?|pdf)\b")
PYTHON_FILE = re.compile(r"\bpython[\d.]*\s+([^\s-]\S*\.py)\b")
PYTHON_MODULE = re.compile(r"\bpython[\d.]*\s+-m\s+(\w+)")
CHANGES = ("commit", "merge", "rebase", "cherry-pick", "push")
ON_MAIN = re.compile(rf"\bgit\b[^|;&]*\s({'|'.join(CHANGES)})\b")
TO_MAIN = re.compile(
    rf"\bgit\b[^|;&]*\s(push\b[^|;&]*[\s:]({ITS_BRANCHES})\b|update-ref\b|branch\s+(-f|--force|-M|-D\s+({ITS_BRANCHES}))\b)"
    r"|\bgh\b[^|;&]*(\bpr\s+merge\b|/merge\b)"
)


def is_app(name: str) -> bool:
    return not name.startswith((".0slop/", ".claude/")) if ADDED else name.startswith(("src/", "tests/"))


def why_not_edit(path: Path, agent: str) -> str:
    if ".git" in path.parts:
        return "Only git and the kit's scripts write in .git."
    copy = kit.copy_of(path)
    if not copy:
        return ""
    name = path.resolve().relative_to(copy.resolve()).as_posix()
    if agent in ONLY_TESTS and not is_test(name):
        return "You only write tests. Report the bug instead."
    if not agent and copy == kit.MAIN and is_app(name):
        return "You are the lead here, so you don't write app code. Give the job to a dev or front-end agent."
    if not path.exists():
        return ""
    if name.startswith("checks/") and kit.git("branch", "--show-current", where=copy).startswith("check/"):
        return ""
    if name == "docs/plan.md":
        return "The person said go to this plan. A change to it goes in docs/new-plan.md, and they say go again."
    if name.startswith(THEIR_RULES) and THEIR_RULES:
        return f"{name} is one of this project's own rules. Only the person decides about those."
    if name.startswith(GUARDED) and not name.startswith((".claude/worktrees/", ".claude/skills/verify-")):
        return f"{name} is protected. Fix the code instead. If the rule is wrong here, ask the person."
    return ""


def without_text(command: str, runs: re.Pattern[str] = SHELL) -> str:
    """The command without the text it writes between <<EOF and EOF."""
    lines, kept, end = command.replace("\\\n", " ").split("\n"), [], ""
    for line in lines:
        if end:
            end = "" if line.strip() == end else end
            continue
        kept.append(line)
        starts = HEREDOC.search(line)
        if starts and not runs.search(line):
            end = starts[2]
    return "\n".join(kept)


def one_by_one(command: str) -> list[list[str]]:
    """The words of every command in this line. A | between quotes is part of a word."""
    reader = shlex.shlex(WRITES_TO.sub(" ", command).replace("\n", " ; "), posix=True, punctuation_chars=True)
    reader.whitespace_split = True
    reader.commenters = ""
    parts: list[list[str]] = [[]]
    try:
        for word in reader:
            if set(word) <= set("();<>|&"):
                parts.append([])
            else:
                parts[-1].append(word)
    except ValueError:
        return [command.split()]
    return parts


def searches_in(words: list[str], cwd: Path) -> list[Path]:
    """The folders that this command searches with everything in them. Without a folder, it searches where it runs."""
    tool = next((word for word in words if word in ("grep", "rg")), "")
    if not tool or words[0] not in (tool, "git"):
        return []
    after = words[words.index(tool) + 1:]
    if words[0] == "git" and "-C" in words[:words.index(tool)]:
        cwd = cwd / words[words.index("-C") + 1]
    if words[0] == "grep" and not any(re.fullmatch(r"-[a-zA-Z]*[rR][a-zA-Z]*|--(dereference-)?recursive", word) for word in after):
        return []
    places = [word for word in after if not word.startswith("-")][1:]
    return [(cwd / place).resolve() for place in places if place != "*" and (cwd / place).exists()] or [cwd.resolve()]


def opens_private(command: str, cwd: Path) -> str:
    """The private folder that a command names, or that it goes through because it searches a folder above it."""
    for name in PRIVATE:
        last = re.escape(name.rsplit("/", 1)[-1])
        left_out = re.compile(rf"""(--exclude(-dir)?[= ]|(--glob|-g)[= ]?['"]?!|:!|:\(exclude\))['"]?(\S*/)?{last}(/\S*)?""")
        rest = left_out.sub("", command)
        if re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", rest):
            return name
        for words in one_by_one(rest) if rest == command else []:
            if any(((kit.copy_of(place) or kit.MAIN) / name).resolve().is_relative_to(place) for place in searches_in(words, cwd)):
                return name
    return ""


def changed_places(command: str, cwd: Path) -> list[Path]:
    """The folders where this command commits, merges or pushes: where it runs, or where `cd` or `git -C` goes first."""
    places = []
    for words in one_by_one(command):
        if words[:1] == ["cd"] and len(words) == 2 and (cwd / words[1]).is_dir():
            cwd = cwd / words[1]
        if not ON_MAIN.search(" ".join(words)):
            continue
        place, after = cwd, words[words.index("git") + 1:] if "git" in words else []
        while after[:1] and after[0].startswith("-"):
            if after[0] == "-C" and (place / after[1]).is_dir():
                place = place / after[1]
            after = after[2 if after[0] in ("-C", "-c") else 1:]
        if not after or after[0] in CHANGES:
            places.append(place)
    return places


def shows_a_window(command: str, cwd: Path) -> bool:
    """Starting the app, or a script with a window in it, without hiding it."""
    if "QT_QPA_PLATFORM=offscreen" in command or ONLY_READS.fullmatch(command) or re.match(r"\s*git\s", command):
        return False
    files = [cwd / name for name in PYTHON_FILE.findall(command) if not name.startswith("checks/")]
    draws = any(file.is_file() and "QApplication" in file.read_text(errors="ignore") for file in files)
    is_the_app = any((cwd / "src" / name).is_dir() or (cwd / name / "__main__.py").exists() for name in PYTHON_MODULE.findall(command))
    return draws or is_the_app or bool(SHOWS_A_WINDOW.search(command))


def why_not_run(command: str, cwd: Path, is_helper: bool) -> str:
    if "--no-verify" in command:
        return "--no-verify skips checks."
    if WRITES_TO_GUARDED.search(without_text(command)):
        return "checks/, .claude/, .git/ and docs/plan.md are protected. If a rule is wrong, ask the person."
    written, command = command, without_text(command, RUNS_ITS_TEXT)
    if is_helper and LEAD_ONLY.search(command) and not all(ONLY_READS.fullmatch(part) for part in re.split(r"&&|\|\||[;|\n]", command)):
        return "Only the main chat merges, asks for exceptions or changes the plan. Hand your branch back."
    private = opens_private(command, cwd)
    if private:
        return f"{private} is private. Name the folders you want to search, or leave it out: git grep <words> -- ':!{private}'"
    if BY_NAME.search(command):
        return "Stopping programs by name can stop something the person is using. Stop only what you started, by its number."
    if "QT_QPA_PLATFORM=cocoa" in command:
        return "That uses the person's real screen system, which froze a Mac before. Take pictures with: python3 checks/pictures.py"
    if OPENS_A_PICTURE.search(command):
        return "That opens a window on the person's screen while they do something else. Show it in the chat."
    if is_helper and shows_a_window(written, cwd):
        return "That can open a window on the person's screen. Drive the app with a test: python3 checks/go.py --test tests/<file>"
    if "RELEASE_COMMIT=" in command:
        return 'Only checks/merge.py --release starts a release, after the person said "release it" and the tests passed.'
    if TO_MAIN.search(command):
        return f"{BASE} only changes through checks/merge.py."
    if any(kit.git("branch", "--show-current", where=copy) == BASE for copy in map(kit.copy_of, changed_places(command, cwd)) if copy):
        return f"You are on {BASE}. Make a branch first, as a separate command: git switch -c job/<name>"
    return ""


def ask_or_stop(lost: str, event: dict) -> None:
    """The main chat asks the person, with a button. An agent in the background can't, so it hands back."""
    if "agent_id" in event or event.get("permission_mode") in ("bypassPermissions", "dontAsk"):
        kit.send_back(f"Blocked. This deletes for good: {lost}. Is there another way, like moving it or saving it in git first? Otherwise leave it, and say in your answer what the person has to decide.")
    kit.ask(f"This deletes for good: {lost}. Is that okay?")


event = kit.event()
where = kit.copy_of(Path(event["cwd"])) if ADDED else None
if where:
    theirs.link(kit.MAIN, where)
if event["tool_name"] == "Bash":
    reason = why_not_run(event["tool_input"]["command"], Path(event["cwd"]), "agent_id" in event)
else:
    reason = why_not_edit(Path(event["tool_input"].get("file_path", "/")), event.get("agent_type", ""))
if reason:
    kit.send_back(f"Blocked. {reason}")
if event["tool_name"] == "Bash":
    typed = event["tool_input"]["command"]
    lost = destroys.what_is_lost(without_text(typed, RUNS_ITS_TEXT), typed, Path(event["cwd"]), one_by_one)
    if lost:
        ask_or_stop(lost, event)
