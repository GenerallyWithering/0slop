from PyQt6.QtWidgets import QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from tally.core.count import summary


class Window(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Tally")
        self.resize(420, 280)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Type or paste some text")
        self.count = QLabel()
        self.clear = QPushButton("Clear text")
        layout = QVBoxLayout(self)
        layout.addWidget(self.text)
        layout.addWidget(self.count)
        layout.addWidget(self.clear)
        self.text.textChanged.connect(self.show_count)
        self.clear.clicked.connect(self.text.clear)
        self.show_count()

    def show_count(self) -> None:
        self.count.setText(summary(self.text.toPlainText()))
