"""Duplicate finder package.

The GUI lives in ``file_wizard.duplicate_finder.gui`` and is not imported here,
so the core functions work (and can be tested) without tkinter.
"""

from .core import (
    calculate_file_hash,
    count_files,
    find_duplicate_files,
    find_duplicates,
    move_to_recycle_bin,
    scan_directory,
    select_all_but_newest,
    unsafe_deletion_groups,
)

__all__ = [
    "calculate_file_hash",
    "count_files",
    "find_duplicate_files",
    "find_duplicates",
    "move_to_recycle_bin",
    "scan_directory",
    "select_all_but_newest",
    "unsafe_deletion_groups",
]
