"""Turns a drawn screen into a picture, so a look is something you see and not something you read about.

    python3 checks/sketch.py docs/looks/trips.html              makes docs/looks/trips.png
    python3 checks/sketch.py --size 1200x800 a.html b.html      another window size

It uses a browser that is already on this computer, without a window. Every page has all its colors and words in itself.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import computer

LONGEST = 60
SIZE = "1000x700"
HOME = Path.home()
# Playwright's own small browser first: it is quick, and nothing shows up on the screen.
SMALL = computer.browser_downloads(HOME)
INSTALLED = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    str(HOME / "AppData/Local/Google/Chrome/Application/chrome.exe"),
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe",
)
NAMES = ("google-chrome", "chromium", "chromium-browser", "microsoft-edge")


def browsers() -> list[str]:
    folders = [Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"])] if "PLAYWRIGHT_BROWSERS_PATH" in os.environ else [SMALL]
    found = [str(file) for folder in folders for file in sorted(folder.glob("chromium_headless_shell-*/*/*headless*shell*"), reverse=True)]
    found = [name for name in found if Path(name).suffix in ("", ".exe")]
    return [*found, *(name for name in INSTALLED if Path(name).exists()), *filter(None, map(shutil.which, NAMES))]


def draw(browser: str, page: Path, size: str) -> bool:
    picture = page.with_suffix(".png").resolve()
    picture.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        command = [browser, "--headless", "--no-first-run", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2"]
        command += [f"--user-data-dir={folder}", f"--window-size={size.replace('x', ',')}", f"--screenshot={picture}", page.resolve().as_uri()]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            command.insert(1, "--no-sandbox")
        try:
            subprocess.run(command, capture_output=True, timeout=LONGEST, check=False)
        except (subprocess.TimeoutExpired, OSError):
            return False
    return picture.exists()


def main(words: list[str]) -> int:
    size = SIZE
    if words[:1] == ["--size"] and len(words) > 1:
        size, words = words[1], words[2:]
    pages = [Path(word) for word in words]
    missing = [str(page) for page in pages if not page.is_file()]
    if not pages or missing:
        print(f"These pages aren't there: {', '.join(missing)}" if missing else "Say which page to draw, like docs/looks/trips.html.")
        return 1
    known = browsers()
    for page in pages:
        if not any(draw(browser, page, size) for browser in known):
            print("No browser here could draw this. Show the page itself, or a plain text sketch, and say so.")
            return 1
        print(page.with_suffix(".png"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
