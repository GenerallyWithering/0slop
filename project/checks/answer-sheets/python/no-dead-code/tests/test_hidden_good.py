import pytest

from app.core.hidden_good import FORMATS, song_from_line


@pytest.fixture(name="line")
def make_line():
    return "Air;40"


def test_csv(song):
    assert FORMATS["csv"](song) == "Blue,12"


class TestLines:
    def test_seconds(self, line):
        assert song_from_line(line).seconds == 40
