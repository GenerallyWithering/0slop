import importlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KIT / "new-project"), str(KIT / "update-project")]
import setup  # noqa: E402

ANSWERS = {
    "name": "Trip Planner",
    "kind": "mac",
    "who": "ANSWER-who",
    "purpose": "ANSWER-purpose",
    "never": ["ANSWER-never"],
    "data": "ANSWER-data",
    "done": "ANSWER-done",
    "features": [{"name": "ANSWER-feature", "week": "1 to 2", "lines": ["ANSWER-line"]}],
    "open": ["ANSWER-open"],
    "later": ["ANSWER-later"],
    "decisions": ["ANSWER-decision"],
    "look": ["ANSWER-look"],
}
PLACES = {
    "docs/app.md": ["who", "purpose", "never", "data", "done"],
    "docs/new-plan.md": ["feature", "line", "open"],
    "docs/next.md": ["later"],
    "docs/choices.md": ["decision"],
    "docs/design.md": ["look"],
}


def git(folder: Path, *command: str) -> str:
    return subprocess.run(["git", *command], cwd=folder, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def github(tmp_path: Path, monkeypatch) -> Path:
    """A pretend gh that makes a repo on this disk and writes down what it was asked."""
    tools, repo = tmp_path / "tools", tmp_path / "github.git"
    tools.mkdir()
    (tools / "gh").write_text(
        f"""#!/bin/sh
[ "$1" = auth ] && exit 0
echo "$@" > {tmp_path}/asked
git init -q --bare -b main {repo} && git remote add origin {repo} && git push -q -u origin main && echo made
"""
    )
    (tools / "gh").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}:{os.environ['PATH']}")
    return repo


def test_the_node_on_this_computer_is_found(github) -> None:
    assert not [tool for tool in setup.missing_tools("web") if tool.startswith("Node")]


def test_an_old_node_is_noticed(github, tmp_path) -> None:
    node = tmp_path / "tools/node"
    node.write_text(f"#!/bin/sh\nexec {shutil.which('node')} -e \"Object.defineProperty(process.versions, 'node', {{value: '18.1.0'}}); $2\"\n")
    node.chmod(0o755)
    assert [tool for tool in setup.missing_tools("web") if tool.startswith("Node")]


def test_on_windows_it_names_what_windows_can_install(monkeypatch) -> None:
    monkeypatch.setattr(setup.computer, "WINDOWS", True)
    monkeypatch.setattr(setup, "works", lambda *command: False)
    monkeypatch.setattr(setup.shutil, "which", lambda name: None)
    missing = "\n".join(setup.missing_tools("web"))
    assert "winget install Git.Git" in missing and "OpenJS.NodeJS.LTS" in missing and "python3 doesn't work" in missing
    assert "brew" not in missing and "xcode" not in missing


@pytest.mark.parametrize("kind", ["mac", "web"])
def test_a_new_project_works_and_every_answer_is_in_one_place(kind, tmp_path, github) -> None:
    folder = tmp_path / "Trip Planner"
    said = setup.set_up(folder, {**ANSWERS, "kind": kind})
    assert "is on GitHub as a private repo" in said
    assert "repo create trip-planner --private" in (tmp_path / "asked").read_text()
    assert set(git(github, "branch", "--format=%(refname:short)").split()) == {"main"}
    assert git(folder, "status", "--porcelain") == "?? docs/new-plan.md"
    assert "is complete" in subprocess.run([sys.executable, "checks/plan.py", "--check"], cwd=folder, capture_output=True, text=True).stdout

    checks = subprocess.run([folder / ".venv/bin/python", "checks/go.py"], cwd=folder, capture_output=True, text=True).stdout
    assert "Everything passes." in checks and "Only warnings" not in checks, checks

    for page, answers in PLACES.items():
        for answer in answers:
            holding = git(folder, "grep", "--untracked", "-l", "-w", f"ANSWER-{answer}").splitlines()
            assert holding == [page], answer
    assert not [name for name in git(folder, "ls-files", "src", "tests").splitlines() if "APP" in name.split("/")]
    search = ["git", "grep", "-lwE", "APP|APP_NAME", "--", "src", "tests", "index.html"]
    assert subprocess.run(search, cwd=folder, capture_output=True).stdout == b""


def test_a_setup_that_fails_leaves_the_folder_as_it_was(tmp_path, monkeypatch) -> None:
    (tmp_path / ".DS_Store").write_text("")

    def fail(folder: Path) -> None:
        raise setup.Stopped("no")

    monkeypatch.setattr(setup, "put_kit", lambda folder: (folder / "half").mkdir() or fail(folder))
    with pytest.raises(setup.Stopped):
        setup.set_up(tmp_path, ANSWERS)
    assert [item.name for item in tmp_path.iterdir()] == [".DS_Store"]


def test_a_folder_with_something_in_it_is_left_alone(tmp_path) -> None:
    (tmp_path / "notes.txt").write_text("mine")
    with pytest.raises(setup.Stopped, match="notes.txt"):
        setup.set_up(tmp_path, ANSWERS)
    assert [item.name for item in tmp_path.iterdir()] == ["notes.txt"]


