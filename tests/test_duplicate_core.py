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


def test_scan_directory_without_subfolders(tmp_path):
    d = tmp_path / "dir"
    d.mkdir()
    sub = d / "subdir"
    sub.mkdir()
    f1 = d / "a.txt"
    f2 = sub / "b.txt"
    f1.write_text("one")
    f2.write_text("two")

    index_recursive = scan_directory(str(d), include_subfolders=True)
    index_non_recursive = scan_directory(str(d), include_subfolders=False)

    assert len(index_recursive) == 2
    assert len(index_non_recursive) == 1
    assert any(str(f1) in paths or str(f2) in paths for paths in index_recursive.values())
    assert any(str(f1) in paths for paths in index_non_recursive.values())
