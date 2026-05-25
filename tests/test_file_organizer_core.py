import os
from file_wizard.file_organizer.core import scan_directory_for_file_sets, organize_file_sets


def test_scan_and_organize(tmp_path):
    src = tmp_path / "src"
    dst = tmp_path / "out"
    src.mkdir()
    dst.mkdir()
    # create files with same base name
    f1 = src / "doc.txt"
    f2 = src / "doc.pdf"
    f1.write_text("a")
    f2.write_text("b")

    sets = scan_directory_for_file_sets(str(src))
    assert isinstance(sets, dict)
    assert 'doc' in sets

    results = organize_file_sets({'doc': [str(f1), str(f2)]}, str(dst))
    assert 'doc' in results
    success, msg = results['doc']
    assert success
    assert (dst / 'doc' / 'doc.txt').exists()
    assert (dst / 'doc' / 'doc.pdf').exists()
