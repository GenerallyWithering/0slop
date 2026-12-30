import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Song:
    title: str
    seconds: int
    album: str | None = None


def load_songs(path: Path):  # BAD
    return [Song(line, 0) for line in path.read_text().splitlines()]


def scale(value, factor: float) -> float:  # BAD
    return float(value) * factor


def log_all(prefix: str, *parts) -> None:  # BAD
    print(prefix, *parts)


async def fetch_cover(song: Song):  # BAD
    return song.album


class Library:
    def __init__(self, folder) -> None:  # BAD
        self.folder = Path(folder)
        self.songs: list[Song] = []

    @property
    def count(self):  # BAD
        return len(self.songs)

    def total(self) -> int:
        return sum(song.seconds / 60 for song in self.songs)  # BAD

    def first(self) -> Song:
        return next(iter(self.songs), None)  # BAD


def track_number(name: str) -> int:
    match = re.match(r"\d+", name)
    return int(match.group())  # BAD


def album_letter(song: Song) -> str:
    return song.album.upper()[:1]  # BAD


def label(song: Song) -> int:
    return f"{song.title} ({song.seconds}s)"  # BAD


def play_count(counts: dict[str, int], title: str) -> int:
    return counts.get(title)  # BAD


def shortest(songs: list[Song]) -> Song:
    return Song("Silence", "0") if not songs else songs[0]  # BAD


def titles(songs: list[Song]) -> Iterator[str]:
    def clean(text: str):  # BAD
        return text.strip()

    for song in songs:
        yield clean(song.title)


def rename(song: Song) -> None:
    song.title = None  # BAD
