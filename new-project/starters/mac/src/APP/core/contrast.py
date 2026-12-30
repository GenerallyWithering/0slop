"""Makes a color readable on what is behind it. https://www.w3.org/TR/WCAG22/#contrast-minimum"""

from __future__ import annotations

ENOUGH = 4.5
STEP = 0.02

Color = tuple[float, float, float]
BLACK: Color = (0, 0, 0)
WHITE: Color = (1, 1, 1)


def brightness(color: Color) -> float:
    red, green, blue = (part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4 for part in color)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: Color, other: Color) -> float:
    light, dark = sorted((brightness(one), brightness(other)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def best_on(color: Color) -> Color:
    """Black or white words, whichever is easier to read on this color."""
    return max(BLACK, WHITE, key=lambda words: contrast(words, color))


def readable(color: Color, behind: Color) -> Color:
    """The same color, only as much darker or lighter as it needs to be."""
    target = best_on(behind)
    amount = 0.0
    mixed = color
    while contrast(mixed, behind) < ENOUGH and amount < 1:
        amount = min(amount + STEP, 1)
        red, green, blue = (part + (goal - part) * amount for part, goal in zip(color, target, strict=True))
        mixed = (red, green, blue)
    return mixed
