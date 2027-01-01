"""Someone who never programmed says one sentence, and Claude runs install_skills.py. These tests do that in a made-up home."""

import json
import os
import re
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import KIT

import computer

COMMANDS = ("0slop", "new-project", "existing-project", "update-project", "find-slop", "fix-slop", "clean-code", "pstack")


def git(where: Path, *command: str) -> str:
    return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@t", *command], cwd=where, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    return folder


@pytest.fixture
def given(tmp_path) -> Path:
    """0Slop as an unpacked download, without git. pstack is in it already, so nothing gets downloaded."""
    folder = tmp_path / "Downloads/0slop-main"
    for name in subprocess.run(["git", "ls-files"], cwd=KIT, capture_output=True, text=True, check=True).stdout.splitlines():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(KIT / name, folder / name)
    marker = folder / "project/.claude/pstack/WHOLE_VERSION"
    marker.parent.mkdir()
    marker.write_text(re.search(r'PSTACK = "(\w+)"', (KIT / "project/checks/install.py").read_text())[1])
    return folder


def install(folder: Path, **more: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(folder / "install_skills.py")], env={**os.environ, **more}, capture_output=True, text=True)


def all_work(home: Path) -> bool:
    return all((home / ".claude/skills" / name / "SKILL.md").is_file() for name in COMMANDS)


def without_git(tmp_path: Path) -> str:
    """Every program but git."""
    folder = tmp_path / "programs"
    folder.mkdir()
    for place in os.environ["PATH"].split(os.pathsep):
        for program in Path(place).iterdir() if Path(place).is_dir() else []:
            if program.name != "git" and not (folder / program.name).exists():
                (folder / program.name).symlink_to(program)
    return str(folder)


def test_a_download_becomes_a_working_0slop_and_shows_the_first_steps_once(home, given) -> None:
    said = install(given)
    assert said.returncode == 0, said.stderr
    assert all_work(home)
    assert "show the person these five steps" in said.stdout
    shutil.rmtree(given)
    # Later, from its own place, after the download is thrown away.
    again = install(home / "0slop")
    assert again.returncode == 0 and all_work(home)
    assert "five steps" not in again.stdout and "it works" in again.stdout


def test_the_five_steps_are_short() -> None:
    page = (KIT / "0slop/SKILL.md").read_text()
    steps = re.findall(r"^\d\. (.+)$", page.partition("<!-- steps -->")[2].partition("<!-- end -->")[0], re.MULTILINE)
    assert len(steps) == 5
    for step, about in zip(steps, ("Ask", "plan", "go", "changed", "undo"), strict=True):
        assert about in step
        assert len(re.findall(r"[.?!](?=\W|$)", step)) <= 2, step


def test_a_newer_download_replaces_the_old_one_and_projects_can_still_update(home, given) -> None:
    """update.py compares with the version a project came from, so that one has to stay known."""
    install(given)
    installed = home / "0slop"
    old = git(installed, "rev-parse", "HEAD")
    (installed / "my notes.txt").write_text("mine")
    (given / "GUIDE.md").write_text("Newer")
    (given / "project/checks/style.py").unlink()
    assert install(given).returncode == 0
    assert (installed / "GUIDE.md").read_text() == "Newer"
    assert not (installed / "project/checks/style.py").exists()
    assert (installed / "my notes.txt").read_text() == "mine"
    assert "style.py" in git(installed, "show", "--stat", "--format=", f"{old}..HEAD")


def test_without_git_it_installs_and_says_what_is_missing(home, given, tmp_path) -> None:
    said = install(given, PATH=without_git(tmp_path))
    assert said.returncode == 0, said.stderr
    assert all_work(home)
    assert "NOT DONE YET" in said.stdout and "git. It remembers every version" in said.stdout
    assert "five steps" not in said.stdout
    # The person said yes, and git is there now.
    after = install(home / "0slop")
    assert "NOT DONE YET" not in after.stdout and "five steps" in after.stdout
    assert git(home / "0slop", "rev-parse", "HEAD")


def test_a_clone_gets_the_newest_version(home, given, tmp_path) -> None:
    git(given, "init", "-q", "-b", "main")
    git(given, "add", "-A")
    git(given, "commit", "-qm", "One")
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(given), str(clone))
    shutil.copytree(given / "project/.claude/pstack", clone / "project/.claude/pstack")
    assert install(clone).returncode == 0
    assert git(home / "0slop", "remote", "get-url", "origin") == str(given)
    (given / "GUIDE.md").write_text("Newer")
    git(given, "commit", "-qam", "Two")
    assert "has the newest version now" in install(home / "0slop").stdout
    assert (home / "0slop/GUIDE.md").read_text() == "Newer"
    shutil.rmtree(given)
    offline = install(home / "0slop")
    assert offline.returncode == 0 and "stayed as it was" in offline.stdout
    assert all_work(home)


@pytest.mark.parametrize("linked", [True, False])
def test_an_older_g_kit_is_not_in_the_way(home, given, linked) -> None:
    old = home / "g-kit"
    install(given)
    if linked:
        old.symlink_to(home / "0slop")
    else:
        (home / "0slop").rename(old)
    skills = home / ".claude/skills"
    for name in ("new-project", "update-project"):
        (skills / name).unlink()
        (skills / name).symlink_to(old / name)
    said = install(given)
    assert said.returncode == 0, said.stderr
    assert "LEFT ALONE" not in said.stdout
    assert (skills / "new-project").resolve() == home / "0slop/new-project"
    assert ("The old copy" in said.stdout) == (not linked)
    assert (old / "GUIDE.md").exists()


