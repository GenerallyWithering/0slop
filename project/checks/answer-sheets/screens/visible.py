"""Windows that break one rule each, and windows that break none."""

from PyQt6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout, QWidget


def window(*parts: QWidget) -> QWidget:
    made = QWidget()
    column = QVBoxLayout(made)
    for part in parts:
        column.addWidget(part)
    return made


def gray_words() -> QWidget:
    label = QLabel("Last saved a minute ago")
    label.setStyleSheet("color: #aaaaaa; background: white")
    return window(label)


def tiny_button() -> QWidget:
    button = QPushButton()
    button.setToolTip("Close")
    button.setFixedSize(14, 14)
    button.setFlat(True)
    return window(button)


def button_without_words() -> QWidget:
    return window(QPushButton("..."))


def delete_stands_out() -> QWidget:
    button = QPushButton("Delete backup")
    button.setDefault(True)
    return window(button)


def tiny_words() -> QWidget:
    label = QLabel("Version 1.2")
    label.setStyleSheet("font-size: 8px")
    return window(label)


def long_line() -> QWidget:
    label = QLabel("Every word of this text sits on one line. " * 8)
    label.setWordWrap(True)
    label.setMinimumSize(1200, 120)
    return window(label)


def half_a_word() -> QWidget:
    label = QLabel("Choose a folder for the backup")
    label.setFixedWidth(60)
    return window(label)


def plain_dialog() -> QWidget:
    dialog = QDialog()
    column = QVBoxLayout(dialog)
    column.addWidget(QLabel("Delete this backup?"))
    column.addWidget(QPushButton("Delete backup", autoDefault=False))
    keep = QPushButton("Keep it")
    keep.setDefault(True)
    column.addWidget(keep)
    return dialog


BAD = {
    "gray_words": (gray_words, "ui-contrast"),
    "tiny_button": (tiny_button, "ui-click-size"),
    "button_without_words": (button_without_words, "ui-names"),
    "delete_stands_out": (delete_stands_out, "ui-one-main-button"),
    "tiny_words": (tiny_words, "ui-text-size"),
    "long_line": (long_line, "ui-easy-to-read"),
    "half_a_word": (half_a_word, "ui-cut-off"),
}
GOOD = {"plain_dialog": plain_dialog}
