"""0Slop in somebody else's project: a real failure is never called fine, and a good change can always get in."""

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from test_existing import ANSWERS, KIT, QA, STYLE, add, added, git, job, look, old, proven, run, write  # noqa: F401

sys.path.insert(0, str(KIT / "project/checks"))
import printed  # noqa: E402
import running  # noqa: E402

LONGEST = 200


def answers(folder: Path, **change) -> None:
    file = folder / ".0slop/project.json"
    file.write_text(json.dumps({**json.loads(file.read_text()), **change}))


def prove(folder: Path) -> list[str]:
    ran = run(folder, "python3", ".0slop/checks/theirs.py", "--prove")
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return json.loads((folder / ".0slop/known.json").read_text())["tests"]


def commit(folder: Path, files: dict[str, str]) -> None:
    write(folder, files)
    git(folder, "add", "-A")
    git(folder, "commit", "-qm", "More")


def test_one_test_file_that_never_loaded_does_not_hide_every_other_test(added) -> None:  # noqa: F811
    commit(added, {"tests/test_gone.py": "import package_that_is_gone\n\n\ndef test_gone():\n    assert package_that_is_gone\n"})
    prove(added)
    copy = job(added, "one", {"app/trips.py": "def total(prices):\n    return 7\n"})
    said = look(added, copy, "dev", "")
    assert said.returncode == 2, "total() is broken, and tests/test_trips.py would show it"


def test_two_tests_with_the_same_name_are_two_tests(added) -> None:  # noqa: F811
    if not shutil.which("node"):
        pytest.skip("needs Node")
    page = 'import assert from "node:assert";\nimport { test } from "node:test";\nimport { more } from "./FILE.js";\n\ntest("works", () => {\n  assert.equal(more(1), WANTED);\n});\n'
    code = "export function more(number) {\n  return number + 1;\n}\n"
    commit(added, {
        "package.json": '{"type": "module"}\n', "web/a.js": code, "web/b.js": code,
        "web/a.test.js": page.replace("FILE", "a").replace("WANTED", "3"), "web/b.test.js": page.replace("FILE", "b").replace("WANTED", "2"),
    })
    answers(added, tests={"where": ["*.test.js"], "all": "node --test", "some": ""})
    prove(added)
    copy = job(added, "one", {"web/b.js": code.replace("+ 1", "* 100")})
    said = look(added, copy, "dev", "")
    assert said.returncode == 2, "web/b.test.js passed before and fails now"


def test_the_tests_of_0slop_itself_are_not_tests_of_the_project(added) -> None:  # noqa: F811
    """Vitest goes through every folder except node_modules and .git, also when it is a link. This walks the same way.

    It also reads the code, because --prove breaks a file on purpose, and tests that don't notice that prove nothing."""
    write(added, {".0slop/.claude/pstack/skills/x/x.test.ts": "x\n"})
    walk = (
        "import os,sys; compile(open('app/trips.py').read(), 'trips', 'exec'); found=[os.path.join(at,n) for at,folders,names in os.walk('.',followlinks=True)"
        " if not {'node_modules','.git'} & set(at.split(os.sep)) for n in names if n.endswith('.test.ts')];"
        " [print(' FAIL ',n) for n in found]; sys.exit(bool(found))"
    )
    answers(added, tests={"where": ["tests/"], "all": f'"{sys.executable}" -c "{walk}"', "some": ""})
    assert prove(added) == []


def test_two_agents_at_once_do_not_test_each_others_copy(added) -> None:  # noqa: F811
    """A project whose tests start a site on a fixed port, and use the one that runs already, like Playwright's reuseExistingServer."""
    site = (
        "import os,pathlib,sys,time; port=pathlib.Path(sys.argv[1]); mine=not port.exists();"
        " mine and port.write_text(os.getcwd()); time.sleep(3);"
        " text=(pathlib.Path(port.read_text())/'app/trips.py').read_text(); time.sleep(3*mine); mine and port.unlink();"
        " bad='return 7' in text; bad and print('FAILED tests/test_trips.py::test_total'); sys.exit(bad)"
    )
    answers(added, tests={"where": ["tests/"], "all": f'"{sys.executable}" -c "{site}" "{added.parent / "port"}"', "some": ""})
    copies = [job(added, "good", {"app/trips.py": "def total(prices):\n    return sum(list(prices))\n"}), job(added, "bad", {"app/trips.py": "def total(prices):\n    return 7\n"})]
    # Without a list of old failures, because nothing here failed before.
    (added / ".0slop/known.json").write_text('{"tests": [], "checks": {}, "seconds": 0, "names": 2}')
    with ThreadPoolExecutor() as both:
        said = list(both.map(lambda copy: look(added, copy, "dev", ""), copies))
    assert [one.returncode for one in said] == [0, 2], [one.stderr for one in said]


