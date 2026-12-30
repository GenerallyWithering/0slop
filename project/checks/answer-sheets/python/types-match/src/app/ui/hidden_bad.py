from PyQt6.QtWidgets import QLabel, QTreeWidget, QVBoxLayout, QWidget


class SongPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.tree = QTreeWidget()
        self.label = QLabel()
        layout = QVBoxLayout(self)
        layout.addWidget(self.tree)
        layout.addWidget(self.label)

    def show_selected(self):  # BAD
        self.label.setText("Selected")

    def show_count(self, count: int) -> None:
        self.label.setText(count)  # BAD

    def selected_title(self) -> str:
        return self.tree.currentItem().text(0)  # BAD
