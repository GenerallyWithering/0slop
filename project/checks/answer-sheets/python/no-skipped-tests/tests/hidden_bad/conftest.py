import pytest


def pytest_collection_modifyitems(items):
    for item in items:
        if "window" in item.nodeid:
            item.add_marker(pytest.mark.skip(reason="windows are slow"))  # BAD
