from collections.abc import Iterator
from pathlib import Path

import pytest
from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication

from APP.ui import style


@pytest.fixture(autouse=True)
def fresh_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """No test sees files that another test saved."""
    monkeypatch.setenv("HOME", str(tmp_path))


@pytest.fixture(scope="session")
def running() -> QApplication:
    app = QApplication([])
    app.setApplicationName("APP_NAME")
    app.setOrganizationName("APP_NAME")
    return app


@pytest.fixture
def app(running: QApplication) -> Iterator[QApplication]:
    """The app with nothing saved and the normal look."""
    QSettings().clear()
    style.start(running)
    yield running
    style.use(style.Look())
