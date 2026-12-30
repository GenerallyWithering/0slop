from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import QLabel, QVBoxLayout

RED = QColor("#ff0000")  # BAD
FONT = QFont("Helvetica", 14)  # BAD
layout = QVBoxLayout()
layout.setSpacing(10)  # BAD
label = QLabel("Hi")
label.setStyleSheet("color: #333; padding: 7px")  # BAD
