from tally.ui.window import Window


def full_window() -> Window:
    window = Window()
    window.text.setPlainText("The quick brown fox jumps over the lazy dog. " * 30)
    return window


SCREENS = {
    "empty": Window,
    "full": full_window,
}
