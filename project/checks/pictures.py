"""Saves a picture of every screen, light, dark and with the largest text for on a TV, without opening a window.

    python3 checks/pictures.py
    python3 checks/pictures.py settings     only screens that start with "settings", and what the rules say about them (Mac)
"""

import json
import re
import shutil
import sys
from pathlib import Path

import computer
from found import run_tool
from go import git, link_packages, main_copy

VERSION = re.compile(r"(-\d+|-tv)?-(light|dark)\.png$")


def draw(kit: Path, copy: Path, folder: Path, only: str = "") -> None:
    """Draws the screens of a copy, with the tools of the main copy."""
    folder.mkdir(parents=True, exist_ok=True)
    screens = copy / "tests/screens"
    python = str(computer.python(kit))
    commands = []
    if list(screens.glob("*.py")):
        commands.append([python, str(kit / "checks/python/look.py"), "--root", str(copy), "--pictures", str(folder), "--only", only])
    if list(screens.glob("*.json")):
        link_packages(kit, copy)
        commands.append([python, str(kit / "checks/web_checks.py"), str(folder)])
    for command in commands:
        run_tool(command, copy, (0,))


def measure(kit: Path, copy: Path, only: str) -> list[str]:
    command = [str(computer.python(kit)), str(kit / "checks/python/look.py"), "--root", str(copy), "--only", only]
    return [f"{screen}: {detail} ({rule})" for screen, rule, detail in json.loads(run_tool(command, copy, (0,)).stdout)]


def compare(before: Path, after: Path) -> list[str]:
    """One line for each screen that looks different. The pictures that didn't change are deleted."""
    different = {}
    for name in sorted({picture.name for folder in (before, after) for picture in folder.glob("*.png")}):
        old, new = before / name, after / name
        if old.exists() and new.exists() and old.read_bytes() == new.read_bytes():
            old.unlink()
            new.unlink()
        else:
            different.setdefault(VERSION.sub("", name), []).append((old, new))
    return [describe(screen, pairs) for screen, pairs in different.items()]


def describe(screen: str, pairs: list[tuple[Path, Path]]) -> str:
    old, new = pairs[-1]
    more = f" ({len(pairs)} pictures, this is one)" if len(pairs) > 1 else ""
    if not old.exists():
        return f"- {screen} is new: {new}{more}"
    if not new.exists():
        return f"- {screen} is gone. It was: {old}{more}"
    return f"- {screen} changed: {old} is now {new}{more}"


def changed(kit: Path, main: Path, merged: Path) -> list[str]:
    """What the person would see change. Main is what they approved before."""
    folder = kit / "pictures/merge"
    shutil.rmtree(folder, ignore_errors=True)
    draw(kit, main, folder / "before")
    draw(kit, merged, folder / "after")
    return compare(folder / "before", folder / "after")


def main() -> int:
    here = Path(git("rev-parse", "--show-toplevel"))
    folder = here / "pictures"
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    draw(main_copy(here), here, folder, only)
    print("\n".join(str(picture) for picture in sorted(folder.glob(f"{only}*.png"))) or f'No screen starts with "{only}".')
    if only and list((here / "tests/screens").glob("*.py")):
        print("\n".join(measure(main_copy(here), here, only)) or "The rules found nothing here.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
