from tally.core.count import summary, words


def test_counts_words_across_lines() -> None:
    assert words("one two\nthree") == 3


def test_one_word_is_not_plural() -> None:
    assert summary("hello") == "1 word"
