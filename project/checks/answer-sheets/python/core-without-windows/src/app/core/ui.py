"""What the window should show, as plain data."""

from dataclasses import dataclass


@dataclass
class UiState:
    search_text: str = ""
    sidebar_open: bool = True
