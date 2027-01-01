"""Every command and edit has to come from an agent that may do it. protect_checks.py stops the others."""

import pytest


@pytest.mark.parametrize(
    "command",
    [
        "git commit --no-verify -m x",
        "git commit -m x",
        "git add . && git commit -m x",
        "ls 2>/dev/null; git commit -m x",
        "ls >/dev/null 2>&1&&git commit -m x",
        "git push origin main",
        "git push origin job:main",
        "git push",
        "gh pr merge 4 --squash",
        "gh api -X PUT repos/a/b/pulls/4/merge",
        "git branch -f main job",
        "sed -i s/a/b/ checks/python/ruff.toml",
        "echo '' > .claude/settings.json",
        "rm -rf checks/",
        "echo '{}' > .git/0slop/yes.json",
        "QT_QPA_PLATFORM=cocoa python3 -",
        "cat > checks/run.py <<'EOF'\nx\nEOF",
        "echo a > /tmp/a\nrm -r checks/python",
        "bash <<EOF\nrm -r checks/\nEOF",
        "cat <<EOF > /tmp/a\nx\nEOF\necho > .claude/settings.json",
        "echo x >| checks/run.py",
        "cp /tmp/x \\\n checks/run.py",
        "killall Notes",
        "sleep 1; pkill -f python",
        "pgrep app | xargs pkill",
    ],
)
def test_blocked_on_main(project, command) -> None:
    assert project.hook("protect_checks", tool_name="Bash", tool_input={"command": command}).returncode == 2


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m 'Fix the main window'",
        "git push -u origin job",
        "git merge main",
        "python3 checks/go.py",
        "cat checks/run.py",
        "ls .claude/worktrees > /tmp/list",
        "gh pr create --title x",
        "git clean -fdq tests/test_checks.py tests/tryout",
        "cat > jobs/job.md <<'EOF'\nRun checks/go.py > out, then rm checks/x\nEOF",
        "sed -i s/a/b/ src/app.py\npython3 checks/go.py --test tests/test_app.py",
        "echo x > src/a.py && python3 checks/go.py",
        "python3 checks/go.py > /tmp/out 2>&1; tail /tmp/out",
        "grep -n 'core -> checks/' docs/a.md",
    ],
)
def test_allowed_on_a_branch(project, command) -> None:
    copy = project.branch("job", {"app.py": "x = 1\n"})
    result = project.hook("protect_checks", where=copy, tool_name="Bash", tool_input={"command": command})
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("name", ["checks/run.py", "checks/exceptions.toml", ".claude/settings.json"])
def test_existing_checks_cannot_be_edited(project, name) -> None:
    copy = project.branch("job", {"app.py": "x = 1\n"})
    for folder in (project.folder, copy):
        event = {"tool_name": "Edit", "tool_input": {"file_path": str(folder / name)}}
        assert project.hook("protect_checks", **event).returncode == 2


@pytest.mark.parametrize(("branch", "blocked"), [("check/no-print", 0), ("job/no-print", 2)])
def test_checks_can_only_change_on_a_branch_for_checks(project, branch, blocked) -> None:
    project.git("switch", "-qc", branch)
    event = {"tool_name": "Edit", "tool_input": {"file_path": str(project.folder / "checks/rules.toml")}}
    assert project.hook("protect_checks", **event).returncode == blocked


@pytest.mark.parametrize("name", ["checks/answer-sheets/new-rule/bad.py", "src/app.py"])
def test_new_files_are_allowed(project, name) -> None:
    event = {"agent_id": "a1", "agent_type": "dev", "tool_name": "Write", "tool_input": {"file_path": str(project.folder / name)}}
    assert project.hook("protect_checks", **event).returncode == 0


def test_the_note_of_his_yes_cannot_be_written(project) -> None:
    event = {"tool_name": "Write", "tool_input": {"file_path": str(project.folder / ".git/0slop/yes.json")}}
    assert project.hook("protect_checks", **event).returncode == 2


@pytest.mark.parametrize("command", ["cat checks/merge.py", "cd checks && grep -n yes merge.py | head -5", "sed -n '1,40p' checks/allow.py"])
def test_helpers_can_read_the_merge_script(project, command) -> None:
    event = {"tool_name": "Bash", "tool_input": {"command": command}, "agent_id": "a1"}
    assert project.hook("protect_checks", **event).returncode == 0


