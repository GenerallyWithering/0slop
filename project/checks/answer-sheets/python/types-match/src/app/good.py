from pathlib import Path


class Note:
    def __init__(self, path: Path):
        self.path = path

    def text(self) -> str:
        return self.path.read_text()


def length(name: str | None) -> int:
    return len(name) if name else 0
