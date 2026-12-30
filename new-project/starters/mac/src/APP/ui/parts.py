"""The parts that make a screen look finished: a card, quiet words, a number you see first, the main button, bars, and the list on the left."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QEvent, QModelIndex, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PyQt6.QtWidgets import QFrame, QLabel, QListWidget, QPushButton, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QVBoxLayout

from APP.ui import style

ROUND = 12


class Card(QFrame):
    """Things that belong together, on a surface of their own."""

    def __init__(self, color: Callable[[], QColor] = style.card) -> None:
        super().__init__()
        self.color = color
        self.column = QVBoxLayout(self)
        style.room(self.column, around=style.SPACE_M, between=style.SPACE_S)

    def paintEvent(self, event: QPaintEvent | None) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.color())
        painter.drawRoundedRect(self.rect(), ROUND, ROUND)


class Words(QLabel):
    """Words with a size and color of their own. Both follow the settings, and light or dark mode."""

    def __init__(self, words: str, points: int = style.NORMAL_POINTS, bold: bool = False, color: Callable[[], QColor] = style.quiet) -> None:
        super().__init__(words)
        self.points, self.bold, self.color = points, bold, color
        self.follow_look()
        style.changes.happened.connect(self.follow_look)

    def follow_look(self) -> None:
        self.setFont(style.text_font(self.points, self.bold))
        palette = self.palette()
        palette.setColor(self.foregroundRole(), self.color())
        self.setPalette(palette)

    def changeEvent(self, event: QEvent | None) -> None:
        super().changeEvent(event)
        if event and event.type() == QEvent.Type.ApplicationPaletteChange:
            self.follow_look()


class Number(Card):
    """One number that matters: its name, the number itself, and what it means. Use style.bad for one that needs attention."""

    def __init__(self, name: str, number: str, meaning: str, color: Callable[[], QColor] = style.words) -> None:
        super().__init__()
        self.column.addWidget(Words(name))
        self.column.addWidget(Words(number, style.BIG_POINTS, bold=True, color=color))
        self.column.addWidget(Words(meaning))
        self.column.addStretch()


class MainButton(QPushButton):
    """The one button that stands out. It draws itself, because a Mac makes it gray when the Mac's own color is Graphite."""

    def __init__(self, words: str) -> None:
        super().__init__(words)
        self.setDefault(True)

    def sizeHint(self) -> QSize:
        letter = self.fontMetrics().height()
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 2 * letter, 2 * letter)

    def paintEvent(self, event: QPaintEvent | None) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(1.0 if self.isEnabled() else 0.4)
        painter.setPen(QPen(style.words(), 2) if self.hasFocus() else QPen(Qt.PenStyle.NoPen))
        painter.setBrush(style.accent().darker(115) if self.isDown() or self.underMouse() else style.accent())
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), style.SPACE_S, style.SPACE_S)
        painter.setPen(style.on_accent())
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text())


class Bars(QFrame):
    """A small chart: one bar for each name. Give it only the days or things that have something in them."""

    def __init__(self, bars: dict[str, float]) -> None:
        super().__init__()
        self.bars = bars
        self.setAccessibleName(", ".join(f"{name}: {value:g}" for name, value in bars.items()))

    def sizeHint(self) -> QSize:
        letter = self.fontMetrics().height()
        return QSize(3 * letter * len(self.bars), 5 * letter)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, event: QPaintEvent | None) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        letter = self.fontMetrics().height()
        wide, high = self.width() / max(len(self.bars), 1), self.height() - 3 * letter
        most = max(self.bars.values(), default=0) or 1
        for number, (name, value) in enumerate(self.bars.items()):
            tall = max(high * value / most, 2)
            top = letter * 1.5 + high - tall
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(style.accent())
            painter.drawRoundedRect(QRectF((number + 0.2) * wide, top, 0.6 * wide, tall), 4, 4)
            painter.setPen(style.words())
            painter.drawText(QRectF(number * wide, top - 1.3 * letter, wide, letter), Qt.AlignmentFlag.AlignCenter, f"{value:g}")
            painter.setPen(style.quiet())
            painter.drawText(QRectF(number * wide, self.height() - letter, wide, letter), Qt.AlignmentFlag.AlignCenter, name)


class _Row(QStyledItemDelegate):
    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        letter = option.fontMetrics.height()
        return QSize(option.fontMetrics.horizontalAdvance(str(index.data())) + 2 * letter, 2 * letter)

    def paint(self, painter: QPainter | None, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        if not painter:
            return
        chosen = bool(option.state & QStyle.StateFlag.State_Selected)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(option.font)
        painter.setPen(Qt.PenStyle.NoPen)
        if chosen:
            painter.setBrush(style.accent())
            painter.drawRoundedRect(QRectF(option.rect), style.SPACE_S, style.SPACE_S)
        painter.setPen(style.on_accent() if chosen else style.words())
        inside = option.rect.adjusted(option.fontMetrics.height() // 2, 0, 0, 0)
        painter.drawText(inside, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, str(index.data()))
        painter.restore()


class Places(QListWidget):
    """The list on the left, for an app with more than one page or thing. The one you are looking at is in the accent color."""

    def __init__(self, name: str, places: list[str]) -> None:
        super().__init__()
        self.setAccessibleName(name)
        self.setFrameShape(QListWidget.Shape.NoFrame)
        self.viewport_shows_the_window()
        self.setItemDelegate(_Row(self))
        self.addItems(places)
        self.setCurrentRow(0)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.follow_look()
        style.changes.happened.connect(self.follow_look)

    def viewport_shows_the_window(self) -> None:
        self.setAutoFillBackground(False)
        inside = self.viewport()
        if inside:
            inside.setAutoFillBackground(False)

    def follow_look(self) -> None:
        self.scheduleDelayedItemsLayout()
        self.setFixedWidth(self.sizeHintForColumn(0) + style.SPACE_S)
