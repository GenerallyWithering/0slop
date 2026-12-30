"""Measures the contrast of what is really drawn on a screen. look.py uses it, after it hides Python."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from functools import cache

from PyQt6.QtCore import QPoint, QRect
from PyQt6.QtGui import QColor, QImage, QPainter, QRegion
from PyQt6.QtWidgets import QWidget

ZOOM = 4
# In bytes. A pixel has 4.
PIECE = 256


def brightness(color: QColor) -> float:
    """https://www.w3.org/TR/WCAG22/#dfn-relative-luminance"""
    parts = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in color.getRgbF()[:3]]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


@cache
def contrast_of(one: int, other: int) -> float:
    return contrast(QColor(one), QColor(other))


def contrast(one: QColor, other: QColor) -> float:
    light, dark = sorted((brightness(one), brightness(other)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def pixels(window: QWidget, area: QRect) -> bytes:
    """Drawn larger, so thin letters reach their real color."""
    image = QImage(area.size() * ZOOM, QImage.Format.Format_RGB32)
    image.setDevicePixelRatio(ZOOM)
    image.fill(window.palette().window().color())
    painter = QPainter(image)
    window.render(painter, QPoint(), QRegion(area))
    painter.end()
    return bytes(image.constBits().asarray(image.sizeInBytes()))


def with_and_without(window: QWidget, widget: QWidget, empty: Callable[[], None], back: Callable[[], None]) -> tuple[bytes, bytes]:
    """The same place with and without the words or the icon."""
    area = QRect(widget.mapTo(window, QPoint()), widget.size()).intersected(window.rect())
    if area.isEmpty():
        return b"", b""
    drawn = pixels(window, area)
    was_blocked = widget.blockSignals(True)
    empty()
    behind = pixels(window, area)
    back()
    widget.blockSignals(was_blocked)
    return drawn, behind


def best_contrast(drawn: bytes, behind: bytes) -> float | None:
    """The highest contrast between the words and what is behind them. Most of a widget is empty, so equal pieces are skipped."""
    changed = set()
    for start in range(0, len(drawn), PIECE):
        one, other = drawn[start : start + PIECE], behind[start : start + PIECE]
        if one != other:
            changed.update(zip(memoryview(one).cast("I"), memoryview(other).cast("I"), strict=True))
    return max((contrast_of(one, other) for one, other in changed if one != other), default=None)


def color_behind(behind: bytes) -> QColor:
    """The one that covers most of it."""
    return QColor(Counter(memoryview(behind).cast("I")).most_common(1)[0][0])