@pytest.mark.parametrize(
    ("change", "words"),
    [
        ({"never": None}, "never is missing"),
        ({"name": "My <app>"}, "name may only"),
        ({"kind": "ios"}, "kind is mac or web"),
        ({"features": []}, "at least one"),
        ({"features": [{**ANSWERS["features"][0], "week": "a bit"}]}, "week is a guess"),
        ({"decisions": ["x" * 201]}, "not one short line"),
        ({"features": [{"name": "x", "week": "1"}]}, "a feature has no lines"),
        ({"colour": "blue"}, "colour is not a known answer"),
    ],
)
def test_answers_that_cannot_be_used_are_named(change, words) -> None:
    assert words in "\n".join(setup.wrong_with({**ANSWERS, **change}))


@pytest.mark.parametrize(
    ("name", "package"),
    [("Trip Planner", "trip_planner"), ("Calendar", "calendar_app"), ("Class", "class_app"), ("A - B 2", "a_b_2")],
)
def test_the_code_folder_never_has_a_name_python_uses(name, package) -> None:
    assert setup.package_name(name) == package


def test_the_example_in_the_skill_can_be_used() -> None:
    example = (KIT / "new-project/SKILL.md").read_text().split("```json\n")[1].split("```")[0]
    assert setup.wrong_with({**json.loads(example), "kind": "mac"}) == []


def test_the_skills_work_from_every_folder(tmp_path) -> None:
    install = [sys.executable, str(KIT / "install_skills.py")]
    for _ in range(2):
        subprocess.run(install, env={**os.environ, "HOME": str(tmp_path)}, check=True)
    for name in ("0slop", "new-project", "update-project"):
        assert (tmp_path / ".claude/skills" / name / "SKILL.md").exists()
    # The new-project skill reads this through the link.
    subprocess.run(["cat", str(tmp_path / ".claude/skills/new-project") + "/../project/docs/ui-rules.md"], check=True)


def test_every_file_that_the_instructions_name_is_there() -> None:
    made_by_setup = {"docs/app.md", "docs/design.md", "docs/new-plan.md"}
    for page in [*(KIT / "project").glob("*.md"), *(KIT / "project/docs").glob("*.md"), *(KIT / "project/.claude").rglob("*.md")]:
        named = set(re.findall(r"(?<![\w/])(?:docs|checks)/[\w/-]+\.(?:md|py|toml)\b", page.read_text()))
        missing = [name for name in named - made_by_setup if not (KIT / "project" / name).exists()]
        assert not missing, f"{page.name} names {missing}"


USED = """
arena blast-radius correct create-verification-skill figure-it-out how interrogate
maintain-verification-skill principle-attack-the-premise principle-fix-root-causes
principle-foundational-thinking principle-laziness-protocol principle-prove-it-works principle-test-behavior-not-implementation
reframe sharpen tdd typescript-best-practices unslop why
""".split()


def test_every_skill_that_the_instructions_use_is_in_pstack(tmp_path, monkeypatch) -> None:
    monkeypatch.syspath_prepend(str(KIT / "project/checks"))
    install = importlib.import_module("install")
    monkeypatch.setattr(install, "ROOT", tmp_path)
    install.install_pstack()
    pstack = tmp_path / ".claude/pstack"
    pages = [KIT / "new-project/SKILL.md", *(KIT / "project/.claude/agents").glob("*.md"), *(KIT / "project/.claude/skills").glob("*/SKILL.md")]
    said = "\n".join(page.read_text() for page in pages)
    for name in USED:
        assert f"`{name}`" in said or f"/{name}/SKILL.md`" in said, f"{name} isn't used"
        assert (pstack / "skills" / name / "SKILL.md").exists()
    assert "\n## Principles\n" in (pstack / "skills/poteto-mode/SKILL.md").read_text()
    assert (pstack / "docs/harness/claude-code.md").exists()


def test_pstack_works_in_every_folder(tmp_path) -> None:
    subprocess.run([sys.executable, str(KIT / "install_skills.py")], env={**os.environ, "HOME": str(tmp_path)}, check=True)
    skill = tmp_path / ".claude/skills/pstack"
    first_step = re.search(r"Run `(cd .*?)`", (skill / "SKILL.md").read_text())[1]
    for shell in filter(shutil.which, ("sh", "bash", "zsh")):
        ran = subprocess.run([shell, "-c", first_step], env={**os.environ, "CLAUDE_SKILL_DIR": str(skill)}, capture_output=True, text=True)
        assert ran.stdout.strip() == str(tmp_path / "0slop/project/.claude/pstack"), ran.stderr
    assert "disable-model-invocation: true" in (skill / "SKILL.md").read_text()
    pstack = f"{skill}/../../pstack"   # The skill goes through the link the same way.
    playbooks = [f"skills/poteto-mode/playbooks/{name}.md" for name in ("feature", "bug-fix", "refactoring", "perf-issue")]
    files = [*playbooks, "agents/comment-sicko.md", "docs/guide/01-setup.md"]
    subprocess.run(["cat", *(f"{pstack}/{name}" for name in files)], check=True, stdout=subprocess.DEVNULL)


def test_pstack_picks_the_models() -> None:
    assert not (KIT / "project/.claude/rules").exists()   # A file here would win over the one that setup-pstack writes.
    for page in (KIT / "project/.claude/agents").glob("*.md"):
        assert "\nmodel:" not in page.read_text().split("---")[1]
