import os
import hashlib
import logging
import time
from collections import defaultdict

from ..common import normalize_extensions

logger = logging.getLogger(__name__)
if not logger.handlers:
    logger.addHandler(logging.NullHandler())

# Read files in 1 MiB chunks: far fewer system calls than 8 KiB on large files.
HASH_CHUNK_SIZE = 1024 * 1024
# Bytes read for the quick "first look" hash that rules out most same-size files.
PARTIAL_HASH_SIZE = 64 * 1024


def calculate_file_hash(file_path, chunk_size=HASH_CHUNK_SIZE, max_bytes=None):
    """Return the SHA-256 hex digest of a file, or None if it can't be read.

    With ``max_bytes`` only the first ``max_bytes`` bytes are hashed.
    """
    sha256_hash = hashlib.sha256()
    remaining = max_bytes
    try:
        with open(file_path, "rb") as f:
            while True:
                to_read = chunk_size if remaining is None else min(chunk_size, remaining)
                if to_read <= 0:
                    break
                chunk = f.read(to_read)
                if not chunk:
                    break
                sha256_hash.update(chunk)
                if remaining is not None:
                    remaining -= len(chunk)
        return sha256_hash.hexdigest()
    except (IOError, OSError):
        return None


def iter_files(directory, min_file_size=1, exclude_extensions=None, stop_event=None, include_subfolders=True):
    """Yield (path, size) for every eligible regular file under ``directory``.

    Symbolic links are skipped so a link is never reported as a copy of its
    own target. Uses os.scandir so the size comes from the directory listing
    instead of one extra stat call per file where the OS allows it.
    """
    excluded = normalize_extensions(exclude_extensions)
    stack = [directory]
    while stack:
        if stop_event and stop_event.is_set():
            return
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    if stop_event and stop_event.is_set():
                        return
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir():
                            if include_subfolders:
                                stack.append(entry.path)
                            continue
                        if not entry.is_file():
                            continue
                        if excluded and os.path.splitext(entry.name)[1].lower() in excluded:
                            continue
                        size = entry.stat().st_size
                    except OSError:
                        continue
                    if size < min_file_size:
                        continue
                    yield entry.path, size
        except OSError:
            # Folder we can't open (permissions, vanished): skip it.
            continue


def _path_key(path):
    return os.path.normcase(os.path.abspath(path))


def find_duplicate_files(dir1, dir2=None, min_file_size=1, exclude_extensions=None,
                         stop_event=None, progress_callback=None, include_subfolders=True):
    """Find duplicate files in one folder, or files present in both of two folders.

    This is the fast path used by the GUI. It walks each folder once, and only
    hashes files that could possibly be duplicates:

    1. Group files by size. A file with a unique size can't have a copy.
    2. Hash the first 64 KiB of the remaining files and regroup.
    3. Fully hash only the files that still match.

    ``progress_callback(stage, processed, total)`` is called during hashing.

    Returns the same structure as :func:`find_duplicates`::

        same folder:  {hash: {"files": [...], "is_same_dir": True}}
        two folders:  {hash: {"scan1": [...], "scan2": [...], "is_same_dir": False}}
    """
    same_dir = dir2 is None or os.path.normpath(os.path.abspath(dir1)) == os.path.normpath(os.path.abspath(dir2))

    # path_key -> [path, size, set of origins (1 and/or 2)]
    files = {}
    roots = [(1, dir1)] if same_dir else [(1, dir1), (2, dir2)]
    for origin, root in roots:
        for path, size in iter_files(root, min_file_size, exclude_extensions, stop_event, include_subfolders):
            key = _path_key(path)
            if key in files:
                files[key][2].add(origin)  # overlapping folders: same file seen twice
            else:
                files[key] = [path, size, {origin}]
        if stop_event and stop_event.is_set():
            return {}

    def could_be_duplicate(members):
        if len(members) < 2:
            return False
        if same_dir:
            return True
        origins = set()
        for _, _, member_origins in members:
            origins |= member_origins
        return {1, 2} <= origins

    by_size = defaultdict(list)
    for record in files.values():
        by_size[record[1]].append(record)
    candidates = [group for group in by_size.values() if could_be_duplicate(group)]

    total = sum(len(group) for group in candidates)
    processed = 0
    last_report = 0.0

    def report(stage, force=False):
        nonlocal last_report
        if not progress_callback:
            return
        now = time.monotonic()
        if force or now - last_report >= 0.1:
            last_report = now
            progress_callback(stage, processed, total)

    report("Comparing", force=True)

    duplicates = {}
    for group in candidates:
        size = group[0][1]
        by_partial = defaultdict(list)
        for record in group:
            if stop_event and stop_event.is_set():
                return {}
            digest = calculate_file_hash(record[0], max_bytes=PARTIAL_HASH_SIZE)
            processed += 1
            report("Comparing")
            if digest:
                by_partial[digest].append(record)

        for partial_digest, partial_group in by_partial.items():
            if not could_be_duplicate(partial_group):
                continue
            if size <= PARTIAL_HASH_SIZE:
                # The partial hash already covered the whole file.
                by_full = {partial_digest: partial_group}
            else:
                by_full = defaultdict(list)
                for record in partial_group:
                    if stop_event and stop_event.is_set():
                        return {}
                    digest = calculate_file_hash(record[0])
                    if digest:
                        by_full[digest].append(record)
            for full_digest, full_group in by_full.items():
                if not could_be_duplicate(full_group):
                    continue
                if same_dir:
                    duplicates[full_digest] = {
                        "files": sorted(r[0] for r in full_group),
                        "is_same_dir": True,
                    }
                else:
                    duplicates[full_digest] = {
                        "scan1": sorted(r[0] for r in full_group if 1 in r[2]),
                        "scan2": sorted(r[0] for r in full_group if 2 in r[2]),
                        "is_same_dir": False,
                    }

    processed = total
    report("Comparing", force=True)
    return duplicates


