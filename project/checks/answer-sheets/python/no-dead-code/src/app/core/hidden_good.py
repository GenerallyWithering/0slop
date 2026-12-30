"""Songs, with a small public part listed in __all__."""

from collections.abc import Callable
from html.parser import HTMLParser

__all__ = ["FORMATS", "Song", "read_title", "song_from_line"]


class Song:
    def __init__(self, title: str, seconds: int) -> None:
        self.title = title
        self.seconds = seconds

    def __lt__(self, other: "Song") -> bool:
        return self.title < other.title


def song_from_line(line: str) -> Song:
    title, _, seconds = line.partition(";")
    return Song(title, int(seconds or 0))


class TitleParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.inside = False
        self.title = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.inside = tag == "title"

    def handle_data(self, data: str) -> None:
        if self.inside:
            self.title += data


def read_title(page: str) -> str:
    parser = TitleParser()
    parser.feed(page)
    return parser.title


def as_csv(song: Song) -> str:
    return f"{song.title},{song.seconds}"


def as_text(song: Song) -> str:
    return song.title


FORMATS: dict[str, Callable[[Song], str]] = {"csv": as_csv, "txt": as_text}
