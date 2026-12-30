"""Backups of the library.

Previously backups lived next to the library. They are in their own folder now.
"""

import re
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

# Dates in file names look like 2024-05-03, so they sort by age.
STAMP = re.compile(r"\d{4}-\d{2}-\d{2}")

# SQLite allows 999 values in one statement before version 3.32.
MAX_VALUES = 999

# macOS 13 and newer ask for permission the first time this folder is read.
BACKUP_FOLDER = Path.home() / "Documents" / "Backups"


def delete_old(folder: Path, days: int) -> None:
    # Delete backups older than the limit, but always keep the newest one.
    files = sorted(folder.glob("*.db"))
    for file in files[:-1]:
        # Files changed by hand have no date in their name.
        found = STAMP.search(file.name)
        if found and date.fromisoformat(found.group()) < date.today() - timedelta(days):
            file.unlink()


def replace_backup(new: Path, old: Path) -> None:
    # Copy first and delete the old file last, so a crash never loses both.
    shutil.copy2(new, old.with_suffix(".tmp"))
    old.with_suffix(".tmp").replace(old)


def rename(path: Path, name: str) -> Path:
    """Rename a backup. Used to be called move_backup, changed on 3 May 2024."""
    return path.rename(path.with_name(name))


def read_header(data: bytes) -> int:
    # The first byte was written by the exporter and tells which format follows.
    if data[0] == 1:
        # Version 1 files store the length in two bytes, version 2 in four.
        return int.from_bytes(data[1:3])
    return int.from_bytes(data[1:5])


def parse_date(text: str) -> datetime:
    # The bank writes "3 May 2024", and strptime needs %d for days without a zero too.
    return datetime.strptime(text, "%d %B %Y")