@pytest.mark.parametrize(
    "command",
    [
        "python3 checks/merge.py job x",
        "python3 checks/allow.py a.py no-timer-fix x",
        "cd /tmp && .venv/bin/python -u checks/merge.py job x",
        "python3 -X dev checks/merge.py job x",
        "python3 'checks/merge.py' job x",
        "python3 -m checks.merge job x",
        "./checks/merge.py job x",
        "env A=1 checks/merge.py job x",
        "python3 < checks/merge.py",
        "cat checks/merge.py | python3 - job x",
        "cat checks/merge.py > tests/m.py",
        "cat checks/merge.py & python3 checks/merge.py job x",
        "ls $(python3 checks/merge.py job x)",
    ],
)
def test_helpers_cannot_merge_or_allow(project, command) -> None:
    event = {"tool_name": "Bash", "tool_input": {"command": command}, "agent_id": "a1"}
    assert project.hook("protect_checks", **event).returncode == 2


@pytest.mark.parametrize(("agent", "blocked"), [("dev", 0), ("qa", 2)])
def test_a_dev_can_update_the_verify_skill(project, agent, blocked) -> None:
    copy = project.branch("job", {".claude/skills/verify-app/SKILL.md": "old\n"})
    event = {"tool_name": "Edit", "agent_type": agent, "tool_input": {"file_path": str(copy / ".claude/skills/verify-app/SKILL.md")}}
    assert project.hook("protect_checks", **event).returncode == blocked


@pytest.mark.parametrize(
    ("command", "blocked"),
    [
        ("open dist/Tally.app", 2),
        (".venv/bin/python -m tally", 2),
        (".venv/bin/python src/tally/__main__.py", 2),
        ("python3 try.py", 2),
        ("python3 -c 'from PyQt6.QtWidgets import QApplication; QApplication([])'", 2),
        ("QT_QPA_PLATFORM=offscreen .venv/bin/python -m tally", 0),
        ("python3 checks/go.py --test tests/test_app.py", 0),
        ("python3 checks/pictures.py", 0),
        ("grep -rn QApplication src", 0),
        ("python3 - <<'EOF'\nPath('tests/test_a.py').write_text('def test_it(app: QApplication) -> None: ...')\nEOF", 0),
        ("python3 plain.py", 0),
        ("git commit -m 'Python: one QApplication'", 0),
    ],
)
def test_an_agent_never_opens_a_window(project, command, blocked) -> None:
    files = {"src/tally/__main__.py": "x = 1\n", "try.py": "from PyQt6.QtWidgets import QApplication\n", "plain.py": "x = 1\n"}
    event = {"where": project.branch("job", files), "tool_name": "Bash", "tool_input": {"command": command}}
    assert project.hook("protect_checks", agent_id="a1", **event).returncode == blocked
    # The person can still ask the main chat to open their app.
    assert project.hook("protect_checks", **event).returncode == 0


def test_the_words_in_a_file_are_not_a_command(project) -> None:
    """In Argus QA couldn't write a test, because a sentence in it named a script that only the main chat runs."""
    text = 'cat > tests/test_a.py <<\'EOF\'\n"""Takes the branch the way checks/merge.py does it. killall Python came before."""\nEOF\n'

    def run(command: str) -> int:
        return project.hook("protect_checks", tool_name="Bash", tool_input={"command": command}, agent_id="a1").returncode

    assert run(text + "python3 checks/go.py --test tests/test_a.py") == 0
    assert run(text + "python3 checks/merge.py job x") == 2
    assert run("python3 - <<'EOF'\nimport os\nos.system('python3 checks/merge.py job x')\nEOF") == 2


@pytest.mark.parametrize(("command", "blocked"), [("open docs/looks/list-a.png", 2), ("cd docs && open 'looks/list a.html'", 2), ("git diff docs/looks/list-a.png", 0)])
def test_the_main_chat_shows_pictures_in_the_chat(project, command, blocked) -> None:
    assert project.hook("protect_checks", tool_name="Bash", tool_input={"command": command}).returncode == blocked
