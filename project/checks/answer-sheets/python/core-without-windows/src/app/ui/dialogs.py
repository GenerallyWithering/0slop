from PyQt6.QtWidgets import QMessageBox


def ask_to_replace(name: str) -> bool:
    answer = QMessageBox.question(None, "Replace?", f"Replace {name}?")
    return answer == QMessageBox.StandardButton.Yes
