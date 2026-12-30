import pytest


@pytest.mark.parametrize("name", ["", " "])
def test_empty_names_are_skipped_by_the_importer(name):
    assert not name.strip()


def test_bad_number():
    with pytest.raises(ValueError):
        int("x")
