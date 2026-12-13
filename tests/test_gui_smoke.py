"""End-to-end checks of the two tabs, driven through the real Tk widgets.

Skipped automatically where tkinter or a display isn't available.
"""
import os
import time

import pytest

tk = pytest.importorskip("tkinter")


@pytest.fixture
def root():
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("no display available")
    r.withdraw()
    yield r
    r.destroy()


def pump(root, until, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        root.update()
        if until():
            return
        time.sleep(0.01)
    raise AssertionError("timed out waiting for the GUI")


def test_duplicate_finder_deletes_checked_file_and_keeps_one_copy(root, tmp_path, monkeypatch):
    from file_wizard.duplicate_finder import gui as dgui

    keep = tmp_path / "keep.txt"
    extra = tmp_path / "sub" / "extra.txt"
    extra.parent.mkdir()
    keep.write_text("duplicate content")
    extra.write_text("duplicate content")

    app = dgui.DuplicateFinderGUI(tk.Frame(root))
    app.dir1_var.set(str(tmp_path))
    app.scan_for_duplicates()
    pump(root, lambda: app.groups)

    item_for = {path: item for item, path in app.item_paths.items()}
    assert set(item_for) == {str(keep), str(extra)}

    recycled = []

    def fake_recycle(path):
        recycled.append(path)
        os.remove(path)

    monkeypatch.setattr(dgui, "move_to_recycle_bin", fake_recycle)
    errors, confirms, infos = [], [], []
    monkeypatch.setattr(dgui.messagebox, "showerror", lambda *a: errors.append(a))
    monkeypatch.setattr(dgui.messagebox, "askyesno", lambda *a: confirms.append(a) or True)
    monkeypatch.setattr(dgui.messagebox, "showinfo", lambda *a: infos.append(a))

    # Checking every copy must be refused.
    app.tree.selection_set(list(item_for.values()))
    app.toggle_checkbox()
    app.delete_selected_files()
    assert errors and not confirms
    assert keep.exists() and extra.exists()

    # Uncheck "keep", then delete only "extra".
    app.tree.selection_set([item_for[str(keep)]])
    app.toggle_checkbox()
    assert app.selected_files == {str(extra)}
    app.delete_selected_files()
    pump(root, lambda: infos)

    assert recycled == [str(extra)]
    assert keep.exists()
    assert not extra.exists()
    assert "Moved to the Recycle Bin: 1" in infos[-1][1]
    assert app.groups == {}  # group removed once only one copy is left


def test_file_organizer_default_filter_and_reselect(root, tmp_path, monkeypatch):
    from file_wizard.file_organizer import gui as ogui

    src, out = tmp_path / "src", tmp_path / "out"
    src.mkdir()
    out.mkdir()
    for ext in ("ppf", "min", "nc", "sldprt"):
        (src / f"bracket.{ext}").write_text(ext)

    app = ogui.FileOrganizerGUI(tk.Frame(root))
    app.source_dir_var.set(str(src))
    app.output_dir_var.set(str(out))
    app.scan_for_file_sets()  # default ".ppf, .min, .nc, .sldprt" filter
    pump(root, lambda: app.item_sets)

    assert len(app.file_sets["bracket"]) == 4

    header = next(iter(app.item_sets))
    app.tree.selection_set([header])
    app.toggle_checkbox()  # select
    app.toggle_checkbox()  # unselect
    app.toggle_checkbox()  # select again (used to be impossible)
    assert app.selected_sets == {"bracket"}

    monkeypatch.setattr(ogui.messagebox, "askyesno", lambda *a: True)
    infos = []
    monkeypatch.setattr(ogui.messagebox, "showinfo", lambda *a: infos.append(a))
    app.organize_selected_sets()
    pump(root, lambda: infos)

    assert sorted(p.name for p in (out / "bracket").iterdir()) == [
        "bracket.min", "bracket.nc", "bracket.ppf", "bracket.sldprt"]


def test_select_all_but_newest_and_failed_recycle_keeps_files(root, tmp_path, monkeypatch):
    from file_wizard.duplicate_finder import gui as dgui

    old = tmp_path / "old.txt"
    new = tmp_path / "new.txt"
    old.write_text("same")
    new.write_text("same")
    os.utime(old, (1_000_000, 1_000_000))

    app = dgui.DuplicateFinderGUI(tk.Frame(root))
    app.dir1_var.set(str(tmp_path))
    app.scan_for_duplicates()
    pump(root, lambda: app.groups)

    app.select_all_but_newest()
    assert app.selected_files == {str(old)}

    def failing_recycle(path):
        raise OSError("recycle bin unavailable")

    monkeypatch.setattr(dgui, "move_to_recycle_bin", failing_recycle)
    monkeypatch.setattr(dgui.messagebox, "askyesno", lambda *a: True)
    infos = []
    monkeypatch.setattr(dgui.messagebox, "showinfo", lambda *a: infos.append(a))
    app.delete_selected_files()
    pump(root, lambda: infos)

    assert old.exists() and new.exists()  # no permanent-delete fallback
    assert "Could not move: 1" in infos[-1][1]
