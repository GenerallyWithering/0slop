"""0Slop was written for one person, and its texts called everybody by that name."""

import re
import subprocess

from conftest import KIT

ONE_PERSON = re.compile(r"\b(daniel|he|him|his|himself)\b", re.IGNORECASE)
# The answer sheets need a name in a comment.
MAY_NAME = ("tests/", "0slop-jobs/", "project/checks/answer-sheets/")


def test_no_text_is_about_one_person() -> None:
    names = subprocess.run(["git", "ls-files", "-z"], cwd=KIT, capture_output=True, text=True, check=True).stdout.split("\0")
    files = [KIT / name for name in names if name and not name.startswith(MAY_NAME)]
    lines = [
        f"{file.relative_to(KIT)}:{number}: {line.strip()}"
        for file in files if file.is_file()
        for number, line in enumerate(file.read_text(errors="ignore").splitlines(), 1) if ONE_PERSON.search(line)
    ]
    assert files and not lines, "Write 'the person' or 'they':\n" + "\n".join(lines)
