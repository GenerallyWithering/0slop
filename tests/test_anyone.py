"""0Slop for anyone: how installing, the person's name, several builders, undo and Windows work together."""

import json
import runpy
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import PureWindowsPath

import pytest
from conftest import KIT
from test_existing import GOOD as AVERAGE
from test_existing import QA, added, hook, job, look, old, proven, run
from test_install_skills import all_work, git, given, home, install

sys.path.insert(0, str(KIT / "project/checks"))
import computer
import go
import subscription

__all__ = ["added", "given", "home", "old", "proven"]
GOOD = "def add(a: int, b: int) -> int:\n    return a + b\n"
PLAN = "# Trips\n\n## 1. {name}\nAbout 1% of a week.\n\n{lines}\n"
TRIP, MAP = (PLAN.format(name=name, lines=f"- [ ] {line}") for name, line in (("Trip list", "You can add a trip"), ("Map", "You can see a map")))
# Another script starts when this merge tested its result, just before it goes on main. It may wait for this merge, but nothing may get lost.
MEANWHILE = """
import subprocess, sys
sys.path.insert(0, "checks")
import merge
looks, others = merge.new_looks, []
def and_something_else(*given):
    others.append(subprocess.Popen([sys.executable, *{words!r}], stdout=subprocess.DEVNULL))
    try:
        others[0].wait(20)
    except subprocess.TimeoutExpired:
        print("The other one waits.")
    return looks(*given)
merge.new_looks = and_something_else
try:
    print(merge.merge("a", "Add a"))
except merge.Refused as reason:
    print("NOT DONE.", reason)
print("other:", others[0].wait())
"""


