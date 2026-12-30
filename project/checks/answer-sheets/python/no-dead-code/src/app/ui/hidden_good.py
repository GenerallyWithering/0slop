from functools import partial

from PyQt6.QtCore import QAbstractTableModel, QEvent, QModelIndex, QObject, QSize, Qt, QThread
from PyQt6.QtGui import QAction, QCloseEvent, QDropEvent, QKeyEvent, QPainter, QPaintEvent
from PyQt6.QtWidgets import QMainWindow, QPushButton, QTableView, QWidget

from app.core.hidden_good import FORMATS, Song, read_title, song_from_line


class SongModel(QAbstractTableModel):
    def __init__(self, songs: list[Song]) -> None:
        super().__init__()
        self.songs = songs

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self.songs)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 2

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        song = self.songs[index.row()]
        return song.title if role == Qt.ItemDataRole.DisplayRole else None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = 0) -> object:
        return ["Title", "Length"][section] if role == 0 else None


class Meter(QWidget):
    def paintEvent(self, a0: QPaintEvent | None) -> None:
        QPainter(self).drawEllipse(self.rect())

    def sizeHint(self) -> QSize:
        return QSize(40, 40)

    def dropEvent(self, a0: QDropEvent | None) -> None:
        self.update()


class ScanThread(QThread):
    def run(self) -> None:
        self.title = read_title("<title>Music</title>")


class SongWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.model = SongModel(sorted([song_from_line("Blue;12"), song_from_line("Air;40")]))
        self.table = QTableView()
        self.table.setModel(self.model)
        self.setCentralWidget(self.table)
        self.table.installEventFilter(self)
        self.meter = Meter(self)
        self.scan = ScanThread(self)
        self.scan.finished.connect(self.on_scanned)
        self.scan.start()
        self.play = QPushButton("Play", self, clicked=self.start_playing)
        for name in FORMATS:
            action = QAction(name, self)
            action.triggered.connect(partial(self.export, name))
            self.addAction(action)

    def on_scanned(self) -> None:
        self.setWindowTitle(self.scan.title)

    def start_playing(self) -> None:
        self.play.setText("Pause")

    def export(self, name: str) -> None:
        self.setWindowTitle(FORMATS[name](self.model.songs[0]))

    def keyPressEvent(self, a0: QKeyEvent | None) -> None:
        self.start_playing()

    def eventFilter(self, a0: QObject | None, a1: QEvent | None) -> bool:
        return False

    def closeEvent(self, a0: QCloseEvent | None) -> None:
        self.scan.wait()
