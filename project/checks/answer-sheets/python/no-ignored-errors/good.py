import logging
from contextlib import suppress

log = logging.getLogger(__name__)


def save(path, text: str, show_error) -> None:
    try:
        path.write_text(text)
    except OSError as error:
        show_error(f"Could not save {path.name}: {error}")


def send(link, message: str) -> None:
    try:
        link.send(message)
    except ConnectionError:
        log.exception("The message was not sent")
        raise


def remove_cache(path) -> None:
    with suppress(FileNotFoundError):
        path.unlink()


def disconnect(signal, slot) -> None:
    try:
        signal.disconnect(slot)
    except TypeError:
        pass
