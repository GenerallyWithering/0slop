from PyQt6.QtCore import pyqtSlot
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import QDialog, QListWidget, QMainWindow, QPushButton


class RenameDialog(QDialog):  # BAD
    def closeEvent(self, a0: QCloseEvent | None) -> None:
        super().closeEvent(a0)


class NoteWindow(QMainWindow):
    def __init__(self, notes: list[str]) -> None:
        super().__init__()
        self.notes = notes
        self.list = QListWidget()
        self.list.addItems(notes)
        self.setCentralWidget(self.list)
        self.button = QPushButton("Add", self)
        self.button.clicked.connect(self.add_note)

    @pyqtSlot()
    def add_note(self) -> None:
        self.notes.append("New note")
        self.list.addItem("New note")
        preview = self.notes[0][:20]
        self.setWindowTitle(preview)

    @pyqtSlot()
    def duplicate_note(self) -> None:  # BAD
        self.notes.append(self.notes[-1])

    @property
    def has_unsaved_notes(self) -> bool:  # BAD
        return bool(self.notes)

    def closeEvents(self, a0: QCloseEvent | None) -> None:  # BAD
        self.list.clear()