def test_a_test_that_never_ends_is_stopped_and_named(added) -> None:  # noqa: F811
    """The tests of this project take a second. How long is too long is for the one who fixes this: LONGEST may go up."""
    prove(added)
    copy = job(added, "one", {"tests/test_wait.py": "import threading\n\n\ndef test_wait():\n    threading.Event().wait()\n"})
    ran = subprocess.Popen(["python3", str(added / ".0slop/checks/go.py")], cwd=copy, stdout=subprocess.PIPE, text=True, start_new_session=True)
    try:
        said = ran.communicate(timeout=LONGEST)[0]
    except subprocess.TimeoutExpired:
        os.killpg(ran.pid, signal.SIGKILL)
        pytest.fail("It waits forever and says nothing")
    assert ran.returncode == 1
    assert "SOMETHING FAILS" in said


def test_a_project_of_one_file_can_get_a_change(tmp_path, monkeypatch) -> None:
    folder = (tmp_path / "tool").resolve()
    commit_first = {"tool.py": 'print("hi")\n'}
    write(folder, commit_first)
    git(folder, "init", "-q", "-b", "daily")
    git(folder, "add", "-A")
    git(folder, "commit", "-qm", "Start")
    monkeypatch.setattr(add, "install", lambda where: (where / ".0slop/.venv").symlink_to(Path(sys.prefix)))
    add.add(folder, {**ANSWERS, "release": "", "guarded": [], "start": "", "tests": {}})
    prove(folder)
    copy = job(folder, "one", {"tool.py": 'print("hello")\n'})
    assert look(folder, copy, "dev", "").returncode == 0
    assert look(folder, copy, "qa", QA).returncode == 0
    said = look(folder, copy, "style", STYLE.replace("`app/trips.py`: names\n- `app/days.py`: size", "`tool.py`: everything, it is the only file"))
    assert said.returncode == 0, said.stderr


# ---------- what the ones above don't show


def checked(folder: Path) -> str:
    """What the tests of this copy say, through go.py."""
    main = Path(git(folder, "rev-parse", "--path-format=absolute", "--git-common-dir")).parent
    return run(folder, "python3", str(main / ".0slop/checks/go.py"), "--test").stdout


@pytest.mark.parametrize("line", [
    "!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!",
    "!!!!!!!!!!!!!!!! stopping after 1 failures !!!!!!!!!!!!!!!!",
    "error: could not compile `trips` (lib test) due to 1 previous error",
    "  process didn't exit successfully: `/x/target/debug/deps/trips-1a` (signal: 6, SIGABRT: process abort signal)",
    "0 examples, 0 failures, 1 error occurred outside of examples",
    "[ERROR] COMPILATION ERROR : ",
    "Bail out! no database",
])
def test_a_run_that_stopped_early_is_never_only_old_failures(line) -> None:
    assert printed.stopped(f"FAILED tests/a.py::test_old - x\n{line}\n", 1)
    assert not printed.stopped(f"{line}\n", 0)


def test_failures_and_ends_that_every_tool_has_are_not_a_stop() -> None:
    for file in (KIT / "tests/failed_tests").iterdir():
        assert printed.stopped(file.read_text(), 1) == "", file


def test_an_old_list_without_numbers_still_counts(proven) -> None:  # noqa: F811
    """After an update, nobody may hear that a test from before is new, only because its name got a file."""
    known = proven / ".0slop/known.json"
    known.write_text(json.dumps({"tests": ["adds one", "tests/a.py::test_b"], "checks": {}, "seconds": 1, "names": 2}))
    ask = (
        "import sys; sys.path.insert(0, '.0slop/checks'); import theirs; from collections import Counter;"
        "print(theirs.new_failures(Counter({'adds one, in a.test.js': 2, 'tests/a.py::test_b': 1, 'adds two, in a.test.js': 1})))"
    )
    assert run(proven, "python3", "-c", ask).stdout == "['adds two, in a.test.js']\n"