def unsafe_deletion_groups(groups, selected):
    """Return the groups in which every copy is selected for deletion.

    ``groups`` maps a group id to the file paths in that group; ``selected`` is
    the set of paths the user picked. Deleting a whole group would remove the
    last copy of the file, so the GUI refuses to do it.
    """
    unsafe = []
    for group_id, paths in groups.items():
        unique = {_path_key(p) for p in paths}
        chosen = {_path_key(p) for p in selected} & unique
        if unique and chosen == unique:
            unsafe.append(group_id)
    return unsafe


def select_all_but_newest(groups):
    """Pick every file except the most recently modified one in each group.

    ``groups`` maps a group id to its file paths. Returns the set of paths to
    delete. Ties on modification time keep the file that sorts first, so the
    choice is stable. Files that can't be read (deleted since the scan) are
    never selected.
    """
    to_delete = set()
    for paths in groups.values():
        dated = []
        for path in dict.fromkeys(paths):  # de-duplicate, keep order
            try:
                dated.append((os.path.getmtime(path), path))
            except OSError:
                continue
        if len(dated) < 2:
            continue
        _, keep = min(dated, key=lambda item: (-item[0], item[1]))
        to_delete.update(path for _, path in dated if path != keep)
    return to_delete


def move_to_recycle_bin(path):
    """Send a file to the Recycle Bin (Trash on macOS/Linux) instead of deleting it.

    Raises OSError if the file can't be moved. Never falls back to a
    permanent delete.
    """
    from send2trash import send2trash  # imported here so the scan works without it
    send2trash(os.path.abspath(path))


# ---------------------------------------------------------------------------
# Simple full-hash API, kept for the command-line mode and existing callers.
# ---------------------------------------------------------------------------

def scan_directory(directory, min_file_size=1, exclude_extensions=None, stop_event=None, progress_callback=None, include_subfolders=True):
    """Hash every eligible file under ``directory``.

    Returns {sha256: [paths]}. ``progress_callback(processed, total)`` is
    called as files are hashed. Prefer :func:`find_duplicate_files`, which
    skips files that can't be duplicates.
    """
    entries = list(iter_files(directory, min_file_size, exclude_extensions, stop_event, include_subfolders))
    total = len(entries)
    index = defaultdict(list)
    for processed, (file_path, _size) in enumerate(entries, 1):
        if stop_event and stop_event.is_set():
            return index
        file_hash = calculate_file_hash(file_path)
        if file_hash:
            index[file_hash].append(file_path)
        if progress_callback:
            progress_callback(processed, total)
    return index


def count_files(directory, min_file_size=1, exclude_extensions=None, stop_event=None, include_subfolders=True):
    """Count eligible files under ``directory``."""
    return sum(1 for _ in iter_files(directory, min_file_size, exclude_extensions, stop_event, include_subfolders))


def find_duplicates(index1, index2, dir1, dir2):
    """Compare two indices and find duplicates.

    When comparing the same directory, only returns files with multiple copies.
    When comparing different directories, returns files found in both.
    """
    duplicates = {}

    dir1_normalized = os.path.normpath(dir1)
    dir2_normalized = os.path.normpath(dir2)

    if dir1_normalized == dir2_normalized:
        for file_hash, files in index1.items():
            if len(files) > 1:
                duplicates[file_hash] = {
                    "files": files,
                    "is_same_dir": True
                }
    else:
        for file_hash, files in index1.items():
            if file_hash in index2 and len(files) > 0 and len(index2[file_hash]) > 0:
                duplicates[file_hash] = {
                    "scan1": files,
                    "scan2": index2[file_hash],
                    "is_same_dir": False
                }

    return duplicates


def main():
    directory1 = input("Enter first directory path to scan: ").strip()

    if not os.path.isdir(directory1):
        print("Invalid directory path.")
        return

    directory2 = input("Enter second directory path to scan (press Enter to use same directory): ").strip()
    if not directory2:
        directory2 = directory1

    if not os.path.isdir(directory2):
        print("Invalid second directory path.")
        return

    print("\nScanning...")
    duplicates = find_duplicate_files(directory1, directory2)

    if duplicates:
        print(f"\nFound {len(duplicates)} duplicate file(s):\n")
        for file_hash, locations in duplicates.items():
            print(f"Hash: {file_hash}")
            if locations.get("is_same_dir"):
                print("  Files:")
                for file_path in locations['files']:
                    print(f"    - {file_path}")
            else:
                print(f"  Scan 1: {locations['scan1']}")
                print(f"  Scan 2: {locations['scan2']}")
            print()
    else:
        print("\nNo duplicates found.")


if __name__ == "__main__":
    main()
