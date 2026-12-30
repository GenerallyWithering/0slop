import asyncio
import subprocess
import threading
import time
from datetime import datetime

from PyQt6.QtCore import QObject, QProcess, QThread, QTimer
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtTest import QSignalSpy
from PyQt6.QtWidgets import QLabel


class ClockLabel(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.ticker = QTimer(self)
        self.ticker.setInterval(1000)
        self.ticker.timeout.connect(self.show_time)
        self.ticker.start()

    def show_time(self):
        self.setText(datetime.now().strftime("%H:%M:%S"))


class ClipboardWatcher(QObject):
    def __init__(self, pasteboard):
        super().__init__()
        self.pasteboard = pasteboard
        self.last_count = pasteboard.changeCount()
        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self.check_count)
        self.poll_timer.start(500)

    def check_count(self):
        count = self.pasteboard.changeCount()
        if count != self.last_count:
            self.last_count = count
            self.record(QGuiApplication.clipboard().text())


class HelperLauncher(QObject):
    def launch(self, path):
        self.process = QProcess(self)
        self.process.started.connect(self.connect_to_helper)
        self.process.start(str(path))


def load_in_thread(worker, view):
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.finished.connect(view.reload)
    worker.finished.connect(thread.quit)
    thread.start()
    return thread


async def open_document(session, url):
    loaded = asyncio.Event()
    session.on_loaded(loaded.set)
    session.begin_loading(url)
    async with asyncio.timeout(10):
        await loaded.wait()
    return session.document


def start_server(server):
    ready = threading.Event()
    threading.Thread(target=server.serve, args=(ready,), daemon=True).start()
    if not ready.wait(timeout=5):
        raise RuntimeError("The server did not start")


def test_save_emits_signal(qtbot, store):
    with qtbot.waitSignal(store.saved, timeout=2000):
        store.save()
    assert store.is_clean()


def test_import_finishes(importer):
    spy = QSignalSpy(importer.finished)
    importer.start()
    assert spy.wait(3000)


def convert(source, target):
    began = time.perf_counter()
    result = subprocess.run(["afconvert", source, target], check=True, timeout=60)
    return result, time.perf_counter() - began


class PowerMenu:
    def __init__(self, machine, menu):
        self.machine = machine
        menu.addAction("Sleep").triggered.connect(self.put_to_sleep)

    def put_to_sleep(self):
        self.machine.sleep()
