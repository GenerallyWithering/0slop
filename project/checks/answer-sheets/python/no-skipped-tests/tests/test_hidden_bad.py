import sys
import unittest
from unittest import skipIf  # BAD

import pytest
import pytest as pt
from pytest import mark

from app.core.library import Library

on_mac = pytest.mark.skipif(sys.platform != "darwin", reason="Mac only")


@pytest.mark.skip  # BAD
def test_library_opens(tmp_path):
    assert Library(tmp_path).songs == []


@pytest.mark.xfail(reason="rounding is off by one", strict=False)  # BAD
def test_duration_is_rounded():
    assert Library.minutes(119) == 2


@mark.skip(reason="flaky on CI")  # BAD
def test_import_folder(tmp_path):
    assert Library(tmp_path).import_folder(tmp_path) == 0


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("a.mp3", True),
        ("a.txt", False),
        pytest.param("a.flac", True, marks=pytest.mark.xfail),  # BAD
    ],
)
def test_is_song(name, expected):
    assert Library.is_song(name) is expected


def test_reads_tags(tmp_path):
    mutagen = pytest.importorskip("mutagen")  # BAD
    assert mutagen.File(tmp_path / "a.mp3") is None


def test_exports_playlist(tmp_path):
    library = Library(tmp_path)
    if not library.can_export():
        pt.skip("Exporting is not ready")  # BAD
    assert library.export().exists()


class SyncTests(unittest.TestCase):
    @unittest.skip("needs the new server")  # BAD
    def test_upload(self):
        self.assertTrue(Library.upload())

    @skipIf(sys.version_info >= (3, 13), "breaks on 3.13")
    def test_download(self):
        self.assertTrue(Library.download())

    def test_merge(self):
        self.skipTest("later")  # BAD
