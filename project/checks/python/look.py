"""Opens every screen without showing it, and measures it against the UI rules.

    python checks/python/look.py --root <copy of the project>
    python checks/python/look.py --root <copy of the project> --pictures <folder>    only saves pictures, also of the TV

It reads SCREENS from every file in tests/screens/, like {"empty": SettingsWindow, ...}. It prints what it found as JSON.
"""

from __future__ import annotations

import argparse
import faulthandler
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import IO

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import computer
import quiet

quiet.no_crash_window()
quiet.no_dock_icon()
# Only "cocoa" draws the real Mac look, and "windows" the real one of Windows. Nothing is ever shown.
os.environ["QT_QPA_PLATFORM"] = {"darwin": "cocoa", "win32": "windows"}.get(sys.platform, "offscreen")
os.environ["QT_MAC_DISABLE_FOREGROUND_APPLICATION_TRANSFORM"] = "1"


def own_place() -> tuple[IO, Path]:
    """A lock, and a pretend home folder that nobody else uses now. A few can measure at once, on at most half of the computer.

    Pictures only use the first home. It always has the same name, so a screen that shows it doesn't look changed each time.
    """
    folder = Path(tempfile.gettempdir())
    drawing = any(word.startswith("--pictures") for word in sys.argv)
    ends = [""] if drawing else ["-4", "-3", "-2", ""][-max(1, min(4, (os.cpu_count() or 2) // 2)):]
    held = [(folder / f"0slop-picture{end}.lock").open("w") for end in ends]
    free = next((number for number, file in enumerate(held) if computer.lock(file, wait=False)), None)
    if free is None:
        free = os.getpid() % len(held)
        computer.lock(held[free])
    return held[free], folder / f"0slop-home{ends[free]}"


# A screen may load or save when it opens. It gets a pretend home folder, so it never touches real data.
HELD, HOME = own_place()
shutil.rmtree(HOME, ignore_errors=True)
HOME.mkdir()
os.environ.update(computer.pretend_home(str(HOME)))
quiet.own_settings(str(HOME))

from colors import best_contrast, color_behind, contrast, with_and_without
from PyQt6.QtCore import QCoreApplication, QEvent, QPoint, QRect, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPalette, QTextDocument
from PyQt6.QtWidgets import (
    QAbstractButton,
    QAbstractScrollArea,
    QAbstractSlider,
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollBar,
    QTabBar,
    QTextEdit,
    QToolButton,
    QWidget,
)

SMALLEST_CLICK = 20
SMALLEST_TEXT = 10
NORMAL_TEXT = 13
# A point is larger on Windows: 9.75 points there are as large as 13 on a Mac. Every size below is a Mac's.
POINT = 0.75 if computer.WINDOWS else 1
LARGE_TEXT, LARGE_BOLD_TEXT = 18, 14
CONTRAST, LARGE_CONTRAST = 4.5, 3.0
MOST_TEXT_SIZES = 3
LONGEST_LINE = 90
LARGEST_WINDOW = QSize(1920, 1080)
# A laptop that shows its screen on a TV, with the largest text. Apple's TV text is 29 on a screen of 1920, so 22 here.
TV, TV_SCREEN, TV_TEXT = "largest text", QSize(1440, 820), 22
GROWS = 1.3
# A Mac draws its own buttons and lists at a fixed height, and cuts larger words off.
LARGEST_IN_MAC_CONTROL = 15
LONGEST_LOOK = 60
DESTROYS = re.compile(r"&?(delete|remove|erase|clear|discard|reset|uninstall)\b", re.IGNORECASE)
WORD = re.compile(r"\w")

Found = tuple[str, str]
TEXT_WIDGETS = (QLabel, QAbstractButton, QLineEdit, QPlainTextEdit, QTextEdit)
CLICK_WIDGETS = (QAbstractButton, QComboBox, QLineEdit, QAbstractSlider)


def text_of(widget: QWidget) -> str:
    if isinstance(widget, QPlainTextEdit | QTextEdit):
        return widget.toPlainText()
    return widget.text() if isinstance(widget, QLabel | QAbstractButton | QLineEdit) else ""


def named(widget: QWidget) -> str:
    words = plain(text_of(widget)) or widget.accessibleName() or widget.toolTip() or widget.objectName()
    return f'{type(widget).__name__} "{words[:40]}"' if words else type(widget).__name__


def plain(text: str) -> str:
    if not Qt.mightBeRichText(text):
        return text
    document = QTextDocument()
    document.setHtml(text)
    return document.toPlainText()


def on_screen(window: QWidget) -> list[QWidget]:
    """Everything a person would see. Qt's own parts, like the arrows of a number box, don't count."""
    seen = [widget for widget in window.findChildren(QWidget) if widget.isVisibleTo(window) and not widget.isWindow()]
    return [widget for widget in seen if not is_qt_part(widget)]


def is_qt_part(widget: QWidget) -> bool:
    inside = isinstance(widget.parentWidget(), QAbstractSpinBox | QComboBox | QLineEdit | QTabBar)
    return inside or isinstance(widget, QScrollBar) or widget.objectName().startswith("qt_")


# ---------- contrast


def set_words(widget: QWidget, words: str) -> None:
    if isinstance(widget, QPlainTextEdit | QTextEdit):
        widget.setPlainText(words)
    else:
        widget.setText(words)


def points(font: QFont) -> float:
    """On a Mac a pixel and a point are the same size."""
    return font.pointSizeF() / POINT if font.pointSizeF() > 0 else font.pixelSize()


def is_large(font: QFont) -> bool:
    size = points(font)
    return size >= LARGE_TEXT or (size >= LARGE_BOLD_TEXT and font.weight() >= QFont.Weight.Bold)


def rich_parts(text: str, font: QFont) -> Iterator[tuple[str, QFont, QColor | None, QColor | None]]:
    """Each piece of a label that has its own look, with its text color and background."""
    document = QTextDocument()
    document.setDefaultFont(font)
    document.setHtml(text)
    block = document.begin()
    while block.isValid():
        pieces = block.begin()
        while not pieces.atEnd():
            piece = pieces.fragment()
            look = piece.charFormat()
            front = look.foreground().color() if look.foreground().style() != Qt.BrushStyle.NoBrush else None
            back = look.background().color() if look.background().style() != Qt.BrushStyle.NoBrush else None
            yield piece.text(), look.font().resolve(font), front, back
            pieces += 1
        block = block.next()


def low_contrast(window: QWidget, widget: QWidget) -> Iterator[Found]:
    if not widget.isEnabled():
        return
    words = text_of(widget)
    if words.strip():
        drawn, behind = with_and_without(window, widget, lambda: set_words(widget, ""), lambda: set_words(widget, words))
        needed = LARGE_CONTRAST if is_large(widget.font()) else CONTRAST
        if isinstance(widget, QLabel) and Qt.mightBeRichText(words) and drawn:
            around = color_behind(behind)
            for part, font, front, back in rich_parts(words, widget.font()):
                needed = LARGE_CONTRAST if is_large(font) else CONTRAST
                measured = contrast(front, back or around) if front else None
                if part.strip() and measured is not None and measured < needed:
                    yield "ui-contrast", f'"{part[:40]}" has {measured:.1f} to 1. It needs {needed} to 1.'
            return
        measured = best_contrast(drawn, behind)
        if measured is not None and measured < needed:
            yield "ui-contrast", f"{named(widget)} has {measured:.1f} to 1. It needs {needed} to 1."
    elif isinstance(widget, QAbstractButton) and not widget.icon().isNull():
        icon = widget.icon()
        measured = best_contrast(*with_and_without(window, widget, lambda: widget.setIcon(QIcon()), lambda: widget.setIcon(icon)))
        if measured is not None and measured < LARGE_CONTRAST:
            yield "ui-contrast", f"The icon of {named(widget)} has {measured:.1f} to 1. It needs {LARGE_CONTRAST} to 1."


# ---------- the other rules


def too_small_to_click(widget: QWidget) -> Iterator[Found]:
    # The words of a checkbox can be clicked too, so only one without words is really small.
    if isinstance(widget, QCheckBox | QRadioButton) and widget.text():
        return
    size = min(widget.width(), widget.height())
    if isinstance(widget, CLICK_WIDGETS) and size < SMALLEST_CLICK:
        yield "ui-click-size", f"{named(widget)} is {widget.width()} by {widget.height()}. It needs at least {SMALLEST_CLICK} each way."


def without_name(widget: QWidget) -> Iterator[Found]:
    if isinstance(widget, QAbstractButton) and not any(map(WORD.search, (widget.text(), widget.accessibleName(), widget.toolTip()))):
        yield "ui-names", f"{named(widget)} has no words."


def main_buttons(widgets: list[QWidget]) -> Iterator[Found]:
    main = [widget for widget in widgets if isinstance(widget, QPushButton) and widget.isDefault()]
    if len(main) > 1:
        yield "ui-one-main-button", "These all stand out: " + ", ".join(map(named, main))
    for button in main:
        if DESTROYS.match(button.text()):
            yield "ui-one-main-button", f"{named(button)} is the main button, but it destroys something."


def fonts_of(widget: QWidget) -> list[tuple[str, QFont]]:
    words = text_of(widget)
    if isinstance(widget, QLabel) and Qt.mightBeRichText(words):
        return [(part, font) for part, font, _, _ in rich_parts(words, widget.font()) if part.strip()]
    return [(words, widget.font())] if words.strip() else []


def hard_to_read(widget: QWidget) -> Iterator[Found]:
    for words, font in fonts_of(widget):
        size = points(font)
        if size < SMALLEST_TEXT:
            yield "ui-text-size", f'"{words[:40]}" is {size:g} pt. It needs at least {SMALLEST_TEXT}.'
        elif font.weight() < QFont.Weight.Normal:
            yield "ui-text-size", f'"{words[:40]}" uses a thin font.'


def advice(widgets: list[QWidget]) -> Iterator[Found]:
    sizes = {round(points(font)) for widget in widgets for _, font in fonts_of(widget)}
    if len(sizes) > MOST_TEXT_SIZES:
        yield "ui-easy-to-read", f"The screen has {len(sizes)} text sizes: {', '.join(map(str, sorted(sizes)))}."
    for widget in widgets:
        if isinstance(widget, QLabel) and widget.wordWrap():
            line = widget.contentsRect().width() / max(widget.fontMetrics().averageCharWidth(), 1)
            if line > LONGEST_LINE and len(plain(widget.text())) > LONGEST_LINE:
                yield "ui-easy-to-read", f"{named(widget)} has about {line:.0f} characters on a line."


def scrolls(widget: QWidget, window: QWidget) -> bool:
    parent = widget.parentWidget()
    while parent and parent is not window:
        if isinstance(parent, QAbstractScrollArea):
            return True
        parent = parent.parentWidget()
    return False


def shows_words(widget: QWidget) -> bool:
    if isinstance(widget, QToolButton) and not widget.icon().isNull():
        return widget.toolButtonStyle() != Qt.ToolButtonStyle.ToolButtonIconOnly
    return isinstance(widget, QLabel | QAbstractButton) and bool(text_of(widget).strip())


def room_for_words(widget: QLabel | QAbstractButton) -> QSize:
    if isinstance(widget, QLabel):
        return QSize(0, widget.heightForWidth(widget.width())) if widget.wordWrap() else widget.minimumSizeHint()
    return widget.fontMetrics().size(Qt.TextFlag.TextShowMnemonic, widget.text())


def places(window: QWidget) -> dict[QWidget, QRect]:
    """Where each layout put its widgets. A Mac makes the widget itself a bit larger than that, for its shadow."""
    found = {}
    for layout in window.findChildren(QLayout):
        for item in filter(None, map(layout.itemAt, range(layout.count()))):
            if item.widget():
                found[item.widget()] = item.geometry()
    return found


def cut_off(window: QWidget, widgets: list[QWidget]) -> Iterator[Found]:
    leaves = [widget for widget in widgets if isinstance(widget, (*TEXT_WIDGETS, *CLICK_WIDGETS))]
    for widget in leaves:
        if shows_words(widget):
            needed = room_for_words(widget)
            if needed.width() > widget.width() or needed.height() > widget.height():
                yield "ui-cut-off", f"The words of {named(widget)} don't fit."
                continue
        place = QRect(widget.mapTo(window, QPoint()), widget.size())
        if not scrolls(widget, window) and not window.rect().contains(place):
            yield "ui-cut-off", f"{named(widget)} is partly outside the window."
    laid_out = places(window)
    for number, one in enumerate(leaves):
        for other in leaves[number + 1 :]:
            same_parent = one.parentWidget() is other.parentWidget()
            if same_parent and laid_out.get(one, one.geometry()).intersects(laid_out.get(other, other.geometry())):
                yield "ui-cut-off", f"{named(one)} and {named(other)} overlap."


# ---------- people on the couch


def gap(layout: QLayout) -> int:
    return layout.verticalSpacing() if isinstance(layout, QFormLayout | QGridLayout) else layout.spacing()


def gaps(window: QWidget) -> list[tuple[int, str]]:
    """The space between the parts of each layout that has words in more than one of them."""
    found = []
    for layout in window.findChildren(QLayout):
        inside = [item.widget() for item in map(layout.itemAt, range(layout.count())) if item and item.widget()]
        worded = [widget for widget in inside if widget.isVisibleTo(window) and isinstance(widget, (*TEXT_WIDGETS, QComboBox))]
        found.append((gap(layout), named(worded[0]) if len(worded) > 1 else ""))
    return found


def for_the_couch(build: Callable[[], QWidget], use_look: Callable[[str], None]) -> Iterator[Found]:
    use_look("")
    normal = build()
    settle(normal, normal.sizeHint())
    before = gaps(normal)
    use_look(TV)
    large = build()
    widgets = settle(large, large.sizeHint())
    after = gaps(large)
    small = [(words, points(font)) for widget in widgets for words, font in fonts_of(widget) if points(font) < TV_TEXT]
    for words, size in small:
        yield "ui-parents", f'"{words[:40]}" is only {size:g} pt. It needs {TV_TEXT} there.'
    for widget in widgets:
        own = isinstance(widget, QComboBox | QPushButton) and "mac" in widget.style().name().lower()
        if own and points(widget.font()) > LARGEST_IN_MAC_CONTROL:
            yield "ui-parents", f"The Mac draws {named(widget)} at a fixed height, so large words don't fit. Use the Fusion style for large text."
    if len(before) == len(after):
        for (was, _), (now, first) in zip(before, after, strict=True):
            if first and was and now < was * GROWS:
                yield "ui-parents", f"The words grow, but the space around {first} stays {now}, so it looks squished."
    needs = large.minimumSizeHint().expandedTo(large.minimumSize())
    if needs.width() > TV_SCREEN.width() or needs.height() > TV_SCREEN.height():
        yield "ui-parents", f"It needs {needs.width()} by {needs.height()}, and the screen has {TV_SCREEN.width()} by {TV_SCREEN.height()}."
    let_go(normal)
    let_go(large)


def let_go(window: QWidget) -> None:
    """Really removes it. Qt waits for a running app to do that, and every window that stays makes the next look slower."""
    window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def now_at(name: str) -> None:
    """A screen that hangs stops the check, with its name and the line it hangs on."""
    print(f"Looking at {name}", file=sys.stderr, flush=True)
    faulthandler.dump_traceback_later(LONGEST_LOOK, exit=True)


def settle(window: QWidget, size: QSize) -> list[QWidget]:
    window.resize(size)
    window.grab()
    return on_screen(window)


def sizes_and_words(window: QWidget, normal: QSize) -> list[Found]:
    widgets = settle(window, normal)
    found = [item for widget in widgets for item in (*too_small_to_click(widget), *without_name(widget), *hard_to_read(widget))]
    found += [*main_buttons(widgets), *advice(widgets)]
    for size in (normal, window.minimumSizeHint().expandedTo(window.minimumSize()), LARGEST_WINDOW.boundedTo(window.maximumSize())):
        found += cut_off(window, settle(window, size))
    return found


def look_at(build: Callable[[], QWidget], only_colors: bool) -> list[Found]:
    window = build()
    window.ensurePolished()
    normal = window.size() if window.testAttribute(Qt.WidgetAttribute.WA_Resized) else window.sizeHint()
    found = [] if only_colors else sizes_and_words(window, normal)
    widgets = settle(window, normal)
    for layout in window.findChildren(QLayout):
        layout.setEnabled(False)
    for widget in widgets:
        if isinstance(widget, TEXT_WIDGETS):
            found += low_contrast(window, widget)
    let_go(window)
    return list(dict.fromkeys(found))


def start_app() -> QApplication:
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    if sys.platform != "darwin":
        font = app.font()
        font.setPointSizeF(NORMAL_TEXT * POINT)
        app.setFont(font)
    return app


def use(app: QApplication, scheme: Qt.ColorScheme) -> None:
    app.styleHints().setColorScheme(scheme)
    app.processEvents()
    if app.styleHints().colorScheme() != scheme:
        # Hidden Linux screens have no dark mode of their own.
        app.setPalette(QPalette(QColor("#323232" if scheme == Qt.ColorScheme.Dark else "#efefef")))


def load(file: Path):
    spec = importlib.util.spec_from_file_location(file.stem, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def listed(root: Path) -> dict[str, Callable[[], QWidget]]:
    """Every screen in tests/screens/, like settings-empty."""
    files = sorted((root / "tests/screens").glob("*.py"))
    return {f"{file.stem}-{name}": build for file in files for name, build in load(file).SCREENS.items()}


def measure(root: Path, app: QApplication, screens: dict[str, Callable[[], QWidget]], only_colors: bool) -> list[list[str]]:
    """Every screen with the normal look, and with each look in tests/looks.py, such as the largest text."""
    file = root / "tests/looks.py"
    looks = load(file) if file.exists() else None
    if looks:
        looks.start(app)
    found = {}
    for look in ["", *(looks.LOOKS if looks else [])]:
        if looks:
            looks.use(look)
        for name, build in screens.items():
            now_at(name)
            for rule, detail in look_at(build, only_colors):
                found.setdefault((name, rule, detail), []).append(look)
    if looks and TV in looks.LOOKS and not only_colors:
        for name, build in screens.items():
            now_at(name)
            for rule, detail in for_the_couch(build, looks.use):
                found.setdefault((name, rule, detail), []).append("")
    if looks:
        looks.use("")
    # The same problem with other looks is one problem.
    return [[name, rule, detail + ("" if "" in seen else f" Only with {', '.join(seen)}.")] for (name, rule, detail), seen in found.items()]


def pictures_for_the_couch(root: Path, app: QApplication, screens: dict[str, Callable[[], QWidget]], folder: Path) -> None:
    looks = load(root / "tests/looks.py") if (root / "tests/looks.py").exists() else None
    if not looks or TV not in looks.LOOKS:
        return
    use(app, Qt.ColorScheme.Light)
    looks.start(app)
    looks.use(TV)
    for name, build in screens.items():
        now_at(name)
        window = build()
        settle(window, window.sizeHint().boundedTo(TV_SCREEN))
        window.grab().save(str(folder / f"{name}-tv-light.png"))
        let_go(window)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--pictures", type=Path)
    parser.add_argument("--only", default="", help="screens whose name starts with this")
    options = parser.parse_args()
    sys.path[:0] = [str(options.root / "src"), str(options.root)]
    app = start_app()
    screens = {name: build for name, build in listed(options.root).items() if name.startswith(options.only)}
    found = []
    looks = load(options.root / "tests/looks.py") if (options.root / "tests/looks.py").exists() else None
    for scheme in (Qt.ColorScheme.Light, Qt.ColorScheme.Dark):
        use(app, scheme)
        if looks:
            # The pictures show the app's own colors, and not the ones of this computer.
            looks.start(app)
        if not options.pictures:
            # In the dark the colors change, and nothing else does.
            found += measure(options.root, app, screens, only_colors=scheme == Qt.ColorScheme.Dark)
            continue
        for name, build in screens.items():
            now_at(name)
            window = build()
            window.grab().save(str(options.pictures / f"{name}-{scheme.name.lower()}.png"))
            let_go(window)
    if options.pictures:
        pictures_for_the_couch(options.root, app, screens, options.pictures)
    if not options.pictures:
        faulthandler.cancel_dump_traceback_later()
        print(json.dumps([list(item) for item in dict.fromkeys(map(tuple, found))]))


if __name__ == "__main__":
    main()
