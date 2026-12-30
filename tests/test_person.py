"""Every chat and agent reads what load_context.py gives it, and the name is the first thing in there."""

import json

from test_context import context


def test_a_chat_asks_for_the_name_once_and_every_project_knows_it(project, claude_plan) -> None:
    claude_plan.write_text(json.dumps({"seen": "", "looked": 9e9}))
    heard = context(project)
    assert "What should I call you?" in heard
    assert "ask both in one message" in heard and "ask it as one question" in heard
    assert project.script("person.py", "--name", " Maria  Rossi ").returncode == 0
    project.script("subscription.py", "--set", "pro")
    heard = context(project)
    assert "is called Maria Rossi. Write 'they'" in heard
    assert "What should I call you?" not in heard
    # The file is for the whole computer, not for this project.
    assert json.loads(claude_plan.read_text())["name"] == "Maria Rossi"


def test_every_agent_hears_the_name_but_only_the_chat_asks(project) -> None:
    for who in ("dev", "wander"):
        heard = project.hook("load_context", hook_event_name="SubagentStart", agent_id="a1", agent_type=who).stdout
        assert "Nobody told you what the person" in heard
        assert "What should I call you?" not in heard
    project.script("person.py", "--name", "Maria")
    for who in ("dev", "wander"):
        heard = project.hook("load_context", hook_event_name="SubagentStart", agent_id="a1", agent_type=who).stdout
        assert "is called Maria. Write 'they'" in heard


def test_a_wanderer_hears_nothing_but_the_name(project) -> None:
    project.branch("job", {"app.py": "x = 1\n"}, decisions="- Blue, because it matches.")
    heard = project.hook("load_context", hook_event_name="SubagentStart", agent_id="a1", agent_type="wander").stdout
    assert "Blue" not in heard and "The plan" not in heard


def test_who_would_rather_not_say_is_not_asked_again(project) -> None:
    project.script("person.py", "--no-name")
    assert "What should I call you?" not in context(project)


def test_only_a_name_is_saved_as_a_name(project, claude_plan) -> None:
    before = claude_plan.read_text()
    for wrong in ("", "  ", "x" * 41):
        assert "NOT SAVED" in project.script("person.py", "--name", wrong).stderr
    assert claude_plan.read_text() == before
