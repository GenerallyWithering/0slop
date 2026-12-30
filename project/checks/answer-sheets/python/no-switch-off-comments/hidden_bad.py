# ruff: noqa: F401  # BAD
# mypy: ignore-errors  # BAD
import sys

import AppKit  # type: ignore[import-untyped]  # BAD
from PyQt6.QtCore import QObject, pyqtSlot
from PyQt6.QtWidgets import QApplication, QWidget


class Canvas(QWidget):
    def mousePressEvent(self, event):  # noqa: N802  # BAD
        self.origin = event.position()

    def paintEvent(self, event):
        painter = self.make_painter()
        painter.drawPath(self.path)  # pyright: ignore[reportArgumentType]  # BAD


class Bridge(QObject):
    @pyqtSlot(str)
    def receive(self, message):
        # pylint: disable=broad-exception-caught  # BAD
        try:
            self.handle(message)
        except Exception as error:
            self.report(error)


def start_player(player):
    if player.is_ready():
        # ast-grep-ignore: no-direct-play  # BAD
        player.play()


def window_title(document):
    return document.name.upper()  # type: ignore  # BAD


def test_window_opens(qtbot):
    from app.window import *  #noqa  # BAD

    window = MainWindow()
    qtbot.addWidget(window)
    assert window.isVisible() == False  # NOQA  # BAD


def main():
    app = QApplication(sys.argv)
    settings = {
        "theme": "dark",
        "size": app.font().pointSize(),  # ty: ignore[unresolved-attribute]  # BAD
    }
    return settings
