"""Every screen is also checked with these choices from the Appearance page."""

from PyQt6.QtWidgets import QApplication

from APP.ui import style

LOOKS = {
    "smallest text": style.Look(text_size="Small"),
    "largest text": style.Look(text_size="Extra large"),
    "yellow and another font": style.Look(accent="Yellow", font="Georgia"),
}


def start(app: QApplication) -> None:
    style.start(app)


def use(name: str) -> None:
    style.use(LOOKS.get(name, style.Look()))
