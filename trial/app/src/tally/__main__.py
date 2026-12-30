import sys

from PyQt6.QtWidgets import QApplication

from tally.ui.window import Window

app = QApplication(sys.argv)
window = Window()
window.show()
sys.exit(app.exec())