def merge_a_while(project, *words: str) -> str:
    ran = subprocess.run([sys.executable, "-c", MEANWHILE.format(words=words)], cwd=project.folder, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert "other: 0" in ran.stdout, ran.stdout
    return ran.stdout


# ---------- several builders


def test_two_parts_that_merge_at_the_same_time_are_both_in_the_app(project) -> None:
    """Five parts come from QA one by one, and each merge takes minutes. The second one took the first one out again."""
    for name in ("a", "b"):
        project.branch(name, {f"{name}.py": GOOD})
        assert project.looks(name, "qa")[1].returncode == 0
    said = merge_a_while(project, "checks/merge.py", "b", "Add b")
    assert (project.folder / "b.py").exists(), said


def test_an_idea_noted_during_a_merge_stays_on_the_list(project) -> None:
    project.branch("a", {"a.py": GOOD})
    assert project.looks("a", "qa")[1].returncode == 0
    said = merge_a_while(project, "checks/plan.py", "--next", "A dark icon")
    assert "A dark icon" in (project.folder / "docs/next.md").read_text(), said



def test_an_idea_noted_during_a_merge_stays_in_an_older_project_too(proven) -> None:
    copy = job(proven, "average", AVERAGE)
    assert look(proven, copy, "qa", QA).returncode == 0
    hook(proven, "on_prompt", prompt="merge it")
    script = MEANWHILE.replace('"checks"', '".0slop/checks"').replace('"a", "Add a"', '"job/average", "Average"').format(words=(".0slop/checks/plan.py", "--next", "A dark icon"))
    # Nothing makes pictures in an older project, but this step is still there.
    said = run(proven, sys.executable, "-c", script)
    assert "Merged" in said.stdout and "other: 0" in said.stdout, said.stdout + said.stderr
    assert "A dark icon" in (proven / ".0slop/docs/next.md").read_text()


@pytest.mark.parametrize("text, lands", [("assert True", True), ("assert not Path('a.py').exists()", False)])
def test_a_commit_that_comes_in_during_a_merge_is_tested_with_it(project, text, lands) -> None:
    """Both were fine alone. Only together one of them breaks, and nobody had tested that."""
    project.branch("a", {"a.py": GOOD})
    assert project.looks("a", "qa")[1].returncode == 0
    test = f"from pathlib import Path\n\n\ndef test_by_hand() -> None:\n    assert Path('tests').exists()\n    {text}\n"
    by_hand = f"import subprocess; from pathlib import Path; f = Path('tests/test_by_hand.py'); new = not f.exists(); f.write_text({test!r}); new and [subprocess.run(['git', *c], check=True) for c in (['add', 'tests'], ['commit', '-qm', 'By hand'])]"
    said = merge_a_while(project, "-c", by_hand)
    assert "builds and tests again" in said
    assert (project.folder / "tests/test_by_hand.py").exists()
    assert (project.folder / "a.py").exists() is lands, said
    assert ("test_by_hand" in said and "NOT DONE" in said) is not lands, said


def test_a_second_merge_says_that_it_waits_and_a_crashed_one_holds_nobody_up(project) -> None:
    project.branch("a", {"a.py": GOOD})
    assert project.looks("a", "qa")[1].returncode == 0
    holds = "import sys, time; sys.path.insert(0, 'checks'); import go; from pathlib import Path\nwith go.alone(Path('.'), go.MERGING): print('busy', flush=True); time.sleep(600)"
    first = subprocess.Popen([sys.executable, "-c", holds], cwd=project.folder, stdout=subprocess.PIPE, text=True)
    assert first.stdout.readline() == "busy\n"
    second = subprocess.Popen([sys.executable, "checks/merge.py", "a", "Add a"], cwd=project.folder, stdout=subprocess.PIPE, text=True)
    assert "This one waits" in second.stdout.readline()
    first.kill()
    first.wait()
    assert "Merged a" in second.communicate(timeout=240)[0]


def test_a_note_about_what_passed_that_is_cut_off_only_means_testing_again(project) -> None:
    note = project.folder / ".git/0slop/passed.json"
    note.parent.mkdir(exist_ok=True)
    note.write_text('{"abc": {"every": tr')
    project.branch("a", {"a.py": GOOD})
    said = project.looks("a", "qa")[1]
    assert said.returncode == 0, said.stderr
    assert json.loads(note.read_text())


def test_a_note_is_never_there_for_half(tmp_path) -> None:
    file, texts = tmp_path / "passed.json", [json.dumps([letter] * 300_000) for letter in "ab"]
    go.write_whole(file, texts[0])
    with ThreadPoolExecutor(1) as pool:
        writing = pool.submit(lambda: [go.write_whole(file, text) for text in texts * 30])
        while not writing.done():
            assert file.read_text() in texts
    writing.result()
    assert [one.name for one in tmp_path.iterdir()] == ["passed.json"]


def test_two_chats_that_note_something_at_once_both_count(claude_plan) -> None:
    claude_plan.write_text("{}")
    script = "import sys, json; sys.path.insert(0, sys.argv[1]); import subscription\nfor n in range(30): subscription.keep({sys.argv[2] + str(n): n, 'together': {sys.argv[2]: n}})"
    both = [subprocess.Popen([sys.executable, "-c", script, str(KIT / "project/checks"), name]) for name in ("pro", "max")]
    assert [one.wait() for one in both] == [0, 0]
    noted = json.loads(claude_plan.read_text())
    assert noted["together"] == {"pro": 29, "max": 29}
    assert len(noted) == 61


def test_only_five_start_when_eight_start_at_once(project, claude_plan) -> None:
    claude_plan.write_text(json.dumps({"seen": "max", "looked": 9e9}))

    def start(files: str) -> int:
        return project.hook("on_agent", tool_input={"subagent_type": "dev", "prompt": f"Bug: x\nPart 1 of 2: {files}\nDo it"}).returncode

    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(start, [f"src/{number}.py" for number in range(8)]))
        assert codes.count(0) == 5
        (project.folder / ".git/0slop/working.json").unlink()
        assert list(pool.map(start, ["src/one.py", "src/", "./src/one.py", "src/*.py"])).count(0) == 1


def test_testers_who_finish_together_all_count(project) -> None:
    names = ("one", "two", "three")
    for name in names:
        project.branch(name, {f"{name}.py": GOOD})
    with ThreadPoolExecutor(3) as pool:
        said = [answer for _, answer in pool.map(lambda name: project.looks(name, "qa"), names)]
    assert [one.returncode for one in said] == [0, 0, 0], [one.stderr for one in said]
    for name in names:
        assert "Merged" in project.merge(name).stdout
    assert all((project.folder / f"{name}.py").exists() for name in names)


def test_a_later_part_that_breaks_a_proven_line_stays_out(project) -> None:
    project.plan(PLAN.format(name="Trip list", lines="- [ ] one\n- [ ] two\n- [ ] three"))
    reads = "from pathlib import Path\n\n\ndef test_{name}() -> None:\n    assert Path('one.txt').exists() is {there}\n"
    for name, there, files in (("one", True, {"one.txt": "1\n"}), ("two", False, {"two.txt": "2\n"})):
        project.branch(name, {**files, f"tests/test_{name}.py": reads.format(name=name, there=there)}, job="Feature: Trip list")
        lines = "\n".join(f"- [x] {line} Test: tests/test_{name}.py::test_{name}" if line == name else f"- [ ] {line}" for line in ("one", "two", "three"))
        said = project.looks(name, "qa", Plan=lines)[1]
        assert said.returncode == 0, said.stderr
    assert "- one" in project.merge("one").stdout
    said = project.merge("two").stdout
    assert "NOT DONE" in said and "test_two" in said
    assert not (project.folder / "two.txt").exists()


