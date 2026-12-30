"""The text size of the windows in this folder, like the Appearance page of an app."""

from PyQt6.QtWidgets import QApplication

LOOKS = {"largest text": 2.0}
normal_controls = ""


def start(app: QApplication) -> None:
    global normal_controls
    normal_controls = app.style().name()
    use("")


def use(name: str) -> None:
    QApplication.setStyle("fusion" if name in LOOKS else normal_controls)
    font = QApplication.font()
    font.setPointSizeF(13 * LOOKS.get(name, 1.0))
    QApplication.setFont(font)
