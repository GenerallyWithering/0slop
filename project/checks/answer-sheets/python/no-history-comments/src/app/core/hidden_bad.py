import json
from pathlib import Path


def save(path: Path, values: dict[str, str]) -> None:
    # No longer writes the version number, nobody read it. # BAD
    path.write_text(json.dumps(values))


def load(path: Path) -> dict[str, str]:
    # 2025-11-14 DK: return an empty dict instead of None # BAD
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def folder_size(folder: Path) -> int:
    # Replaced os.walk with rglob. # BAD
    return sum(file.stat().st_size for file in folder.rglob("*") if file.is_file())


# Moved here from utils.py # BAD
def clean_name(name: str) -> str:
    return name.strip().replace("/", "-")
