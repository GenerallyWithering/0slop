import sys

from PyQt6.QtWidgets import QApplication

from APP.ui import style
from APP.ui.main_window import MainWindow

app = QApplication(sys.argv)
app.setApplicationName("APP_NAME")
app.setOrganizationName("APP_NAME")
style.start(app)
window = MainWindow()
window.show()
sys.exit(app.exec())