@pytest.mark.parametrize("name", ["src\\app\\list.py", "C:\\Users\\Ann\\trips\\src\\app\\list.py", "C:/Users/Ann/trips/src/app/list.py"])
def test_two_builders_on_windows_never_have_the_same_file(monkeypatch, name) -> None:
    monkeypatch.setattr(computer, "WINDOWS", True)
    main = PureWindowsPath("C:/Users/Ann/trips")
    one, two = (subscription.files_in(main, f"Part 1 of 2: {file}") for file in ("src/app/list.py", name))
    assert any(subscription.same(mine, other) for mine in one for other in two), two


# ---------- undo


def test_undo_still_works_after_a_go_to_the_next_plan(project) -> None:
    project.plan(TRIP)
    test = "def test_trip() -> None:\n    assert 1 + 1 == 2\n"
    project.branch("trips", {"trips.py": GOOD, "tests/test_trips.py": test}, job="Feature: Trip list")
    assert project.looks("trips", "qa", Plan="- [x] You can add a trip Test: tests/test_trips.py::test_trip")[1].returncode == 0
    assert project.looks("trips", "wander")[1].returncode == 0
    assert "Trip list is finished" in project.merge("trips").stdout
    assert "This is the plan now" in project.plan(MAP)
    project.says("undo that")
    said = project.script("merge.py", "--undo")
    assert said.returncode == 0, said.stdout + said.stderr
    assert not (project.folder / "trips.py").exists()
    assert "You can see a map" in (project.folder / "docs/plan.md").read_text()


def test_undo_in_an_older_project_keeps_the_plan_he_said_go_to(proven) -> None:
    plan = proven / ".0slop/docs/plan.md"
    copy = job(proven, "average", AVERAGE)
    assert look(proven, copy, "qa", QA).returncode == 0
    hook(proven, "on_prompt", prompt="merge it")
    said = run(proven, "python3", ".0slop/checks/merge.py", "job/average", "Average")
    assert "Merged" in said.stdout, said.stdout + said.stderr
    (proven / ".0slop/docs/new-plan.md").write_text(MAP)
    hook(proven, "on_prompt", prompt="go")
    assert "You can see a map" in plan.read_text()
    hook(proven, "on_prompt", prompt="undo that")
    said = run(proven, "python3", ".0slop/checks/merge.py", "--undo")
    assert "is out again" in said.stdout, said.stdout + said.stderr
    assert "You can see a map" in plan.read_text()



def test_undo_opens_a_line_again_that_the_next_plan_still_has(project) -> None:
    project.plan(TRIP)
    test = "def test_trip() -> None:\n    assert 1 + 1 == 2\n"
    project.branch("trips", {"trips.py": GOOD, "tests/test_trips.py": test}, job="Feature: Trip list")
    assert project.looks("trips", "qa", Plan="- [x] You can add a trip Test: tests/test_trips.py::test_trip")[1].returncode == 0
    assert project.looks("trips", "wander")[1].returncode == 0
    assert project.merge("trips").returncode == 0
    both = "# Trips and more\n\n## 1. Map\nAbout 2% of a week.\n\n- [ ] You can see a map\n\n## 2. Trip list\nAbout 3% of a week.\n\n- [x] You can add a trip\n- [ ] You can sort trips\n"
    assert "This is the plan now" in project.plan(both)
    project.says("undo that")
    said = project.script("merge.py", "--undo")
    assert said.returncode == 0, said.stdout + said.stderr
    assert (project.folder / "docs/plan.md").read_text() == both.replace("[x]", "[ ]")


