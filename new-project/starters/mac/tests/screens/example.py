"""What finished looks like in this app: "example" in pictures/. New screens get compared with it.

Take this file out once the app has a screen of its own that looks this good, and name that one in docs/design.md.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from APP.ui import style
from APP.ui.parts import Bars, Card, MainButton, Number, Places, Words
from APP.ui.title import Title

ALL_SAME = 1


def late() -> Card:
    card = Card()
    card.column.addWidget(Words("Internet is late", bold=True, color=style.words))
    card.column.addWidget(Words("Was due December 25"))
    card.column.addStretch()
    card.column.addWidget(MainButton("Mark as paid"), alignment=Qt.AlignmentFlag.AlignLeft)
    return card


def finished() -> QWidget:
    page = QWidget()
    page.resize(900, 520)
    across = QHBoxLayout(page)
    style.room(across, around=style.SPACE_M, between=style.SPACE_L)
    across.addWidget(Places("Months", ["December", "November", "October", "September"]))
    column = QVBoxLayout()
    style.room(column)
    column.addWidget(Title("December"))
    numbers = QHBoxLayout()
    style.room(numbers)
    numbers.addWidget(Number("Paid", "€1,240", "9 of 12 bills", color=lambda: style.on_card(style.GOOD)), ALL_SAME)
    numbers.addWidget(Number("Still open", "€310", "due Friday"), ALL_SAME)
    numbers.addWidget(Number("Late", "€85", "4 days late", color=style.bad), ALL_SAME)
    column.addLayout(numbers)
    below = QHBoxLayout()
    style.room(below)
    weeks = Card()
    weeks.column.addWidget(Words("Paid each week, in €", bold=True, color=style.words))
    weeks.column.addWidget(Bars({"Dec 1": 420, "8": 180, "15": 515, "22": 125}), 1)
    below.addWidget(weeks, 2)
    below.addWidget(late(), 1)
    column.addLayout(below, 1)
    across.addLayout(column, 1)
    return page


SCREENS = {"finished": finished}