def test_one_more_failure_with_a_known_name_is_new(added) -> None:  # noqa: F811
    """These tools never say the file."""
    show = "import sys,pathlib; n=int(pathlib.Path('app/count.txt').read_text()); print('  Failed Trips.Adds [1 ms]\\n'*n); sys.exit(1)"
    commit(added, {"app/count.txt": "1"})
    answers(added, tests={"where": ["tests/"], "all": f'"{sys.executable}" -c "{show}"', "some": ""})
    (added / ".0slop/known.json").write_text('{"tests": ["Trips.Adds"], "times": {"Trips.Adds": 1}, "checks": {}, "seconds": 0, "names": 3}')
    assert "SOMETHING FAILS" not in checked(job(added, "same", {"app/x.txt": "x"}))
    assert "Trips.Adds (fails 2 times now, and 1 before)" in checked(job(added, "more", {"app/count.txt": "2"}))


@pytest.mark.skipif(not shutil.which("go"), reason="needs Go")
@pytest.mark.parametrize("ends", ['log.Fatal("no")', 'panic("no")'])
def test_a_go_test_that_ends_the_program_is_not_an_old_failure(added, ends) -> None:  # noqa: F811
    page = 'package t\n\nimport (\n\t"log"\n\t"testing"\n)\n\nfunc TestOld(t *testing.T) { t.Fatal(log.Flags()) }\n\nfunc TestSum(t *testing.T) {\n\tif Sum(1, 1) != 2 {\n\t\tEND\n\t}\n}\n'
    code = 'package t\n\nimport "log"\n\nfunc Sum(a, b int) int { log.Flags(); return a + b }\n'
    commit(added, {"go.mod": "module t\n\ngo 1.20\n", "sum.go": code, "sum_test.go": page.replace("END", ends)})
    answers(added, tests={"where": ["*_test.go"], "all": "go test ./...", "some": ""})
    assert "TestOld, in t" in prove(added)
    assert "t stopped before all its tests ran" in checked(job(added, "one", {"sum.go": code.replace("a + b", "a - b")}))


def test_a_tool_that_walks_folders_does_not_find_the_tests_of_0slop(added) -> None:  # noqa: F811
    """Like the one above, with tests that also look at the app, because without those nothing is ever proven."""
    toolbox = ".0slop/.claude/pstack/skills/x"
    write(added, {f"{toolbox}/x.test.ts": "x\n", f"{toolbox}/scripts/test/drawn.ts": "x\n", f"{toolbox}/spec.ts": "x\n", f"{toolbox}/SKILL.md": "x\n"})
    walk = "! find -L . -name node_modules -prune -o -name '*.test.ts' -print | sed 's/^/ FAIL  /' | grep ."
    answers(added, tests={"where": ["tests/"], "all": [ANSWERS["tests"]["all"], walk], "some": ""})
    assert prove(added) == ["tests/test_days.py::test_broken_since_long"]
    left = {file.name for file in (added / toolbox).rglob("*") if file.is_file()}
    assert left == {"spec.ts", "SKILL.md"}, "What the skills use stays"


PLAYWRIGHT = "export default { webServer: { command: 'npm start', url: 'http://localhost:PORT', reuseExistingServer: true } };\n"


@pytest.mark.parametrize(("command", "files", "alone"), [
    ("python3 -m pytest -q", {}, ""),
    ("go test ./...", {}, ""),
    ("(cd web && npm test)", {"web/package.json": '{"scripts": {"test": "vitest run"}}'}, ""),
    ("make test", {"Makefile": "test: build\n\t.venv/bin/pytest -q\n"}, ""),
    ("npm test", {"package.json": '{"scripts": {"test": "npm run e2e", "e2e": "playwright test"}}'}, "playwright starts something"),
    ("npm test", {"package.json": '{"scripts": {"test": "node server.js & jest"}}'}, "in the background"),
    ("./test.sh", {}, "nobody knows"),
    ("python3 -m pytest -q", {"tests/test_a.py": "server = HTTPServer(('localhost', 8123), Page)\n"}, "tests/test_a.py opens a fixed port"),
    ("python3 -m pytest -q", {"tests/test_a.py": "server = HTTPServer(('localhost', 0), Page)\n"}, ""),
])
def test_only_tests_that_can_not_share_wait_for_each_other(tmp_path, command, files, alone) -> None:
    write(tmp_path, files)
    why = running.why_alone(tmp_path, [command], [name for name in files if name.startswith("tests/")])
    assert (alone in why) if alone else why == ""


