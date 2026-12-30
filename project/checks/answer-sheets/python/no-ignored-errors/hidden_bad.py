import asyncio
import contextlib
import json
import shutil
from contextlib import suppress

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QMainWindow


class LibraryWindow(QMainWindow):
    def closeEvent(self, event):
        try:
            self.database.commit()
            self.database.close()
        except:  # BAD
            ...
        event.accept()


class ImportWorker(QThread):
    imported = pyqtSignal(str)

    def run(self):
        for path in self.paths:
            try:
                self.library.add(path)
            except Exception:  # BAD
                continue
            self.imported.emit(str(path))


def move_library(old, new):
    with contextlib.suppress(Exception):  # BAD
        shutil.move(old, new)


async def sync_notes(client, notes):
    async with client.session() as session:
        for note in notes:
            with suppress(BaseException):  # BAD
                await session.upload(note)


def export_report(report, target):
    try:
        report.render(target)
    except (OSError, ValueError) as error:  # BAD
        _ = error


def write_backup(source, folder):
    try:
        shutil.copy2(source, folder / source.name)
    except PermissionError as error:
        raise RuntimeError(f"Cannot write to {folder}") from error
    except Exception:  # BAD
        return None
    return folder / source.name


def test_player_stops(player):
    player.play("song.mp3")
    try:
        player.stop()
        assert player.position() == 0
    except AssertionError:  # BAD
        pass
