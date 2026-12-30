from PyQt6.QtWidgets import QMessageBox  # BAD


def save(text: str) -> None:
    QMessageBox.information(None, "Saved", text)
