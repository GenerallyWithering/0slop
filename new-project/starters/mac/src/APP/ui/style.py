"""Every color, font, text size and space of the app. The Appearance settings change them here."""

from __future__ import annotations

import sys
from dataclasses import dataclass, fields

from PyQt6.QtCore import QObject, QSettings, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPalette
from PyQt6.QtWidgets import QApplication, QFormLayout, QGridLayout, QLayout

from APP.core.contrast import Color, best_on, readable

SPACE_XS, SPACE_S, SPACE_M, SPACE_L, SPACE_XL = 4, 8, 16, 24, 32

ON_WINDOWS = sys.platform == "win32"
SAME_AS_COMPUTER, OWN_FONT = ("Same as your PC", "The PC's own") if ON_WINDOWS else ("Same as your Mac", "The Mac's own")
# Apple's own accent colors, but the blue is deeper, so white words on it can be read:
# https://developer.apple.com/design/human-interface-guidelines/color
ACCENTS = {
    "Blue": "#0b65d8",
    SAME_AS_COMPUTER: "",
    "Purple": "#af52de",
    "Pink": "#ff2d55",
    "Red": "#ff3b30",
    "Orange": "#ff9500",
    "Yellow": "#ffcc00",
    "Green": "#34c759",
    "Gray": "#8e8e93",
}
FAMILIES = ("Calibri", "Verdana", "Georgia") if ON_WINDOWS else ("Avenir Next", "Helvetica Neue", "Georgia")
FONTS = {OWN_FONT: "", **{family: family for family in FAMILIES}}
TEXT_SIZES = {"Small": 0.85, "Normal": 1.0, "Large": 1.35, "Extra large": 2.0}
# A Mac draws its own buttons and lists at a fixed height, so they only fit words up to this size.
LARGEST_IN_MAC_LOOK = 1.1

NORMAL_POINTS, TITLE_POINTS, BIG_POINTS = 13, 20, 30
# A point is larger on Windows, so the same words need fewer.
POINT = 0.75 if ON_WINDOWS else 1.0
# How a card differs from the window in light and dark mode.
ALMOST_WHITE, LIFTED = 0.97, 0.09
GOOD, WARNING, BAD = "#34c759", "#ff9500", "#ff3b30"


@dataclass(frozen=True)
class Look:
    accent: str = "Blue"
    font: str = OWN_FONT
    text_size: str = "Normal"


def saved() -> Look:
    """What was chosen before. A choice that no longer exists becomes the normal one."""
    choices = {"accent": ACCENTS, "font": FONTS, "text_size": TEXT_SIZES}
    stored = {field.name: str(QSettings().value(f"look/{field.name}", field.default)) for field in fields(Look)}
    return Look(**{name: value for name, value in stored.items() if value in choices[name]})


def save(look: Look) -> bool:
    """False when it could not be saved."""
    settings = QSettings()
    for field in fields(look):
        settings.setValue(f"look/{field.name}", getattr(look, field.name))
    settings.sync()
    return settings.status() == QSettings.Status.NoError


class Changes(QObject):
    """Tells widgets with a font or color of their own that the look changed. The others follow by themselves."""

    happened = pyqtSignal()


changes = Changes()


class _Now:
    """The look on screen, and what the computer had before the app changed anything."""

    look = Look()
    family = ""
    accent = QColor()
    controls = ""


def start(app: QApplication) -> None:
    _Now.family = app.font().family()
    _Now.controls = _Now.controls or _name_of_controls()
    _Now.accent = app.palette().color(QPalette.ColorRole.Accent)
    use(saved())


def _name_of_controls() -> str:
    now = QApplication.style()
    return now.name() if now else ""


def _parts(color: QColor) -> Color:
    return color.redF(), color.greenF(), color.blueF()


def use(look: Look) -> None:
    """Changes every open window right away."""
    _Now.look = look
    controls = "fusion" if TEXT_SIZES[look.text_size] > LARGEST_IN_MAC_LOOK else _Now.controls
    if _name_of_controls() != controls:
        QApplication.setStyle(controls)
    QApplication.setFont(text_font(NORMAL_POINTS))
    palette = QApplication.palette()
    chosen = QColor(ACCENTS[look.accent]) if ACCENTS[look.accent] else _Now.accent
    palette.setColor(QPalette.ColorRole.Accent, chosen)
    palette.setColor(QPalette.ColorRole.Highlight, chosen)
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor.fromRgbF(*best_on(_parts(chosen))))
    link = readable(_parts(chosen), _parts(palette.color(QPalette.ColorRole.Window)))
    palette.setColor(QPalette.ColorRole.Link, QColor.fromRgbF(*link))
    QApplication.setPalette(palette)
    changes.happened.emit()


def _behind() -> QColor:
    return QApplication.palette().color(QPalette.ColorRole.Window)


def card() -> QColor:
    """A surface that you can see on the window, also on a Mac's white one."""
    behind = _behind()
    if behind.lightnessF() > ALMOST_WHITE:
        return QColor("#eff0f3")
    if behind.lightnessF() > 0.5:
        return QColor("white")
    parts = (part + (1 - part) * LIFTED for part in _parts(behind))
    return QColor.fromRgbF(*parts)


def accent() -> QColor:
    return QApplication.palette().color(QPalette.ColorRole.Accent)


def on_accent() -> QColor:
    """Words on the accent color."""
    return QColor.fromRgbF(*best_on(_parts(accent())))


def words() -> QColor:
    return QApplication.palette().color(QPalette.ColorRole.WindowText)


def on_card(color: str) -> QColor:
    """GOOD, WARNING or another color, as light or dark as it needs to be to read it on a card."""
    return QColor.fromRgbF(*readable(_parts(QColor(color)), _parts(card())))


def quiet() -> QColor:
    """For words that explain. The number or name next to them is what counts."""
    return on_card("#808080")


def bad() -> QColor:
    return on_card(BAD)


class _Room(QObject):
    def __init__(self, layout: QLayout, around: int, between: int) -> None:
        super().__init__(layout)
        self.layout, self.around, self.between = layout, around, between
        self.follow_look()
        changes.happened.connect(self.follow_look)

    def follow_look(self) -> None:
        larger = max(1.0, TEXT_SIZES[_Now.look.text_size])
        around, between = round(self.around * larger), round(self.between * larger)
        self.layout.setContentsMargins(around, around, around, around)
        if isinstance(self.layout, QFormLayout | QGridLayout):
            self.layout.setVerticalSpacing(between)
            self.layout.setHorizontalSpacing(between)
        else:
            self.layout.setSpacing(between)


def room(layout: QLayout, around: int = 0, between: int = SPACE_M) -> None:
    """Gives a layout space that grows with the text. Otherwise large words look squished."""
    _Room(layout, around, between)


def text_font(points: int, bold: bool = False) -> QFont:
    font = QApplication.font()
    font.setFamily(FONTS[_Now.look.font] or _Now.family or font.family())
    font.setPointSizeF(points * POINT * TEXT_SIZES[_Now.look.text_size])
    font.setBold(bold)
    return font
