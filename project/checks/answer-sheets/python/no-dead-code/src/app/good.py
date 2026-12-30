from PyQt6.QtWidgets import QWidget


class Window(QWidget):
    def paintEvent(self, event) -> None:
        self.setWindowTitle("Painted")


if __name__ == "__main__":
    Window().show()
