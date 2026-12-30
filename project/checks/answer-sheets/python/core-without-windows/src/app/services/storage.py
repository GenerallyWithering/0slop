from pathlib import Path


def write(name: str, text: str) -> None:
    (Path.home() / name).write_text(text)
