BAD = "import time\n\ntime.sleep(1)\n"
ASK = ("allow.py", "app.py", "no-timer-fix", 'The "driver" needs a pause')


def test_an_exception_needs_a_yes_and_then_works(project) -> None:
    project.branch("job", {"app.py": BAD})
    assert project.script(*ASK).returncode == 1
    project.says("allow it")
    result = project.script(*ASK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert project.git("status", "--porcelain") == ""
    project.says("merge it")
    result = project.merge("job")
    assert result.returncode == 0, result.stdout


def test_a_yes_only_covers_what_was_asked(project) -> None:
    project.script(*ASK)
    project.says("allow it")
    assert project.script("allow.py", "other.py", "no-timer-fix", "Because").returncode == 1
    assert project.script("allow.py", "app.py", "no-ignored-errors", "Because").returncode == 1


def test_one_yes_allows_one_exception_once(project) -> None:
    project.script(*ASK)
    project.says("allow it")
    assert [project.script(*ASK).returncode for _ in range(2)] == [0, 1]


def test_a_no_allows_nothing(project) -> None:
    project.script(*ASK)
    project.says("don't allow it")
    assert project.script(*ASK).returncode == 1


def test_an_allow_is_not_a_merge(project) -> None:
    project.branch("job", {"app.py": "x = 1\n"})
    project.script(*ASK)
    project.says("allow it")
    assert project.merge("job").returncode == 1


def test_an_exception_can_be_taken_back(project) -> None:
    exceptions = project.folder / "checks/exceptions.toml"
    before = exceptions.read_text()
    for name in ("app.py", "other.py"):
        ask = ("allow.py", name, "no-timer-fix", "Because")
        project.script(*ask)
        project.says("allow it")
        assert project.script(*ask).returncode == 0
    assert project.script("allow.py", "--take-back", "app.py", "no-timer-fix").returncode == 0
    assert "app.py" not in exceptions.read_text().removeprefix(before)
    assert "other.py" in exceptions.read_text()
    assert project.script("allow.py", "--take-back", "other.py", "no-timer-fix").returncode == 0
    assert exceptions.read_text() == before
    assert project.script("allow.py", "--take-back", "app.py", "no-timer-fix").returncode == 1
