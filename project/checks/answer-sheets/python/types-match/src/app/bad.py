def first(names) -> str:  # BAD
    return names[0]


def half(number: int):  # BAD
    return number / 2


def length(name: str | None) -> int:
    return len(name)  # BAD


size: int = "ten"  # BAD