def test_undo_says_which_parts_of_a_feature_stay(project) -> None:
    """After a feature in five parts, "undo that" took out one, and the person heard that it was gone."""
    project.plan(PLAN.format(name="Trip list", lines="- [ ] one\n- [ ] two"))
    for name in ("one", "two"):
        project.branch(name, {f"{name}.py": GOOD, f"tests/test_{name}.py": f"def test_{name}() -> None:\n    assert 1 + 1 == 2\n"}, job="Feature: Trip list")
        lines = "\n".join(f"- [x] {line} Test: tests/test_{name}.py::test_{name}" if line == name else f"- [ ] {line}" for line in ("one", "two"))
        assert project.looks(name, "qa", Plan=lines)[1].returncode == 0
    project.says("merge them both")
    assert "NOT DONE" not in project.merge("one").stdout
    said = project.merge("two").stdout
    assert 'came in 2 parts, and "undo that" only takes out the last one: "Add two"' in said, said
    told = project.hook("on_prompt", prompt="undo that").stdout
    stays = 'That is only the last part of Trip list. These parts of it stay: "Add one".'
    assert '"Add two", from today' in told and stays in told
    assert stays in project.script("merge.py", "--undo").stdout
    assert (project.folder / "one.py").exists() and not (project.folder / "two.py").exists()
    assert "only the last part" not in project.hook("on_prompt", prompt="undo that").stdout


@pytest.mark.parametrize("asks", ["Can I undo that later?", "Could I still undo that tomorrow?", "Will undo that delete my trips?"])
def test_a_question_that_starts_with_can_undoes_nothing(project, asks) -> None:
    project.branch("a", {"a.py": GOOD})
    project.says("merge it")
    assert project.merge("a").returncode == 0
    project.says(asks)
    project.script("merge.py", "--undo")
    assert (project.folder / "a.py").exists()


# ---------- the first time


@pytest.mark.parametrize("skill", ["new-project", "existing-project"])
def test_both_ways_to_start_know_what_the_person_is_called(skill) -> None:
    """Only person.py says who the person is, and asks for the name."""
    assert "checks/person.py" in (KIT / skill / "SKILL.md").read_text()


def test_installing_twice_from_a_folder_with_spaces(home, given, tmp_path) -> None:
    there = tmp_path / "My Files & Things (1)"
    given.rename(there)
    assert install(there).returncode == 0 and install(there).returncode == 0
    assert all_work(home)


def test_installing_over_a_clone_that_the_person_changed_keeps_the_change(home, given, tmp_path) -> None:
    git(given, "init", "-q", "-b", "main")
    git(given, "add", "-A")
    git(given, "commit", "-qm", "One")
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(given), str(clone))
    shutil.copytree(given / "project/.claude/pstack", clone / "project/.claude/pstack")
    assert install(clone).returncode == 0
    (home / "0slop/GUIDE.md").write_text("Mine")
    (given / "GUIDE.md").write_text("Newer")
    git(given, "commit", "-qam", "Two")
    said = install(home / "0slop")
    assert "stayed as it was" in said.stdout
    assert (home / "0slop/GUIDE.md").read_text() == "Mine" and all_work(home)


# ---------- installing on Windows


def test_installing_on_windows_notices_that_python3_does_not_work(given, home, monkeypatch) -> None:
    """The Python that the README installs brings python and py, but no python3. Every command and hook of 0Slop starts with python3."""
    script = runpy.run_path(str(given / "install_skills.py"))
    monkeypatch.setattr(script["os"], "name", "nt")
    monkeypatch.setitem(script["missing"].__globals__, "has_git", lambda: True)
    monkeypatch.setattr(shutil, "which", lambda name, **_: None if name == "python3" else f"C:/{name}.exe")
    monkeypatch.setattr(computer, "WINDOWS", True)
    needs = script["missing"]()
    monkeypatch.undo()
    assert any("python3" in one for one in needs), needs


def test_an_install_that_was_cut_off_does_not_stop_the_next_one_on_windows(home, given, monkeypatch) -> None:
    """Windows refuses to delete a file that can only be read, and git makes its own files like that."""
    git(given, "init", "-q", "-b", "main")
    git(given, "add", "-A")
    git(given, "commit", "-qm", "One")
    git(given, "clone", "-q", str(given), str(home / ".0slop-new"))
    script = runpy.run_path(str(given / "install_skills.py"))
    delete = shutil.os.unlink

    def like_windows(path, **more) -> None:
        there = more.get("dir_fd")
        if not shutil.os.stat(path, dir_fd=there, follow_symlinks=False).st_mode & 0o200:
            raise PermissionError(13, "Access is denied", str(path))
        delete(path, **more)

    monkeypatch.setattr(shutil.os, "unlink", like_windows)
    said = script["put_new"]()
    monkeypatch.undo()
    assert "0Slop is in" in said
