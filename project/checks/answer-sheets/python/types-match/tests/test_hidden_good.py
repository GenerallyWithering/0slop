from app.core.hidden_good import Note, average, note_number


def make_note(title, **values):
    return Note(title, **values)


def test_words():
    assert make_note("Shopping", text="milk and eggs").words == 3


def test_number():
    assert note_number("note 12") == 12


def test_average_of_nothing():
    assert average([]) == 0
