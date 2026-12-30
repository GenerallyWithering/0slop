"""Search in notes.

The window calls it like this:

    from app.ui.search import SearchField
    from PyQt6.QtWidgets import QWidget
"""

import sqlite3
from dataclasses import dataclass

from app.core.ui import UiState
from app.services import storage
from app.ui_text import NO_RESULTS

# PyQt6 may only be imported in app.ui, never here.
WINDOW_TOOLKITS = ["PyQt6", "app.ui"]


@dataclass
class Result:
    title: str
    row: int


def search(connection: sqlite3.Connection, words: str) -> list[Result]:
    rows = connection.execute("SELECT title, rowid FROM notes WHERE text MATCH ?", (words,))
    return [Result(*row) for row in rows]


def summary(results: list[Result], state: UiState) -> str:
    storage.write("search.txt", state.search_text)
    return f"{len(results)} found" if results else NO_RESULTS
