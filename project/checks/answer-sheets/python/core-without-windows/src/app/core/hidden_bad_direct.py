from pathlib import Path

import PyQt6.QtWidgets as qtw  # BAD
from PyQt6 import QtCore  # BAD
from PyQt6.QtCore import QSettings, QStandardPaths  # BAD


def data_folder() -> Path:
    kind = QStandardPaths.StandardLocation.AppDataLocation
    return Path(QStandardPaths.writableLocation(kind))


def remember(path: Path) -> None:
    QSettings().setValue("last", str(path))


def now() -> str:
    return QtCore.QDateTime.currentDateTime().toString()


def app_is_running() -> bool:
    return qtw.QApplication.instance() is not None
