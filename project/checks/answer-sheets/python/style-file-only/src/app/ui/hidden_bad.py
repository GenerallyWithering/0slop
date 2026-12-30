from PyQt6 import QtGui
from PyQt6.QtCore import QMargins
from PyQt6.QtGui import QColor, QFont, QPainter, QPaintEvent, QPen
from PyQt6.QtWidgets import (
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui import style


class Sidebar(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setSpacing(8)  # BAD
        layout.setContentsMargins(0, 0, 0, 12)  # BAD
        self.title = QLabel("Library")
        self.title.setFont(QFont("Helvetica", 12))  # BAD
        layout.addWidget(self.title)
        layout.addSpacing(16)  # BAD
        self.count = QLabel('<span style="color: #8e8e93">12 songs</span>')  # BAD
        layout.addWidget(self.count)
        self.add = QPushButton("Add")
        self.add.setStyleSheet("QPushButton { background: #2563eb; }")  # BAD
        layout.addWidget(self.add)
        self.setStyleSheet(f"color: {style.ACCENT}; font-size: 13px;")  # BAD

    def show_error(self, text: str) -> None:
        self.count.setStyleSheet("color: rgb(200, 30, 30)")  # BAD
        self.count.setText(text)

    def paintEvent(self, a0: QPaintEvent | None) -> None:
        painter = QPainter(self)
        painter.setPen(QPen(QColor(220, 220, 225), 1))  # BAD
        painter.fillRect(self.rect(), QtGui.QColor.fromRgb(250, 250, 250))  # BAD


class Details(QWidget):
    def __init__(self) -> None:
        super().__init__()
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)  # BAD
        form = QFormLayout()
        form.setContentsMargins(QMargins(8, 8, 8, 8))  # BAD
        row = QHBoxLayout()
        row.addLayout(grid)
        row.addLayout(form)
        self.setLayout(row)
        font = self.font()
        font.setPointSize(13)  # BAD
        font.setFamily("Menlo")  # BAD
        self.setFont(font)


def mark_missing(item: QListWidgetItem) -> None:
    item.setForeground(QColor("#ff0000"))  # BAD
