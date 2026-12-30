from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QKeySequence
from PyQt6.QtWidgets import QLabel, QMainWindow, QMenu, QVBoxLayout, QWidget

from APP.ui import style
from APP.ui.settings_window import SettingsWindow
from APP.ui.title import Title


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("APP_NAME")
        self.resize(720, 480)
        page = QWidget()
        column = QVBoxLayout(page)
        style.room(column, around=style.SPACE_L, between=style.SPACE_S)
        column.addStretch()
        column.addWidget(Title("Nothing here yet"), alignment=Qt.AlignmentFlag.AlignCenter)
        column.addWidget(QLabel("The first piece goes here."), alignment=Qt.AlignmentFlag.AlignCenter)
        column.addStretch()
        self.setCentralWidget(page)
        self.settings_window = SettingsWindow(self)
        self.add_menu()

    def add_menu(self) -> None:
        """A Mac moves Settings to the menu with the app's name. Qt turns Ctrl into ⌘ there."""
        self.open_settings = QAction("Settings…", self)
        self.open_settings.setMenuRole(QAction.MenuRole.PreferencesRole)
        self.open_settings.setShortcut(QKeySequence("Ctrl+,"))
        self.open_settings.triggered.connect(self.settings_window.show)
        self.file_menu = QMenu("File", self)
        self.file_menu.addAction(self.open_settings)
        bar = self.menuBar()
        if bar:
            bar.addMenu(self.file_menu)
