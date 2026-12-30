from tally.ui.window import Window


def test_count_follows_the_text(app) -> None:
    window = Window()
    window.text.setPlainText("hello there")
    assert window.count.text() == "2 words"


def test_clear_empties_the_text(app) -> None:
    window = Window()
    window.text.setPlainText("hello")
    window.clear.click()
    assert window.count.text() == "0 words"
