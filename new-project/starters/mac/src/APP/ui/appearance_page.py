"""Accent color, font and text size. Changes show right away."""

from __future__ import annotations

from collections.abc import Iterable

from PyQt6.QtWidgets import QComboBox, QFormLayout, QLabel, QPushButton, QWidget

from APP.ui import style

NOT_SAVED = "This couldn't be saved, so it goes back when you quit.\nCheck if the disk is full."


class AppearancePage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.accent = self.choice("Accent color", style.ACCENTS)
        self.font_choice = self.choice("Font", style.FONTS)
        self.text_size = self.choice("Text size", style.TEXT_SIZES)
        self.reset = QPushButton("Use the normal look")
        self.reset.clicked.connect(self.put_back)
        self.problem = QLabel(NOT_SAVED)
        self.problem.hide()
        form = QFormLayout(self)
        style.room(form, around=style.SPACE_L)
        form.addRow("Accent color:", self.accent)
        form.addRow("Font:", self.font_choice)
        form.addRow("Text size:", self.text_size)
        form.addRow("", self.reset)
        form.addRow(self.problem)
        self.show_look(style.saved())
        for box in (self.accent, self.font_choice, self.text_size):
            box.currentTextChanged.connect(self.change)

    def choice(self, name: str, options: Iterable[str]) -> QComboBox:
        box = QComboBox()
        box.setAccessibleName(name)
        box.addItems(list(options))
        return box

    def show_look(self, look: style.Look) -> None:
        self.accent.setCurrentText(look.accent)
        self.font_choice.setCurrentText(look.font)
        self.text_size.setCurrentText(look.text_size)

    def change(self) -> None:
        look = style.Look(self.accent.currentText(), self.font_choice.currentText(), self.text_size.currentText())
        style.use(look)
        self.problem.setHidden(style.save(look))

    def put_back(self) -> None:
        self.show_look(style.Look())
