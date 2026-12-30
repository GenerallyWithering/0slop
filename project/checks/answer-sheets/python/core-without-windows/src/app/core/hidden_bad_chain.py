"""Nothing here names PyQt6 or the ui package, but every service ends up there."""

import app.services.printing  # BAD
from app.services import storage
from app.services.share import share_text  # BAD
from ..services.sounds import beep  # BAD


def publish(text: str) -> None:
    storage.write("last.txt", text)
    app.services.printing.print_text(text)
    share_text(text)
    beep()
