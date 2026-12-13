"""File organizer package.

The GUI lives in ``file_wizard.file_organizer.gui`` and is not imported here,
so the core functions work (and can be tested) without tkinter.
"""

from .core import get_file_base_name, scan_directory_for_file_sets, organize_file_sets

__all__ = [
    "get_file_base_name",
    "scan_directory_for_file_sets",
    "organize_file_sets",
]
