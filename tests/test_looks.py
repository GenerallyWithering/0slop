"""An ugly screen passed every rule in the first real app. Now someone has to look, and there is a picture to compare with."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parent.parent
PLAN = "# Teas\n\n## 1. Timer list\nAbout 1% of a week.\n\n- [ ] You can add a tea\n"
LINE = "- [ ] You can add a tea"
NICE = "- Timer list: first you see the time that is left. Finished: yes"
UGLY = "- Timer list: first you see nothing, all of it is gray. Finished: no, the time isn't larger than the words."


@pytest.fixture
def screen(project):
    project.plan(PLAN)
    project.branch("list", {"src/tea/ui/page.py": "x = 1\n"}, job="Feature: Timer list")
    return project


def test_qa_says_for_a_new_screen_if_it_looks_finished(screen) -> None:
    assert "Under Looks" in screen.looks("list", "qa", Plan=LINE)[1].stderr
    assert "Under Looks" in screen.looks("list", "qa", Plan=LINE, Looks="- It looks fine")[1].stderr
    assert screen.looks("list", "qa", Plan=LINE, Looks=NICE)[1].returncode == 0


def test_a_screen_that_does_not_look_finished_stops_the_merge(screen) -> None:
    looks = f"{NICE}\n{UGLY}"
    assert "Write Not ready" in screen.looks("list", "qa", Plan=LINE, Looks=looks)[1].stderr
    said = screen.looks("list", "qa", Result="Not ready", Plan=LINE, Looks=looks)[1]
    assert said.returncode == 0, said.stderr
    assert "QA found bugs" in screen.merge("list").stdout + screen.merge("list").stderr


def test_a_small_fix_is_not_about_the_looks(project) -> None:
    project.branch("fix", {"src/tea/ui/page.py": "x = 1\n"})
    assert project.looks("fix", "qa")[1].returncode == 0


def test_the_pictures_he_picks_from_are_saved_with_the_plan(project) -> None:
    folder = project.folder / "docs/looks"
    folder.mkdir()
    (folder / "list.html").write_text("<p>Teas</p>")
    assert project.hook("at_finish").returncode == 0, "The chat may stop and wait for their pick"
    project.plan(PLAN)
    assert project.git("status", "--porcelain") == ""
    assert "docs/looks/list.html" in project.git("ls-files")


def sketch(folder: Path, *words: str, **env: str) -> subprocess.CompletedProcess:
    command = [sys.executable, str(KIT / "project/checks/sketch.py"), *words]
    return subprocess.run(command, cwd=folder, env={**os.environ, **env}, capture_output=True, text=True)


def test_a_drawn_page_becomes_a_picture(tmp_path) -> None:
    """A pretend browser, so this also runs where there is none."""
    browser = tmp_path / "browsers/chromium_headless_shell-1/any/chrome-headless-shell"
    browser.parent.mkdir(parents=True)
    browser.write_text(f'#!{sys.executable}\nimport json, sys\nfrom pathlib import Path\nto = next(word for word in sys.argv if word.startswith("--screenshot="))\nPath(to.partition("=")[2]).write_text(json.dumps(sys.argv))\n')
    browser.chmod(0o755)
    (tmp_path / "my page.html").write_text("<p>Teas</p>")
    drawn = sketch(tmp_path, "--size", "800x600", "my page.html", PLAYWRIGHT_BROWSERS_PATH=str(tmp_path / "browsers"))
    assert drawn.stdout == "my page.png\n", drawn.stderr
    asked = json.loads((tmp_path / "my page.png").read_text())
    assert "--window-size=800,600" in asked and "--headless" in asked
    assert "aren't there: gone.html" in sketch(tmp_path, "gone.html").stdout


def test_a_new_mac_app_has_an_example_to_compare_with() -> None:
    starter = KIT / "new-project/starters/mac"
    assert "SCREENS" in (starter / "tests/screens/example.py").read_text()
    assert 'accent: str = "Blue"' in (starter / "src/APP/ui/style.py").read_text(), "The Mac's own color can be gray"
