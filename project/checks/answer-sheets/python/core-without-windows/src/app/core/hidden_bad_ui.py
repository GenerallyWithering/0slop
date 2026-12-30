from pathlib import Path

from app import ui  # BAD
from ..ui import theme  # BAD


def report_colors() -> dict[str, str]:
    return {"accent": theme.ACCENT, "package": ui.__name__}


def replace(source: Path, target: Path) -> None:
    from app.ui.dialogs import ask_to_replace  # BAD

    if ask_to_replace(target.name):
        source.replace(target)
