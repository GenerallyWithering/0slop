import asyncio
import contextlib
import json
import logging
import sqlite3
from contextlib import suppress

import pytest
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QMessageBox, QWidget

log = logging.getLogger(__name__)


class LibraryError(Exception):
    pass


def open_library(path):
    try:
        return sqlite3.connect(path)
    except sqlite3.OperationalError as error:
        raise LibraryError(f"Cannot open {path}") from error


class SettingsPage(QWidget):
    def save(self):
        try:
            self.path.write_text(json.dumps(self.values))
        except OSError as error:
            QMessageBox.warning(self, "Settings not saved", str(error))


class DownloadWorker(QThread):
    failed = pyqtSignal(str)
    done = pyqtSignal()

    def run(self):
        try:
            self.download()
        except Exception as error:
            self.failed.emit(str(error))
        else:
            self.done.emit()


def remove_cache(path):
    with contextlib.suppress(FileNotFoundError):
        path.unlink()


async def stop_task(task):
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


def import_files(library, paths):
    problems = []
    for path in paths:
        try:
            library.add(path)
        except (OSError, ValueError) as error:
            problems.append((path, error))
            continue
    return problems


def run_plugins(plugins):
    for plugin in plugins:
        try:
            plugin.start()
        except Exception:
            log.exception("Plugin %s failed to start", plugin.name)


def replace_rows(connection, rows):
    try:
        connection.executemany("INSERT INTO songs VALUES (?, ?)", rows)
    except sqlite3.Error:
        connection.rollback()
        raise
    connection.commit()


def thumbnail_for(path, cache):
    try:
        return cache[path]
    except KeyError:
        cache[path] = render_thumbnail(path)
        return cache[path]


def test_missing_library_is_reported(tmp_path):
    with pytest.raises(LibraryError):
        open_library(tmp_path / "missing" / "library.db")
