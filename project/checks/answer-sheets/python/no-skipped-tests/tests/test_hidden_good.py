import re
import sys

import pytest

from app.core.hidden_good import Player, skip, skip_if_short

SKIPPED_TEST = re.compile(r"@pytest\.mark\.skip|pytest\.skip\(")


@pytest.fixture(params=["mp3", "flac"])
def player(request):
    return Player(["intro." + request.param, "song." + request.param])


def test_skip(player):
    player.skip()
    assert player.position == 1


@pytest.mark.parametrize("skip_silence", [True, False], ids=["skip", "keep"])
def test_silence(player, skip_silence):
    player.play(skip=skip_silence)
    assert player.skipped is skip_silence


@pytest.mark.slow
@pytest.mark.usefixtures("player")
def test_skip_function_moves_two():
    queue = ["a", "b", "c"]
    assert skip(queue, 2) == ["c"]


# Songs under ten seconds are left out, so the skip count includes them.
def test_short_songs():
    assert skip_if_short([3, 40]) == [40]


def test_finds_marker_in_source():
    source = """
@pytest.mark.skip
def test_old(): ...
"""
    assert SKIPPED_TEST.search(source)


@pytest.mark.parametrize(
    ("reason", "expected"),
    [
        pytest.param("skip", 0, id="skip"),
        pytest.param("xfail", 1, id="xfail", marks=pytest.mark.slow),
    ],
)
def test_reason(reason, expected):
    assert Player.reason_code(reason) == expected


def test_shortcut_uses_command_key_on_mac(monkeypatch, player):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert player.shortcut("skip") == "Meta+Right"


def test_skip_past_end_raises(player):
    with pytest.raises(IndexError, match="nothing to skip"):
        player.skip(99)
