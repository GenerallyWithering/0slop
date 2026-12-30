from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import QLabel, QPushButton, QTreeWidget, QVBoxLayout, QWidget


class NotePanel(QWidget):
    closed = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.tree = QTreeWidget()
        self.label = QLabel()
        self.button = QPushButton("Show")
        self.button.clicked.connect(lambda: self.label.setText(self.selected_title()))
        layout = QVBoxLayout(self)
        layout.addWidget(self.tree)
        layout.addWidget(self.label)

    def closeEvent(self, a0: QCloseEvent | None) -> None:
        self.closed.emit(self.label.text())
        super().closeEvent(a0)

    def selected_title(self) -> str:
        item = self.tree.currentItem()
        return "" if item is None else item.text(0)
