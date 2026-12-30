import sys

from PyQt6.QtWidgets import QApplication

from app.core.hidden_bad import load_notes, save_notes
from app.ui.hidden_bad import NoteWindow
from app.ui.hidden_good import SongWindow


def main() -> int:
    app = QApplication(sys.argv)
    songs = SongWindow()
    songs.show()
    notes = NoteWindow(load_notes("notes.json"))
    notes.show()
    code = app.exec()
    save_notes("notes.json", notes.notes)
    return code


if __name__ == "__main__":
    sys.exit(main())
