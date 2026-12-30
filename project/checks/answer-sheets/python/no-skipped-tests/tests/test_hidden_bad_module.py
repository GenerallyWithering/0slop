import pytest
from pytest import skip  # BAD

pytestmark = [pytest.mark.slow, pytest.mark.skip(reason="slow on the laptop")]  # BAD


def test_scan_whole_disk(scanner):
    assert scanner.scan("/") > 0


def test_scan_network_drive(scanner):
    try:
        scanner.scan("/Volumes/music")
    except OSError:
        skip("The network drive is not there")
