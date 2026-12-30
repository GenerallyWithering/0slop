from PyQt6.QtGui import QTextDocument
from PyQt6.QtPrintSupport import QPrinter


def print_text(text: str) -> None:
    QTextDocument(text).print(QPrinter())
