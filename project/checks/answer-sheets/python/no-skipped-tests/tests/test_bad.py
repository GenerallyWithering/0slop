import pytest


@pytest.mark.skip(reason="flaky")  # BAD
def test_saves():
    assert True


def test_opens():
    pytest.skip("later")  # BAD


@pytest.mark.xfail  # BAD
def test_closes():
    assert False