def test_looking_and_proving_write_down_that_copies_wait(added) -> None:  # noqa: F811
    commit(added, {"check.sh": "true\n"})
    answers(added, tests={"where": ["tests/"], "all": f"sh check.sh; {ANSWERS['tests']['all']}; sh check.sh", "some": ""})
    assert "one copy at a time" not in run(added, "python3", ".0slop/checks/theirs.py", "--prove").stdout
    answers(added, tests={"where": ["tests/"], "all": "sh check.sh", "some": ""})
    (added / "check.sh").write_text("grep -q sum app/trips.py || { echo 'not ok 1 - sums'; exit 1; }\n")
    git(added, "commit", "-qam", "Check")
    said = run(added, "python3", ".0slop/checks/theirs.py", "--prove").stdout
    assert "one copy at a time, because nobody knows" in said, said
    assert json.loads((added / ".0slop/project.json").read_text())["tests"]["alone"] is True
    package = {"scripts": {"test": "playwright test"}, "devDependencies": {"@playwright/test": "1"}}
    write(added, {"package.json": json.dumps(package), "e2e/a.spec.js": "x\n"})
    git(added, "add", "-A")
    assert '"alone": true' in add.look(added)


def test_a_site_of_somebody_else_is_not_tested(added) -> None:  # noqa: F811
    with socket.create_server(("localhost", 0)) as other:
        port = other.getsockname()[1]
        commit(added, {"package.json": '{"scripts": {"test": "playwright test"}}', "playwright.config.js": PLAYWRIGHT.replace("PORT", str(port))})
        answers(added, tests={"where": ["tests/"], "all": "npm test", "some": ""})
        said = checked(added)
    assert f"NOTHING WAS TESTED. Something answers at localhost:{port}" in said
    assert "SOMETHING FAILS" in said


def test_what_a_test_leaves_behind_is_stopped(tmp_path) -> None:
    """It kept the test run waiting, and the next copy would find it on its port."""
    code, _, endless = running.run("sleep 300 & echo $! > left; echo done", tmp_path, dict(os.environ), 60)
    assert (code, endless) == (0, False)
    left = int((tmp_path / "left").read_text())
    state = run(tmp_path, "ps", "-o", "stat=", "-p", str(left)).stdout.strip()
    assert state == "" or state.startswith("Z")


@pytest.mark.parametrize(("shown", "name"), [
    ('  File "tests/test_a.py", line 4 in test_wait\n  File "x/python.py", line 9 in pytest_call', "tests/test_a.py::test_wait"),
    ("goroutine 7 [chan receive]:\nt/web.TestWait(0xc0)\n\t/x/a_test.go:9", "TestWait"),
    ("test trips::waits has been running for over 60 seconds", "trips::waits"),
    ("nothing", ""),
])
def test_the_test_that_does_not_end_is_named_when_its_tool_says_it(shown, name) -> None:
    assert running.was_running(shown) == name


@pytest.mark.parametrize(("change", "words"), [
    ({"tests": {"where": ["tests/"], "all": "no-such-tool test", "some": ""}}, "This command in .0slop/project.json doesn't exist on this computer: no-such-tool test"),
    ({"link": [".venv"], "install": "pip install it", "tests": {"where": ["tests/"], "all": ".venv/bin/python -m pytest", "some": ""}}, "Install the packages first. Run this in the project's own folder: pip install it"),
    ({"install": "pip install it", "tests": {"where": ["tests/"], "all": f'"{sys.executable}" -m no_such_module', "some": ""}}, "Install the packages first"),
])
def test_what_is_missing_is_said_with_what_to_do(added, change, words) -> None:  # noqa: F811
    answers(added, **change)
    said = run(added, "python3", ".0slop/checks/theirs.py", "--prove").stdout
    assert "NOT PROVEN" in said and words in said, said


def test_a_program_that_ends_early_and_calls_it_fine_is_noticed(added) -> None:  # noqa: F811
    prove(added)
    copy = job(added, "one", {"tests/test_a_first.py": "import os\n\n\ndef test_end():\n    os._exit(0)\n"})
    assert "stopped early and called that fine" in checked(copy)
