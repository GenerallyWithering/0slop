"""The library window."""

from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QLabel, QListWidget, QMainWindow, QToolBar

# Changed on 3 May to a bigger window # BAD
DEFAULT_WIDTH = 900
ROW_HEIGHT = 28  # was 24 before # BAD
MAX_RECENT = 10  # bumped from 5 to 10 so more files fit # BAD


# v2: rewritten with a list instead of a table # BAD
class LibraryWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.list = QListWidget()
        # We used to load the songs here, but that made opening slow. # BAD
        self.setCentralWidget(self.list)
        # NEW: toolbar with search # BAD
        self.toolbar = QToolBar()
        self.addToolBar(self.toolbar)

    def restore(self) -> None:
        settings = QSettings()
        # Previously read from a JSON file in the home folder. # BAD
        self.resize(int(settings.value("width", DEFAULT_WIDTH)), 600)

    def show_count(self, count: int) -> None:
        # As requested by Robin, show "No songs" when the list is empty. # BAD
        text = f"{count} songs" if count else "No songs"
        self.statusBar().addWidget(QLabel(text))

    def remove(self, row: int) -> None:
        # Fixed bug #12: the wrong song was removed after sorting. # BAD
        self.list.takeItem(row)
