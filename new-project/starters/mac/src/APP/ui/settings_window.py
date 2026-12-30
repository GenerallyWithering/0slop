"""The settings, one page per subject. Add a page with add_page."""

from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QTabWidget, QVBoxLayout, QWidget

from APP.ui.appearance_page import AppearancePage


class SettingsWindow(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.pages = QTabWidget()
        column = QVBoxLayout(self)
        column.addWidget(self.pages)
        self.add_page("Appearance", AppearancePage())

    def add_page(self, name: str, page: QWidget) -> None:
        """The name is one or two words."""
        self.pages.addTab(page, name)
