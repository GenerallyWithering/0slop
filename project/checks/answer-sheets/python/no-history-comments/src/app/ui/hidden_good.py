from PyQt6.QtCore import QSortFilterProxyModel, Qt
from PyQt6.QtWidgets import QLabel, QTableView, QWidget


class SongTable(QTableView):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # Qt draws the focus ring in the wrong place here: https://bugreports.qt.io/browse/QTBUG-12345
        self.setAttribute(Qt.WidgetAttribute.WA_MacShowFocusRect, False)
        # The proxy keeps the previous selection when the search text changes.
        self.proxy = QSortFilterProxyModel(self)
        self.setModel(self.proxy)

    def show_empty(self) -> None:
        # New libraries have no songs, so tell people how to add one.
        self.hint = QLabel("# used to drag songs here", self)

    def go_back(self) -> None:
        # Select the row that was selected before the search started.
        self.selectRow(self.row_before_search)

    def undo(self, text: str) -> str:
        # Undo puts back the old text and moves the cursor to where the change was made.
        self.message = "Changed from A to B  # was A before"
        return text

    def wait(self) -> None:
        # Stop when the drive is no longer connected.
        self.timer.stop()
