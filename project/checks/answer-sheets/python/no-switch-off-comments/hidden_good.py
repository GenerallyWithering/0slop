import re
import subprocess

from PyQt6.QtWidgets import QCheckBox, QLabel, QWidget

NOQA_PATTERN = re.compile(r"#\s*noqa(?::\s*[A-Z0-9, ]+)?")
SKIP_MARKERS = ["# type: ignore", "# pyright: ignore", "# pylint: disable=all"]


# Ruff and Pyright both run from the Check button in the toolbar.
def run_checkers(folder):
    subprocess.run(["ruff", "check", folder], check=True)
    subprocess.run(["pyright", folder], check=True)


def count_markers(source):
    """Count how many lines carry a comment such as # noqa or # type: ignore."""
    return sum(1 for line in source.splitlines() if NOQA_PATTERN.search(line))


class RulePanel(QWidget):
    def build(self):
        # Disable the button until a project is open.
        self.run_button.setEnabled(False)
        self.strict_box = QCheckBox("Let pylint: disable comments through", self)
        self.hint = QLabel("Lines ending in # noqa are listed here", self)


def visible_files(names):
    # Ignore hidden files, since Finder does not show them either.
    return [name for name in names if not name.startswith(".")]


def parse_mode(text):
    kind = text.strip().lower()  # type of the export, such as png or pdf
    return kind or "png"


def read_report(lines):
    results = []
    for line in lines:
        # Pylint prints a score at the end, which is not a finding.
        if line.startswith("Your code has been rated"):
            continue
        results.append(line)
    return results


def test_marker_is_counted():
    source = """
import os  # noqa: F401
# ast-grep-ignore
value = load()  # pyright: ignore
"""
    assert count_markers(source) == 1


def config_text(strict):
    # mypy reads this file when the project has no pyproject.toml.
    return f"[mypy]\nstrict = {strict}\n"
