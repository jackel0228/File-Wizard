import os
from file_wizard.duplicate_finder.core import calculate_file_hash, scan_directory


def test_calculate_file_hash(tmp_path):
    file = tmp_path / "test.txt"
    file.write_text("hello world")
    h = calculate_file_hash(str(file))
    assert h is not None
    assert len(h) == 64


def test_scan_directory(tmp_path):
    d = tmp_path / "dir"
    d.mkdir()
    f1 = d / "a.txt"
    f2 = d / "b.txt"
    f1.write_text("one")
    f2.write_text("two")
    index = scan_directory(str(d))
    assert isinstance(index, dict)
    # Should have two different hashes
    assert len(index) == 2
