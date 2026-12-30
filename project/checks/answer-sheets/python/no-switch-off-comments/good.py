RULE = "Never write # noqa or # type: ignore in this project."


def size(path) -> int:
    # The size on disk, which can be bigger than the text.
    return path.stat().st_size


def kind(path) -> str:
    # The type of file, taken from its ending.
    return path.suffix
