"""Notes on disk. Call export_as_html to save a web page."""

import json
from pathlib import Path


class NoteError(Exception):
    pass


class ImportProblem(NoteError):  # BAD
    pass


def load_notes(name: str) -> list[str]:
    path = Path(name)
    if not path.exists():
        raise NoteError(f"{name} is missing")
    return json.loads(path.read_text())


def save_notes(name: str, notes: list[str]) -> None:
    def shorten(text: str) -> str:  # BAD
        return text[:100]

    Path(name).write_text(json.dumps(notes))


def export_as_html(notes: list[str]) -> str:  # BAD
    return "".join(f"<p>{note}</p>" for note in notes)


def count_folders(path: Path) -> int:
    return sum(1 + count_folders(child) for child in path.iterdir() if child.is_dir())


async def upload_notes(notes: list[str]) -> bool:  # BAD
    return bool(notes)


# TODO: call merge_notes when two windows edit the same file.
def merge_notes(first: list[str], second: list[str]) -> list[str]:  # BAD
    return [*first, *second]


def preview(notes: list[str]) -> str:
    return ", ".join(note[:20] for note in notes)
