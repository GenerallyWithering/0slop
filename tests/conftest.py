import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT / "project/checks"))
from computer import link

WEB_TOOLS = KIT / "project/checks/web/node_modules"
CARD = "# Job\n\n## Job\n{job}\n\n## Done when\nIt works.\n\n## Next step\n{left}\n\n## Features\n{features}\n\n## Decisions\n{decisions}\n"


class Project:
    """A project with the kit in it, and a way to talk to its hooks like Claude Code does."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def git(self, *command: str, where: Path | None = None) -> str:
        done = subprocess.run(["git", *command], cwd=where or self.folder, capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def hook(self, name: str, where: Path | None = None, **event) -> subprocess.CompletedProcess:
        event = {"cwd": str(where or self.folder), "session_id": "s1", "hook_event_name": "Test", **event}
        script = self.folder / ".claude/hooks" / f"{name}.py"
        return subprocess.run(["python3", str(script)], input=json.dumps(event), capture_output=True, text=True)

    def says(self, prompt: str, **event) -> None:
        assert self.hook("on_prompt", prompt=prompt, **event).returncode == 0

    def branch(self, name: str, files: dict[str, str], decisions: str = "None", left: str = "None", features: str = "None", job: str = "Bug: it is broken") -> Path:
        """An agent's copy, with committed work and a job card."""
        copy = self.folder / ".claude/worktrees" / name
        self.git("worktree", "add", "-q", "-b", name, str(copy))
        for path, text in {**files, f"jobs/{name}.md": CARD.format(job=job, decisions=decisions, left=left, features=features)}.items():
            (copy / path).parent.mkdir(parents=True, exist_ok=True)
            (copy / path).write_text(text)
        self.git("add", "-A", where=copy)
        self.git("commit", "-qm", "Work", where=copy)
        return copy

    def plan(self, text: str) -> str:
        """A draft that the person says go to. Returns what Claude hears."""
        (self.folder / "docs/new-plan.md").write_text(text)
        return self.hook("on_prompt", prompt="ok go").stdout

    def looks(self, branch: str, who: str, tests: dict[str, str] | None = None, **parts: str) -> tuple[str, subprocess.CompletedProcess]:
        """QA or the wanderer looks at a branch and reports. Returns its own branch, and what the hook said."""
        name = f"{who}/{branch.replace('/', '-')}"
        copy = self.folder / ".claude/worktrees" / name.replace("/", "-")
        if not copy.exists():
            self.git("worktree", "add", "-q", "-b", name, str(copy), branch)
        for path, text in (tests or {}).items():
            (copy / path).write_text(text)
        if tests:
            self.git("add", "-A", where=copy)
            self.git("commit", "-qm", "Tests", where=copy)
        told = {"Result": "Ready", "Bugs": "None", "Can wait": "None", "Tried and worked": "- Typing", "Could not test": "None", **parts}
        report = "\n".join(f"## {title.replace('_', ' ')}\n{text}" for title, text in told.items())
        return name, self.hook("at_finish", copy, agent_id=name.replace("/", "-"), agent_type=who, last_assistant_message=report)

    def script(self, name: str, *words: str) -> subprocess.CompletedProcess:
        return subprocess.run(["python3", f"checks/{name}", *words], cwd=self.folder, capture_output=True, text=True)

    def merge(self, name: str) -> subprocess.CompletedProcess:
        return self.script("merge.py", name, f"Add {name}")


@pytest.fixture(autouse=True)
def claude_plan(tmp_path_factory, monkeypatch) -> Path:
    """These tests may not depend on who runs them, or change what is noted about them."""
    file = tmp_path_factory.mktemp("plan") / "0slop.json"
    file.write_text(json.dumps({"seen": "ultra", "looked": 9e9}))
    monkeypatch.setenv("ZERO_SLOP_FILE", str(file))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return file


@pytest.fixture
def project(tmp_path: Path) -> Project:
    folder = tmp_path / "project"
    shutil.copytree(KIT / "project", folder, ignore=shutil.ignore_patterns("__pycache__", "node_modules", ".venv"))
    (folder / "tests").mkdir()
    (folder / "tests/test_old.py").write_text("def test_old() -> None:\n    assert 1 + 1 == 2\n")
    link(folder / ".venv", Path(sys.prefix))
    if WEB_TOOLS.exists():
        link(folder / "checks/web/node_modules", WEB_TOOLS)
    made = Project(folder)
    made.git("init", "-q", "-b", "main")
    (folder / ".git/info/exclude").write_text(".venv\n")
    made.git("add", "-A")
    made.git("commit", "-qm", "Start")
    return made


@pytest.fixture(autouse=True)
def their_apps(tmp_path_factory, monkeypatch) -> Path:
    """A test may never put an app in their Applications folder."""
    folder = tmp_path_factory.mktemp("Applications")
    monkeypatch.setenv("ZERO_SLOP_APPS", str(folder))
    return folder
