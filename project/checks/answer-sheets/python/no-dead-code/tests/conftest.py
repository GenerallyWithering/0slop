import pytest

from app.core.hidden_good import Song


@pytest.fixture
def song():
    return Song("Blue", 12)


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setenv("QT_LOGGING_RULES", "*=false")


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: takes long")
