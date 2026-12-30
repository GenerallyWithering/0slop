import os  # noqa: F401  # BAD
import sys  # NOQA  # BAD

# pylint: disable=too-many-lines  # BAD


def size(path) -> int:
    return path.name  # type: ignore  # BAD


def name(path) -> str:
    return path.size  # pyright: ignore[reportReturnType]  # BAD
