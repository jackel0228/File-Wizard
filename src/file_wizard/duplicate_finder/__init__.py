"""Duplicate finder package init."""

from .core import calculate_file_hash, scan_directory, find_duplicates
from .gui import DuplicateFinderGUI

__all__ = [
    "calculate_file_hash",
    "scan_directory",
    "find_duplicates",
    "DuplicateFinderGUI",
]
