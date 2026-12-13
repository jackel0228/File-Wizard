import os
import threading

from file_wizard.duplicate_finder.core import (
    PARTIAL_HASH_SIZE,
    find_duplicate_files,
    unsafe_deletion_groups,
)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return str(path)


def test_same_folder_finds_copies_in_subfolders(tmp_path):
    a = write(tmp_path / "a.txt", b"same content")
    b = write(tmp_path / "sub" / "b.txt", b"same content")
    write(tmp_path / "c.txt", b"different!!!")  # same size, different bytes

    dups = find_duplicate_files(str(tmp_path))

    assert len(dups) == 1
    group = next(iter(dups.values()))
    assert group["is_same_dir"] is True
    assert sorted(group["files"]) == sorted([a, b])


def test_same_folder_without_subfolders(tmp_path):
    write(tmp_path / "a.txt", b"same")
    write(tmp_path / "sub" / "b.txt", b"same")
    assert find_duplicate_files(str(tmp_path), include_subfolders=False) == {}


def test_second_folder_equal_to_first_is_same_dir_mode(tmp_path):
    write(tmp_path / "a.txt", b"x" * 10)
    write(tmp_path / "b.txt", b"x" * 10)
    dups = find_duplicate_files(str(tmp_path), str(tmp_path))
    assert next(iter(dups.values()))["is_same_dir"] is True


def test_large_files_differing_after_partial_hash_are_not_duplicates(tmp_path):
    head = b"A" * PARTIAL_HASH_SIZE
    write(tmp_path / "one.bin", head + b"tail-1")
    write(tmp_path / "two.bin", head + b"tail-2")
    assert find_duplicate_files(str(tmp_path)) == {}


def test_large_identical_files_are_duplicates(tmp_path):
    data = os.urandom(PARTIAL_HASH_SIZE * 3 + 5)
    write(tmp_path / "one.bin", data)
    write(tmp_path / "two.bin", data)
    assert len(find_duplicate_files(str(tmp_path))) == 1


def test_two_folders_only_reports_files_in_both(tmp_path):
    left, right = tmp_path / "left", tmp_path / "right"
    l1 = write(left / "photo.jpg", b"photo")
    write(left / "photo_copy.jpg", b"photo")
    r1 = write(right / "renamed.jpg", b"photo")
    write(left / "only_left.txt", b"left!")   # same size as "photo", no match on right
    write(right / "only_right.txt", b"right")

    dups = find_duplicate_files(str(left), str(right))

    assert len(dups) == 1
    group = next(iter(dups.values()))
    assert group["is_same_dir"] is False
    assert l1 in group["scan1"] and len(group["scan1"]) == 2
    assert group["scan2"] == [r1]


def test_copies_only_inside_one_of_two_folders_are_not_reported(tmp_path):
    left, right = tmp_path / "left", tmp_path / "right"
    write(left / "a.txt", b"dup")
    write(left / "b.txt", b"dup")
    write(right / "c.txt", b"zzz")
    assert find_duplicate_files(str(left), str(right)) == {}


def test_overlapping_folders_do_not_match_a_file_with_itself(tmp_path):
    write(tmp_path / "sub" / "only.txt", b"unique")
    assert find_duplicate_files(str(tmp_path), str(tmp_path / "sub")) == {}


def test_empty_files_skipped_by_default(tmp_path):
    write(tmp_path / "e1.txt", b"")
    write(tmp_path / "e2.txt", b"")
    assert find_duplicate_files(str(tmp_path)) == {}
    assert len(find_duplicate_files(str(tmp_path), min_file_size=0)) == 1


def test_excluded_extensions_are_ignored_case_insensitively(tmp_path):
    write(tmp_path / "a.BAK", b"same")
    write(tmp_path / "b.bak", b"same")
    assert find_duplicate_files(str(tmp_path), exclude_extensions=[".bak"]) == {}
    assert find_duplicate_files(str(tmp_path), exclude_extensions=["bak"]) == {}


def test_unique_sizes_are_never_hashed(tmp_path, monkeypatch):
    for i in range(5):
        write(tmp_path / f"f{i}.txt", b"x" * (i + 1))
    calls = []
    import file_wizard.duplicate_finder.core as core
    real = core.calculate_file_hash
    monkeypatch.setattr(core, "calculate_file_hash", lambda *a, **k: calls.append(a) or real(*a, **k))
    assert find_duplicate_files(str(tmp_path)) == {}
    assert calls == []


def test_progress_reports_final_count(tmp_path):
    write(tmp_path / "a.txt", b"same")
    write(tmp_path / "b.txt", b"same")
    events = []
    find_duplicate_files(str(tmp_path), progress_callback=lambda *e: events.append(e))
    assert events[-1] == ("Comparing", 2, 2)


def test_stop_event_returns_empty(tmp_path):
    write(tmp_path / "a.txt", b"same")
    write(tmp_path / "b.txt", b"same")
    stop = threading.Event()
    stop.set()
    assert find_duplicate_files(str(tmp_path), stop_event=stop) == {}


def test_symlinks_are_not_reported_as_copies(tmp_path):
    target = write(tmp_path / "real.txt", b"content")
    try:
        os.symlink(target, tmp_path / "link.txt")
    except (OSError, NotImplementedError):
        return  # symlinks need extra rights on Windows
    assert find_duplicate_files(str(tmp_path)) == {}


def test_unsafe_deletion_groups():
    groups = {"g1": ["a", "b"], "g2": ["c", "d", "e"]}
    assert unsafe_deletion_groups(groups, {"a"}) == []
    assert unsafe_deletion_groups(groups, {"a", "b", "c"}) == ["g1"]
    assert unsafe_deletion_groups(groups, {"c", "d", "e"}) == ["g2"]
    assert unsafe_deletion_groups(groups, set()) == []


def test_select_all_but_newest_keeps_most_recent(tmp_path):
    from file_wizard.duplicate_finder.core import select_all_but_newest
    a = write(tmp_path / "a.txt", b"x")
    b = write(tmp_path / "b.txt", b"x")
    c = write(tmp_path / "c.txt", b"x")
    os.utime(a, (1_000, 1_000))
    os.utime(b, (3_000, 3_000))
    os.utime(c, (2_000, 2_000))
    missing = str(tmp_path / "gone.txt")
    assert select_all_but_newest({"g": [a, b, c, missing]}) == {a, c}


def test_select_all_but_newest_tie_is_stable_and_single_files_untouched(tmp_path):
    from file_wizard.duplicate_finder.core import select_all_but_newest
    a = write(tmp_path / "a.txt", b"x")
    b = write(tmp_path / "b.txt", b"x")
    lone = write(tmp_path / "lone.txt", b"y")
    for p in (a, b):
        os.utime(p, (5_000, 5_000))
    assert select_all_but_newest({"g1": [b, a], "g2": [lone]}) == {b}


def test_move_to_recycle_bin_uses_send2trash(tmp_path, monkeypatch):
    import sys
    import types
    from file_wizard.duplicate_finder.core import move_to_recycle_bin
    calls = []
    monkeypatch.setitem(sys.modules, "send2trash", types.SimpleNamespace(send2trash=calls.append))
    f = write(tmp_path / "a.txt", b"x")
    move_to_recycle_bin(f)
    assert calls == [os.path.abspath(f)]
