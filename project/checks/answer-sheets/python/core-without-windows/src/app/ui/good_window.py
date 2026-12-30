from PyQt6.QtWidgets import QWidget

from app.core.good_save import save


class Window(QWidget):
    saver = staticmethod(save)
