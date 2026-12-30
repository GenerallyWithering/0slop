from __future__ import annotations

from PyQt6.QtWidgets import QLabel

from APP.ui import style


class Title(QLabel):
    """The largest words on a screen. They follow the font and text size from the settings."""

    def __init__(self, words: str) -> None:
        super().__init__(words)
        self.follow_look()
        style.changes.happened.connect(self.follow_look)

    def follow_look(self) -> None:
        self.setFont(style.text_font(style.TITLE_POINTS, bold=True))
