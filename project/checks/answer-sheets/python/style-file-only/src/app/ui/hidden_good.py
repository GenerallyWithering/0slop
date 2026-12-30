from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPaintEvent, QPalette
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QSlider, QVBoxLayout, QWidget

from app.ui import style

MAX_TAGS = 8
SHORTCUTS = {"next": "Ctrl+8", "tag": "#"}


class TagPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.resize(480, 320)
        self.setMinimumWidth(240)
        self.setObjectName("tags")
        layout = QVBoxLayout(self)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.setSpacing(style.SPACE)
        row.setContentsMargins(style.SPACE_LARGE, 0, style.SPACE_LARGE, style.SPACE // 2)
        layout.addLayout(row, 2)
        layout.addStretch(1)

        self.field = QLineEdit()
        self.field.setPlaceholderText("#cafe, #travel, #fff")
        self.field.setMaxLength(13)
        row.addWidget(self.field)
        self.title = QLabel("Issue #123456 has 12 tags")
        self.title.setFont(style.title_font())
        row.addWidget(self.title)

        # Red (#ff0000) is the color of the tag called urgent.
        self.hint = QLabel("Drag a tag here")
        self.hint.setStyleSheet(f"color: {style.ACCENT}; font-weight: bold;")
        self.hint.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        row.addWidget(self.hint)

        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(13)
        self.volume.setTickInterval(8)
        row.addWidget(self.volume)
        self.setStyleSheet(style.SHEET)

    def clear_error(self) -> None:
        self.field.setStyleSheet("")

    def make_bold(self) -> None:
        font = QFont(self.title.font())
        font.setBold(True)
        font.setPointSize(style.TITLE_SIZE)
        self.title.setFont(font)
        self.field.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))

    def paintEvent(self, a0: QPaintEvent | None) -> None:
        painter = QPainter(self)
        painter.setPen(style.MUTED)
        painter.setBrush(self.palette().color(QPalette.ColorRole.Highlight))
        painter.drawRect(0, 0, self.width() * self.volume.value() // 100, 4)
        painter.fillRect(self.rect(), QColor(style.ACCENT))

    def sizeHint(self) -> QSize:
        return QSize(480, 320)

    def add_tag(self, name: str) -> str:
        return name if name.startswith("#") else f"#{name}"
