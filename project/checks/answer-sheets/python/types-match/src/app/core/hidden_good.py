import re
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import wraps
from pathlib import Path
from typing import Literal, Protocol, Self, TypedDict, overload

type Row = tuple[str, int]


class Options(TypedDict, total=False):
    title: str
    limit: int


class Store(Protocol):
    def read(self, name: str) -> bytes: ...


@dataclass
class Note:
    title: str
    text: str = ""
    parent: "Note | None" = None
    tags: list[str] = field(default_factory=list)

    @classmethod
    def empty(cls) -> Self:
        return cls("Untitled")

    @property
    def words(self) -> int:
        return len(self.text.split())

    def depth(self) -> int:
        depth = 0
        note = self
        while note.parent is not None:
            note = note.parent
            depth += 1
        return depth


def note_number(name: str) -> int | None:
    if (match := re.search(r"\d+", name)) is None:
        return None
    return int(match.group())


def parent_title(note: Note) -> str:
    return note.parent.title if note.parent else ""


def average(numbers: Sequence[float]) -> float:
    if not numbers:
        return 0
    return sum(numbers) / len(numbers)


def by_length(notes: list[Note]) -> list[Note]:
    return sorted(notes, key=lambda note: note.words)


def first[T](items: Sequence[T], default: T) -> T:
    return items[0] if items else default


@overload
def read(path: Path, mode: Literal["text"]) -> str: ...
@overload
def read(path: Path, mode: Literal["bytes"]) -> bytes: ...
def read(path: Path, mode: Literal["text", "bytes"]) -> str | bytes:
    return path.read_text() if mode == "text" else path.read_bytes()


def logged[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    @wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        print("Calling", function)
        return function(*args, **kwargs)

    return wrapper


@logged
def count(rows: list[Row]) -> int:
    return sum(number for _, number in rows)


@contextmanager
def opened(path: Path) -> Iterator[list[str]]:
    lines = path.read_text().splitlines()
    yield lines
    path.write_text("\n".join(lines))


def limit(options: Options) -> int:
    return options.get("limit", 20)


def load(store: Store, name: str) -> str:
    return store.read(name).decode()


def total(rows: list[Row]) -> int:
    return count(rows) + True
