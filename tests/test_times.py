"""Four times an app's chat said "1 to 2 more hours", and it took nine."""

import json
import time

import pytest

PLAN = """# Teas

## 1. Timer list
About 1% of a week.

- [ ] You can add a tea
- [ ] An empty list says what to do

## 2. Alarm
About 1% of a week.

- [ ] It rings
"""
HOUR = 3600


def clock(seconds_from_now: float) -> str:
    return time.strftime("%H:%M", time.localtime(time.time() + seconds_from_now))


def took(project, *hours_a_line: float) -> None:
    notes = project.folder / ".git/0slop"
    notes.mkdir(exist_ok=True)
    (notes / "took.json").write_text(json.dumps([{"feature": f"Old {hours}", "lines": 1, "seconds": hours * HOUR} for hours in hours_a_line]))


def told(project, by: float, moved: int = 0) -> None:
    (project.folder / ".git/0slop/promise.json").write_text(json.dumps({"feature": "Timer list", "by": time.time() + by, "moved": moved}))


def lead_says(project, words: str, **more) -> str:
    return project.hook("at_finish", hook_event_name="Stop", last_assistant_message=words, **more).stderr


def test_without_a_timed_feature_nobody_knows(project) -> None:
    project.plan(PLAN)
    assert "you don't know yet" in project.script("times.py").stdout
    refused = project.script("times.py", "--by", clock(5 * HOUR))
    assert refused.returncode == 1 and "you don't know yet" in refused.stdout


def test_a_time_comes_from_what_earlier_features_took(project) -> None:
    project.plan(PLAN)
    took(project, 1, 2.5)
    said = project.script("times.py").stdout
    assert "Timer list: 2.0 hours to 5.0 hours" in said and "2 finished features" in said


def test_a_time_on_the_fast_end_is_refused(project) -> None:
    project.plan(PLAN)
    took(project, 1, 2.5)
    refused = project.script("times.py", "--by", clock(3 * HOUR))
    assert refused.returncode == 1 and "too early" in refused.stdout
    assert not (project.folder / ".git/0slop/promise.json").exists()


@pytest.mark.parametrize("wrong", ["9 PM", "25:00", "soon", clock(-HOUR)])
def test_a_time_that_makes_no_sense_is_refused(project, wrong) -> None:
    project.plan(PLAN)
    took(project, 0.1)
    assert project.script("times.py", "--by", wrong).returncode == 1


def test_the_lead_hears_it_when_the_time_has_passed(project) -> None:
    project.plan(PLAN)
    took(project, 0.0001)
    late = project.script("times.py", "--by", clock(61)).stdout
    assert late.startswith("Noted.") and "LATE" in late and "before they ask" in late


def test_a_third_time_is_refused_after_two_that_passed(project) -> None:
    project.plan(PLAN)
    took(project, 0.0001)
    told(project, by=-60, moved=1)
    refused = project.script("times.py", "--by", clock(HOUR))
    assert refused.returncode == 1 and "Don't give another one" in refused.stdout
    assert "Don't give another one" in project.script("times.py").stdout


@pytest.mark.parametrize(
    "words",
    ["The app should be ready around 6 PM.", "ETA: 8:30 PM", "It's done in about 2 hours.", "Installed by 21:00, I think.", "It needs another 1 to 2 hours.", "Finished in an hour."],
)
def test_a_made_up_time_goes_back_once(project, words) -> None:
    project.plan(PLAN)
    assert "nobody checked" in lead_says(project, f"The list is built.\n{words} I'll tell you.")
    assert lead_says(project, words, stop_hook_active=True) == ""


@pytest.mark.parametrize("words", ["It was done in 2 hours.", "The tests took 5 minutes.", "The timer is done and rings at 8:30 PM.", "I don't know yet when it's ready. Testing is left.", "You can set the tea to another color."])
def test_other_sentences_about_time_are_fine(project, words) -> None:
    project.plan(PLAN)
    assert lead_says(project, words) == ""


def test_a_time_that_was_checked_can_be_said(project) -> None:
    project.plan(PLAN)
    told(project, by=HOUR)
    assert lead_says(project, "It should be ready around 6 PM.") == ""


def test_a_plan_that_is_too_big_is_split_before_the_go(project) -> None:
    lines = "\n".join(f"- [ ] It can do thing {number}" for number in range(11))
    (project.folder / "docs/new-plan.md").write_text(f"# Teas\n\n## 1. For everyone\nAbout 2% of a week.\n\n{lines}\n")
    checked = project.script("plan.py", "--check")
    assert checked.returncode == 1 and "11 lines" in checked.stdout and "which one you would do first" in checked.stdout


def test_the_person_hears_how_long_it_takes_before_the_go(project) -> None:
    took(project, 1, 2)
    (project.folder / "docs/new-plan.md").write_text(PLAN)
    checked = project.script("plan.py", "--check").stdout
    assert "Timer list: 2.0 hours to 4.0 hours" in checked and "Alarm: 60 minutes to 2.0 hours" in checked


def test_reading_the_usage_does_not_start_the_clock_again(project) -> None:
    project.plan(PLAN)
    week = project.folder / ".git/0slop/week.json"
    began = json.loads(week.read_text())["since"]
    project.script("plan.py", "--week", "9.4")
    assert json.loads(week.read_text())["since"] == began
