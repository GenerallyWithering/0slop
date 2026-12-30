import asyncio
import subprocess
import threading
import time
from time import sleep as pause  # BAD

import PyQt6.QtCore as qc
from PyQt6.QtCore import QThread, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QLineEdit, QMainWindow, QWidget


class SearchPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.field = QLineEdit(self)

    def reveal(self):
        self.show()
        QTimer.singleShot(150, self.field.setFocus)  # BAD


class LibraryWindow(QMainWindow):
    def showEvent(self, event):
        super().showEvent(event)
        qc.QTimer.singleShot(0, lambda: self.restore_columns())  # BAD

    def restore_columns(self):
        self.table.horizontalHeader().restoreState(self.saved_state)


def relaunch_helper(path):
    process = subprocess.Popen([str(path), "--serve"])
    time.sleep(2)  # BAD
    return connect_to_helper(process.pid)


class ExportWorker(QThread):
    def run(self):
        self.encoder.start()
        if self.encoder.needs_warmup:
            QThread.msleep(300)  # BAD
        self.encoder.write(self.frames)


async def open_document(session, url):
    session.begin_loading(url)
    await asyncio.sleep(0.5)  # BAD
    return session.document


def reload_after_save(store, view):
    store.save_in_background()
    threading.Timer(1.0, view.reload).start()  # BAD


def test_thumbnail_appears(gallery):
    gallery.load("cat.png")
    QTest.qWait(500)  # BAD
    assert gallery.thumbnail_count() == 1


def test_rename_updates_title(qtbot, window):
    qtbot.addWidget(window)
    window.rename("Budget")
    qtbot.wait(250)  # BAD
    assert window.windowTitle() == "Budget"


def paste_into_front_app(clipboard, text, keyboard):
    clipboard.setText(text)
    pause(0.1)
    keyboard.press("cmd+v")


async def start_player(player):
    player.prepare()
    loop = asyncio.get_running_loop()
    loop.call_later(0.3, player.play)  # BAD
