import os
import logging
import shutil
from pathlib import Path

from ..common import normalize_extensions

logger = logging.getLogger(__name__)
if not logger.handlers:
    logger.addHandler(logging.NullHandler())


def get_file_base_name(file_path):
    """Extract base name without extension."""
    return Path(file_path).stem


def scan_directory_for_file_sets(directory, target_extensions=None, exclude_extensions=None, recursive=True, stop_event=None):
    """Find files that share a base name but have different extensions.

    Files are matched by base name case-insensitively (Windows treats
    "Part1.NC" and "part1.sldprt" as the same name), across subfolders when
    ``recursive`` is True. A set is only reported when it contains at least
    two different extensions, so two copies of "notes.txt" in different
    folders are not a "set".

    Args:
        directory: Path to scan
        target_extensions: Extensions to match (e.g. ['.ppf', '.min', '.nc', '.sldprt']).
                           If None, any extension matches.
        exclude_extensions: Extensions to skip (e.g. ['.bak', '.tmp']). Takes priority.
        recursive: If True, scans subdirectories as well
        stop_event: threading.Event to check for cancellation

    Returns:
        dict: {base_name: [full file paths]}; base_name is the spelling of the
        first file found.
    """
    targets = normalize_extensions(target_extensions)
    excluded = normalize_extensions(exclude_extensions)

    # lower-cased base name -> [display name, [paths]]
    groups = {}

    def consider(path, name):
        ext = os.path.splitext(name)[1].lower()
        if excluded and ext in excluded:
            return
        if targets and ext not in targets:
            return
        stem = get_file_base_name(name)
        entry = groups.setdefault(stem.lower(), [stem, []])
        entry[1].append(path)
        logger.debug("%s -> base_name: %s", name, stem)

    try:
        if recursive:
            for root, dirs, files in os.walk(directory):
                if stop_event and stop_event.is_set():
                    return {}
                for name in files:
                    consider(os.path.join(root, name), name)
        else:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if stop_event and stop_event.is_set():
                        return {}
                    if entry.is_file():
                        consider(entry.path, entry.name)
    except OSError as e:
        logger.error("Error scanning directory %s: %s", directory, e)
        return {}

    multi_file_sets = {}
    for display_name, paths in groups.values():
        extensions = {os.path.splitext(p)[1].lower() for p in paths}
        if len(extensions) > 1:
            multi_file_sets[display_name] = sorted(paths)

    logger.debug("Files with multiple extensions: %s", multi_file_sets)
    return multi_file_sets


def _unique_destination(folder, file_name):
    """Return a path in ``folder`` for ``file_name`` that doesn't exist yet.

    "part.nc" becomes "part (2).nc", "part (3).nc", ... when taken.
    """
    dest = os.path.join(folder, file_name)
    if not os.path.exists(dest):
        return dest
    stem, ext = os.path.splitext(file_name)
    n = 2
    while True:
        dest = os.path.join(folder, f"{stem} ({n}){ext}")
        if not os.path.exists(dest):
            return dest
        n += 1


def organize_file_sets(file_sets, output_directory):
    """Create one folder per set and copy the set's files into it.

    Files with the same name from different source folders are never
    overwritten: later ones are copied as "name (2).ext" and so on.

    Args:
        file_sets: dict of {base_name: [file_paths]} to organize
        output_directory: Directory where to create the organized folders

    Returns:
        dict: {base_name: (success: bool, message: str)}
    """
    results = {}

    for base_name, file_paths in file_sets.items():
        try:
            set_folder = os.path.join(output_directory, base_name)

            if os.path.exists(set_folder):
                results[base_name] = (False, f"Folder '{base_name}' already exists")
                continue

            os.makedirs(set_folder)

            copied = 0
            missing = []
            renamed = 0
            for file_path in file_paths:
                if not os.path.exists(file_path):
                    missing.append(file_path)
                    continue
                file_name = os.path.basename(file_path)
                dest_path = _unique_destination(set_folder, file_name)
                if os.path.basename(dest_path) != file_name:
                    renamed += 1
                shutil.copy2(file_path, dest_path)
                copied += 1

            message = f"Copied {copied} file(s)"
            if renamed:
                message += f" ({renamed} renamed to avoid overwriting a same-named file)"
            if missing:
                message += f"; {len(missing)} missing: " + ", ".join(missing)
            results[base_name] = (not missing, message)

        except Exception as e:
            results[base_name] = (False, f"Error: {str(e)}")

    return results
