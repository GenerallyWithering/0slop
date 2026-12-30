"""Windows for people on the couch. The bad ones look fine with normal text."""

from PyQt6.QtWidgets import QApplication, QCheckBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget


def larger() -> float:
    return QApplication.font().pointSizeF() / 13


def column(*words: str, space: int) -> QWidget:
    made = QWidget()
    parts = QVBoxLayout(made)
    parts.setSpacing(space)
    for one in words:
        parts.addWidget(QLabel(one))
    return made


def space_stays() -> QWidget:
    return column("Green tea", "Three minutes", space=16)


def rows_stay() -> QWidget:
    made = QWidget()
    form = QFormLayout(made)
    form.setVerticalSpacing(12)
    for name in ("Name", "Minutes"):
        field = QLineEdit()
        field.setAccessibleName(name)
        form.addRow(name, field)
    return made


def words_stay() -> QWidget:
    made = column("Green tea", "Three minutes", space=round(16 * larger()))
    note = QLabel("Last used on Monday")
    note.setStyleSheet("font-size: 13pt")
    layout = made.layout()
    assert layout
    layout.addWidget(note)
    return made


def too_wide() -> QWidget:
    made = QWidget()
    row = QHBoxLayout(made)
    row.setSpacing(round(8 * larger()))
    for number in range(9):
        row.addWidget(QPushButton(f"Tea number {number}"))
    return made


def grows() -> QWidget:
    return column("Green tea", "Three minutes", space=round(16 * larger()))


def one_part() -> QWidget:
    return column("Nothing here yet", space=16)


def grows_in_a_row() -> QWidget:
    made = QWidget()
    row = QHBoxLayout(made)
    row.setSpacing(round(8 * larger()))
    row.addWidget(QCheckBox("Sound"))
    row.addWidget(QPushButton("Start"))
    return made


BAD = {
    "space_stays": (space_stays, "ui-parents"),
    "rows_stay": (rows_stay, "ui-parents"),
    "words_stay": (words_stay, "ui-parents"),
    "too_wide": (too_wide, "ui-parents"),
}
GOOD = {"grows": grows, "one_part": one_part, "grows_in_a_row": grows_in_a_row}
