import os
import hashlib
import logging
from pathlib import Path
from collections import defaultdict

logger = logging.getLogger(__name__)
if not logger.handlers:
    logger.addHandler(logging.NullHandler())

def calculate_file_hash(file_path, chunk_size=8192):
    """Calculate SHA256 hash of a file."""
    sha256_hash = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(chunk_size), b""):
                sha256_hash.update(chunk)
        return sha256_hash.hexdigest()
    except (IOError, OSError):
        return None

def scan_directory(directory, min_file_size=1, exclude_extensions=None, stop_event=None, progress_callback=None, include_subfolders=True):
    """Scan directory and create hash index.
    
    Args:
        directory: Path to scan
        min_file_size: Minimum file size in bytes to include (default 1 to exclude empty files)
        exclude_extensions: List of extensions to exclude (e.g., ['.bak', '.tmp'])
        stop_event: threading.Event to signal stopping the scan
        progress_callback: Optional callback called as files are processed: callback(processed, total)
        include_subfolders: Whether to scan subdirectories recursively (default True)
    """
    if progress_callback:
        total_files = count_files(
            directory,
            min_file_size=min_file_size,
            exclude_extensions=exclude_extensions,
            stop_event=stop_event,
            include_subfolders=include_subfolders,
        )
    else:
        total_files = None
    index = defaultdict(list)
    processed = 0
    for root, dirs, files in os.walk(directory):
        if stop_event and stop_event.is_set():
            return index
        if not include_subfolders:
            dirs[:] = []
        
        for file in files:
            if stop_event and stop_event.is_set():
                return index
            
            file_path = os.path.join(root, file)
            _, ext = os.path.splitext(file)
            
            # Check exclusion filter first (takes priority)
            if exclude_extensions:
                if ext.lower() in [e.lower() for e in exclude_extensions]:
                    continue
            
            try:
                # Skip empty files by default
                if os.path.getsize(file_path) < min_file_size:
                    continue
                file_hash = calculate_file_hash(file_path)
                if file_hash:
                    index[file_hash].append(file_path)
            except (IOError, OSError):
                # Skip files we can't access
                continue
            processed += 1
            if progress_callback:
                progress_callback(processed, total_files)
    return index

def count_files(directory, min_file_size=1, exclude_extensions=None, stop_event=None, include_subfolders=True):
    """Count eligible files before scanning so runtime can be estimated."""
    total = 0
    for root, dirs, files in os.walk(directory):
        if stop_event and stop_event.is_set():
            return total
        if not include_subfolders:
            dirs[:] = []
        for file in files:
            if stop_event and stop_event.is_set():
                return total
            _, ext = os.path.splitext(file)
            if exclude_extensions and ext.lower() in [e.lower() for e in exclude_extensions]:
                continue
            file_path = os.path.join(root, file)
            try:
                if os.path.getsize(file_path) < min_file_size:
                    continue
            except (IOError, OSError):
                continue
            total += 1
    return total

def find_duplicates(index1, index2, dir1, dir2):
    """Compare two indices and find duplicates.
    
    When comparing the same directory, only returns files with multiple copies.
    When comparing different directories, returns files found in both.
    """
    duplicates = {}
    
    # Normalize paths for comparison
    dir1_normalized = os.path.normpath(dir1)
    dir2_normalized = os.path.normpath(dir2)
    
    if dir1_normalized == dir2_normalized:
        # Same directory: find files that appear multiple times
        for file_hash, files in index1.items():
            if len(files) > 1:
                duplicates[file_hash] = {
                    "files": files,
                    "is_same_dir": True
                }
    else:
        # Different directories: find files that exist in both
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
    
    print("\nPerforming first scan...")
    index1 = scan_directory(directory1)
    print(f"First scan complete. Found {len(index1)} unique hashes.")
    
    print("Performing second scan...")
    index2 = scan_directory(directory2)
    print(f"Second scan complete. Found {len(index2)} unique hashes.")
    
    duplicates = find_duplicates(index1, index2, directory1, directory2)
    
    if duplicates:
        print(f"\nFound {len(duplicates)} duplicate file(s):\n")
        for file_hash, locations in duplicates.items():
            print(f"Hash: {file_hash}")
            if locations.get("is_same_dir"):
                print(f"  Files:")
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