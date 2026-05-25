import os
import logging
from pathlib import Path
from collections import defaultdict
import shutil

# Configure module logger
logger = logging.getLogger(__name__)
if not logger.handlers:
    # Prevent adding multiple handlers if module reloaded; rely on app to configure logging
    handler = logging.NullHandler()
    logger.addHandler(handler)

def get_file_base_name(file_path):
    """Extract base name without extension."""
    return Path(file_path).stem

def scan_directory_for_file_sets(directory, target_extensions=None, exclude_extensions=None, recursive=True, stop_event=None):
    """Scan directory and find files with same name but different extensions.
    
    Args:
        directory: Path to scan
        target_extensions: List of extensions to match (e.g., ['.ppf', '.min', '.nc', '.sldprt'])
                          If None, matches any file with same base name and different extensions
        exclude_extensions: List of extensions to exclude (e.g., ['.bak', '.tmp'])
        recursive: If True, scans subdirectories as well
        stop_event: threading.Event to check for cancellation
    
    Returns:
        dict: {base_name: [list of full file paths with different extensions]}
    """
    file_sets = defaultdict(list)
    
    try:
        if recursive:
            # Walk through all subdirectories
            for root, dirs, files in os.walk(directory):
                # Check for stop event
                if stop_event and stop_event.is_set():
                    return file_sets
                
                for item in files:
                    # Check for stop event
                    if stop_event and stop_event.is_set():
                        return file_sets
                    
                    item_path = os.path.join(root, item)
                    _, ext = os.path.splitext(item)
                    
                    # Check exclusion filter first (takes priority)
                    if exclude_extensions:
                        if ext.lower() in [e.lower() for e in exclude_extensions]:
                            continue
                    
                    # Check file extension if target_extensions specified
                    if target_extensions:
                        if ext.lower() not in [e.lower() for e in target_extensions]:
                            continue
                    
                    base_name = get_file_base_name(item_path)
                    file_sets[base_name].append(item_path)
                    logger.debug("%s -> base_name: %s", item, base_name)
        else:
            # Only scan top-level directory
            for item in os.listdir(directory):
                # Check for stop event
                if stop_event and stop_event.is_set():
                    return file_sets
                
                item_path = os.path.join(directory, item)
                
                if os.path.isfile(item_path):
                    _, ext = os.path.splitext(item)
                    
                    # Check exclusion filter first (takes priority)
                    if exclude_extensions:
                        if ext.lower() in [e.lower() for e in exclude_extensions]:
                            continue
                    
                    # Check file extension if target_extensions specified
                    if target_extensions:
                        if ext.lower() not in [e.lower() for e in target_extensions]:
                            continue
                    
                    base_name = get_file_base_name(item_path)
                    file_sets[base_name].append(item_path)
                    logger.debug("%s -> base_name: %s", item, base_name)
    except (IOError, OSError) as e:
        print(f"Error scanning directory: {e}")
        return {}
    
    # Filter to only return sets with multiple files (same name, different extensions)
    multi_file_sets = {base: files for base, files in file_sets.items() if len(files) > 1}
    
    logger.debug("All files grouped: %s", dict(file_sets))
    logger.debug("Files with multiple extensions: %s", dict(multi_file_sets))
    
    return multi_file_sets

def organize_file_sets(file_sets, output_directory):
    """Create folders and copy file sets.
    
    Args:
        file_sets: dict of {base_name: [file_paths]} to organize
        output_directory: Directory where to create the organized folders
        
    Returns:
        dict: {base_name: (success: bool, message: str)}
    """
    results = {}
    
    for base_name, file_paths in file_sets.items():
        try:
            # Create folder for this set
            set_folder = os.path.join(output_directory, base_name)
            
            if os.path.exists(set_folder):
                results[base_name] = (False, f"Folder '{base_name}' already exists")
                continue
            
            os.makedirs(set_folder, exist_ok=True)
            
            # Copy all files in the set
            for file_path in file_paths:
                if os.path.exists(file_path):
                    file_name = os.path.basename(file_path)
                    dest_path = os.path.join(set_folder, file_name)
                    shutil.copy2(file_path, dest_path)
            
            results[base_name] = (True, f"Successfully organized {len(file_paths)} files")
        
        except Exception as e:
            results[base_name] = (False, f"Error: {str(e)}")
    
    return results
