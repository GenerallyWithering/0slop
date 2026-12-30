"""Every color, font and distance of the app."""

from PyQt6.QtGui import QColor, QFont

ACCENT = "#2563eb"
MUTED = QColor(110, 110, 115)
DANGER = QColor("#b91c1c")
SPACE = 8
SPACE_LARGE = 20
TITLE_SIZE = 20
SHEET = """
QLabel#title { font-size: 20px; color: #1d1d1f; }
QPushButton { background: rgb(37, 99, 235); padding: 6px 12px; }
"""


def title_font() -> QFont:
    font = QFont("Helvetica Neue", TITLE_SIZE)
    font.setPointSize(22)
    return font
