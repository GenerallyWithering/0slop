from app.services.clipboard import copy


def share_text(text: str) -> None:
    copy(text.strip())
