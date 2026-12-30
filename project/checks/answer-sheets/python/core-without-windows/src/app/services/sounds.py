def beep() -> None:
    from app.ui.theme import SOUND

    print("\a", SOUND)
