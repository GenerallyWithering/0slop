"""Colors people pick for their own tags are data, not the look of the app."""

DEFAULT_TAGS = {"urgent": "#ff3b30", "later": "#8e8e93"}


def is_color(text: str) -> bool:
    return len(text) == 7 and text.startswith("#")