def test_what_is_not_0slops_is_left_alone(home, given, tmp_path) -> None:
    skills = home / ".claude/skills"
    (skills / "new-project").mkdir(parents=True)
    (skills / "new-project/SKILL.md").write_text("mine")
    (tmp_path / "other/pstack").mkdir(parents=True)
    (skills / "pstack").symlink_to(tmp_path / "other/pstack")
    said = install(given)
    assert "LEFT ALONE: /new-project, /pstack" in said.stdout
    assert (skills / "new-project/SKILL.md").read_text() == "mine"
    assert (skills / "pstack").resolve() == tmp_path / "other/pstack"
    assert (skills / "update-project/SKILL.md").exists()


def test_another_folder_called_0slop_is_left_alone(home, given) -> None:
    (home / "0slop").mkdir()
    (home / "0slop/thesis.txt").write_text("mine")
    said = install(given)
    assert said.returncode == 1 and "NOT INSTALLED" in said.stderr
    assert [file.name for file in (home / "0slop").iterdir()] == ["thesis.txt"]
    assert not (home / ".claude").exists()


def test_where_links_do_not_work_the_commands_are_copied_and_renewed(home, given) -> None:
    """On Windows a link needs special rights, so the copy names everything by its full address."""
    install(given)
    kit = home / "0slop"
    script = runpy.run_path(str(kit / "install_skills.py"))
    script["put_commands"].__globals__["LINKS"] = False
    page = kit / "new-project/SKILL.md"
    for word in ("One", "Two"):
        page.write_text(f"{word}: ${{CLAUDE_SKILL_DIR}}/../project/checks/person.py")
        work, taken = script["put_commands"]()
        assert len(work) == len(COMMANDS) and not taken
        copied = home / ".claude/skills/new-project"
        assert not copied.is_symlink()
        kind, _, address = (copied / "SKILL.md").read_text().partition(": ")
        assert kind == word and Path(address).exists()
    assert (copied / ".0slop-version").read_text().strip() == git(kit, "rev-parse", "HEAD")


def test_installing_keeps_what_is_known_about_the_person(home, given, claude_plan) -> None:
    claude_plan.write_text(json.dumps({"name": "Maria", "said": "pro"}))
    install(given)
    assert json.loads(claude_plan.read_text()) == {"name": "Maria", "said": "pro", "shown": True}


def test_without_git_a_file_that_someone_put_in_there_is_put_aside(home, given, tmp_path) -> None:
    """A reinstall deleted it, and without git nothing could bring it back."""
    programs = without_git(tmp_path)
    install(given, PATH=programs)
    for text in ("one", "two"):
        (home / "0slop/project/my notes.txt").write_text(text)
        said = install(given, PATH=programs)
        assert said.returncode == 0 and "project/my notes.txt" in said.stdout
    assert [(home / f"0slop/{folder}/project/my notes.txt").read_text() for folder in ("put-aside", "put-aside-2")] == ["one", "two"]
    assert "put aside" not in install(given, PATH=programs).stdout


def test_a_claude_folder_that_cannot_be_used_is_said_in_one_line(home, given) -> None:
    (home / ".claude").write_text("not a folder")
    said = install(given)
    assert said.returncode == 1 and "Traceback" not in said.stderr
    assert len(said.stderr.splitlines()) == 1 and "NOT INSTALLED" in said.stderr and ".claude" in said.stderr


def test_a_name_outside_the_old_alphabet_installs(tmp_path, given, monkeypatch) -> None:
    home = tmp_path / "Łukasz"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    said = subprocess.run([sys.executable, str(given / "install_skills.py")], env={**os.environ, "PYTHONIOENCODING": "cp1252"}, capture_output=True)
    assert said.returncode == 0, said.stderr
    assert "Łukasz" in said.stdout.decode() and all_work(home)


def test_half_a_folder_is_noticed(home, given) -> None:
    shutil.rmtree(given / "project")
    assert "Parts of 0Slop are missing" in install(given).stderr


def test_there_is_one_way_to_get_python_on_windows() -> None:
    """The install steps named another one, and that brings no python3."""
    named = [name for name in ("for-claude/install.md", "install_skills.py", "new-project/setup.py", "project/checks/computer.py") if "Python.Python" in (KIT / name).read_text()]
    assert not named
    for step in ("winget install 9NQ7512CXL7T -e --accept-package-agreements --disable-interactivity", "pymanager install --configure -y", "pymanager install 3.14"):
        assert step in (KIT / "for-claude/install.md").read_text() and step in computer.NO_PYTHON3


def test_after_winget_the_app_has_to_open_again(given, monkeypatch) -> None:
    script = runpy.run_path(str(given / "install_skills.py"))
    monkeypatch.setattr(script["os"], "name", "nt")
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(script["missing"].__globals__, "has_git", lambda: False)
    needs = script["missing"]()
    monkeypatch.undo()
    assert "winget install --id Git.Git" in needs[0] and "close the Claude app and open it again" in needs[0]


def test_claude_finds_the_install_steps_that_the_person_does_not_see() -> None:
    page = (KIT / "README.md").read_text()
    assert "for-claude/install.md" in page and "`for-claude/`" in page
    assert "xcode-select" not in page and "git clone" not in page
