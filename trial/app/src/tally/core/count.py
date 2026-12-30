"""Counts the words in a text."""


def words(text: str) -> int:
    return len(text.split())


def summary(text: str) -> str:
    count = words(text)
    return "1 word" if count == 1 else f"{count} words"
