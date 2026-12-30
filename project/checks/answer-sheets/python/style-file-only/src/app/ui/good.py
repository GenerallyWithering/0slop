from PyQt6.QtWidgets import QLabel, QVBoxLayout

from app.ui import style

layout = QVBoxLayout()
layout.setSpacing(style.SPACE_S)
layout.setContentsMargins(0, 0, 0, 0)
label = QLabel("Issue #123456")
label.setStyleSheet(style.TITLE)
