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


def test_same_name_same_extension_is_not_a_set(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (tmp_path / "a" / "notes.txt").write_text("1")
    (tmp_path / "b" / "notes.txt").write_text("2")
    assert scan_directory_for_file_sets(str(tmp_path)) == {}


def test_sets_match_names_case_insensitively(tmp_path):
    (tmp_path / "Part1.NC").write_text("nc")
    (tmp_path / "part1.sldprt").write_text("model")
    sets = scan_directory_for_file_sets(str(tmp_path), target_extensions=[".nc", ".sldprt"])
    assert len(sets) == 1
    assert len(next(iter(sets.values()))) == 2


def test_default_cad_filter_matches_every_listed_extension(tmp_path):
    from file_wizard.common import parse_extensions
    for ext in ("ppf", "min", "nc", "sldprt", "txt"):
        (tmp_path / f"bracket.{ext}").write_text(ext)
    sets = scan_directory_for_file_sets(str(tmp_path), target_extensions=parse_extensions(".ppf, .min, .nc, .sldprt"))
    assert sorted(os.path.splitext(p)[1] for p in sets["bracket"]) == [".min", ".nc", ".ppf", ".sldprt"]


def test_organize_never_overwrites_same_named_files(tmp_path):
    src_a, src_b, out = tmp_path / "a", tmp_path / "b", tmp_path / "out"
    for d in (src_a, src_b, out):
        d.mkdir()
    f1 = src_a / "part.nc"
    f2 = src_b / "part.nc"
    f3 = src_a / "part.sldprt"
    f1.write_text("first")
    f2.write_text("second")
    f3.write_text("model")

    results = organize_file_sets({"part": [str(f1), str(f2), str(f3)]}, str(out))

    success, msg = results["part"]
    assert success, msg
    assert (out / "part" / "part.nc").read_text() == "first"
    assert (out / "part" / "part (2).nc").read_text() == "second"
    assert (out / "part" / "part.sldprt").exists()


def test_organize_skips_existing_folder(tmp_path):
    out = tmp_path / "out"
    (out / "doc").mkdir(parents=True)
    f = tmp_path / "doc.txt"
    f.write_text("a")
    success, _ = organize_file_sets({"doc": [str(f)]}, str(out))["doc"]
    assert not success
