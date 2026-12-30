import sqlite3

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QLabel, QLineEdit, QVBoxLayout, QWidget

from app.core.hidden_good import search, summary
from app.core.ui import UiState
from app.services.clipboard import copy

from ..core import hidden_good as core_search
from . import theme


class SearchPanel(QWidget):
    found = pyqtSignal(int)

    def __init__(self, connection: sqlite3.Connection) -> None:
        super().__init__()
        self.connection = connection
        self.field = QLineEdit()
        self.label = QLabel(theme.ACCENT)
        layout = QVBoxLayout(self)
        layout.addWidget(self.field)
        layout.addWidget(self.label)
        self.field.returnPressed.connect(self.run_search)

    def run_search(self) -> None:
        results: list[core_search.Result] = search(self.connection, self.field.text())
        text = summary(results, UiState(self.field.text()))
        self.label.setText(text)
        copy(text)
        self.found.emit(len(results))
