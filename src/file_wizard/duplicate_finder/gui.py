import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import ttk
import threading
import os
import time

from ..common import UiDispatcher, format_size, parse_extensions
from .core import (
    find_duplicate_files,
    move_to_recycle_bin,
    select_all_but_newest,
    unsafe_deletion_groups,
)

UNCHECKED = "\u2610"
CHECKED = "\u2611"

class DuplicateFinderGUI:
    def __init__(self, root):
        self.root = root
        
        # Only set window properties if this is a standalone window
        if isinstance(root, tk.Tk):
            self.root.title("Duplicate File Finder")
            self.root.geometry("800x700")
            self.root.resizable(True, True)
            self.is_standalone = True
        else:
            self.is_standalone = False
        
        # Main frame
        main_frame = ttk.Frame(root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        
        # Configure grid weights for resizability
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=0)
        main_frame.rowconfigure(11, weight=1)  # Give weight to results row
        
        # Directory 1 section
        ttk.Label(main_frame, text="First Directory:", font=("Arial", 10, "bold")).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 5))
        
        self.dir1_var = tk.StringVar()
        ttk.Entry(main_frame, textvariable=self.dir1_var, width=70).grid(row=1, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        ttk.Button(main_frame, text="Browse", command=self.browse_dir1).grid(row=1, column=1, sticky=tk.W)
        
        # Directory 2 section
        ttk.Label(main_frame, text="Second Directory (optional, press Scan to use first):", font=("Arial", 10, "bold")).grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=(10, 5))
        
        self.dir2_var = tk.StringVar()
        ttk.Entry(main_frame, textvariable=self.dir2_var, width=70).grid(row=3, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        ttk.Button(main_frame, text="Browse", command=self.browse_dir2).grid(row=3, column=1, sticky=tk.W)
        
        # Buttons frame
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=10)
        
        self.scan_button = ttk.Button(button_frame, text="Scan for Duplicates", command=self.scan_for_duplicates)
        self.scan_button.pack(side=tk.LEFT, padx=5)
        
        self.stop_button = ttk.Button(button_frame, text="Stop", command=self.stop_scan, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=5)
        
        self.keep_newest_button = ttk.Button(button_frame, text="Select All But Newest", command=self.select_all_but_newest, state=tk.DISABLED)
        self.keep_newest_button.pack(side=tk.LEFT, padx=5)

        self.delete_button = ttk.Button(button_frame, text="Move Selected to Recycle Bin", command=self.delete_selected_files, state=tk.DISABLED)
        self.delete_button.pack(side=tk.LEFT, padx=5)
        
        self.clear_button = ttk.Button(button_frame, text="Clear Results", command=self.clear_results)
        self.clear_button.pack(side=tk.LEFT, padx=5)
        
        # Extension filter frame - for exclude extensions
        filter_frame = ttk.LabelFrame(main_frame, text="File Type Filters (optional)", padding="5")
        filter_frame.grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(filter_frame, text="Exclude: ").pack(side=tk.LEFT, padx=(0, 5))
        self.exclude_extension_var = tk.StringVar(value="")
        ttk.Entry(filter_frame, textvariable=self.exclude_extension_var, width=35).pack(side=tk.LEFT, padx=(0, 5))
        
        # Options frame
        options_frame = ttk.Frame(main_frame)
        options_frame.grid(row=6, column=0, columnspan=2, sticky=(tk.W,), padx=5)
        
        self.skip_empty_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(options_frame, text="Skip empty files (0 KB)", variable=self.skip_empty_var).pack(side=tk.LEFT, padx=(0, 10))
        
        self.include_subfolders_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(options_frame, text="Include all subfolders", variable=self.include_subfolders_var).pack(side=tk.LEFT)
        
        # Progress bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100, mode='indeterminate')
        self.progress_bar.grid(row=7, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(5, 0))
        
        # Status label
        self.status_label = ttk.Label(main_frame, text="", foreground="blue", font=("Arial", 9))
        self.status_label.grid(row=8, column=0, columnspan=2, sticky=tk.W, pady=(5, 0))
        
        # Runtime estimate label
        self.runtime_label = ttk.Label(main_frame, text="", foreground="darkgreen", font=("Arial", 9))
        self.runtime_label.grid(row=9, column=0, columnspan=2, sticky=tk.W, pady=(2, 0))
        
        # Results section
        ttk.Label(main_frame, text="Results (check boxes to select files for deletion):", font=("Arial", 10, "bold")).grid(row=10, column=0, columnspan=3, sticky=(tk.W, tk.N), pady=(10, 5))
        
        # Treeview for results with checkboxes
        self.tree = ttk.Treeview(main_frame, height=20)
        self.tree.grid(row=11, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        
        # Add scrollbar to treeview
        scrollbar = ttk.Scrollbar(main_frame, orient=tk.VERTICAL, command=self.tree.yview)
        scrollbar.grid(row=11, column=1, sticky=(tk.N, tk.S))
        self.tree.configure(yscroll=scrollbar.set)
        
        # Configure scrollbar column weight
        main_frame.columnconfigure(1, weight=0)
        main_frame.rowconfigure(11, weight=1)  # Make results row resizable
        
        # Selected file paths, and lookups from tree rows to real paths/groups.
        # The row text also shows the size, so it must never be parsed back
        # into a path.
        self.selected_files = set()
        self.item_paths = {}    # tree item id -> file path
        self.item_groups = {}   # tree item id -> duplicate group id
        self.groups = {}        # duplicate group id -> [file paths]

        # Worker threads hand UI updates to the main thread through this.
        self.ui = UiDispatcher(main_frame)
        
        # Stop event for canceling scans
        self.stop_event = threading.Event()
        
        # Bind checkbox clicks
        self.tree.bind('<space>', self.toggle_checkbox)
        self.tree.bind('<Double-1>', self.toggle_checkbox)
        
    def browse_dir1(self):
        directory = filedialog.askdirectory(title="Select First Directory")
        if directory:
            self.dir1_var.set(directory)
    
    def browse_dir2(self):
        directory = filedialog.askdirectory(title="Select Second Directory")
        if directory:
            self.dir2_var.set(directory)
    
    def update_status(self, message):
        """Set the status line. Safe to call from any thread."""
        if threading.current_thread() is threading.main_thread():
            self.status_label.config(text=message)
        else:
            self.ui.call(self.status_label.config, text=message)

    def _reset_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.selected_files.clear()
        self.item_paths.clear()
        self.item_groups.clear()
        self.groups.clear()

    def clear_results(self):
        self._reset_tree()
        self.status_label.config(text="")
        self.runtime_label.config(text="")
        self.scan_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        self._set_result_buttons(tk.DISABLED)

    def stop_scan(self):
        """Stop the ongoing scan."""
        self.stop_event.set()
        self.stop_button.config(state=tk.DISABLED)
        self.update_status("Stopping scan...")

    def scan_for_duplicates(self):
        dir1 = self.dir1_var.get().strip()
        dir2 = self.dir2_var.get().strip()

        if not dir1:
            messagebox.showerror("Error", "Please select the first directory.")
            return

        if not os.path.isdir(dir1):
            messagebox.showerror("Error", f"Invalid first directory: {dir1}")
            return

        if dir2 and not os.path.isdir(dir2):
            messagebox.showerror("Error", f"Invalid second directory: {dir2}")
            return

        if not dir2:
            dir2 = dir1
            self.dir2_var.set(dir2)

        self.stop_event.clear()

        self.scan_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self._set_result_buttons(tk.DISABLED)
        self.progress_bar.config(mode='indeterminate')
        self.progress_bar.start()
        self._reset_tree()
        self.update_status("Listing files...")
        self.runtime_label.config(text="")

        options = dict(
            min_file_size=1 if self.skip_empty_var.get() else 0,
            include_subfolders=self.include_subfolders_var.get(),
            exclude_extensions=parse_extensions(self.exclude_extension_var.get()),
        )
        thread = threading.Thread(target=self._perform_scan, args=(dir1, dir2, options), daemon=True)
        thread.start()

    def _perform_scan(self, dir1, dir2, options):
        """Runs on a worker thread: no direct widget access here."""
        self.scan_start_time = time.time()
        try:
            duplicates = find_duplicate_files(
                dir1,
                dir2,
                stop_event=self.stop_event,
                progress_callback=self._on_scan_progress,
                **options,
            )
        except Exception as e:
            self.ui.call(self._scan_failed, e)
            return
        if self.stop_event.is_set():
            self.ui.call(self._scan_finished, None)
        else:
            self.ui.call(self._scan_finished, duplicates)

    def _scan_failed(self, error):
        self._finish_scan_controls()
        self.tree.insert("", "end", text=f"Error: {error}")
        self.status_label.config(text=f"Error: {error}")
        messagebox.showerror("Error", f"An error occurred: {error}")

    def _finish_scan_controls(self):
        self.progress_bar.stop()
        self.progress_bar.config(mode='indeterminate')
        self.progress_var.set(0)
        self.scan_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        self.runtime_label.config(text="")

    def _file_row_text(self, file_path, checked=False):
        box = CHECKED if checked else UNCHECKED
        try:
            return f"{box} {file_path} ({format_size(os.path.getsize(file_path))})"
        except OSError:
            return f"{box} {file_path}"

    def _add_file_row(self, parent, file_path, group_id):
        item = self.tree.insert(parent, "end", text=self._file_row_text(file_path), tags=("file",))
        self.item_paths[item] = file_path
        self.item_groups[item] = group_id
        self.groups[group_id].append(file_path)

    def _scan_finished(self, duplicates):
        """Main thread: show the results of a finished scan."""
        self._finish_scan_controls()
        elapsed = time.time() - self.scan_start_time
        if duplicates is None:
            self.status_label.config(text="Scan cancelled by user.")
            return

        if not duplicates:
            self.tree.insert("", "end", text="No duplicates found.")
            self.status_label.config(text=f"Scan complete in {self._format_duration(elapsed)}. No duplicates found.")
            self._set_result_buttons(tk.DISABLED)
            return

        for i, (file_hash, locations) in enumerate(duplicates.items(), 1):
            parent = self.tree.insert("", "end", text=f"Duplicate {i} - Hash: {file_hash[:16]}...", open=True)
            self.groups[parent] = []
            if locations.get("is_same_dir"):
                for file_path in locations['files']:
                    self._add_file_row(parent, file_path, parent)
            else:
                dir1_node = self.tree.insert(parent, "end", text=f"First Directory ({len(locations['scan1'])} file(s))", open=True)
                for file_path in locations['scan1']:
                    self._add_file_row(dir1_node, file_path, parent)
                dir2_node = self.tree.insert(parent, "end", text=f"Second Directory ({len(locations['scan2'])} file(s))", open=True)
                for file_path in locations['scan2']:
                    if file_path in self.groups[parent]:
                        continue  # same file inside both folders: list it once
                    self._add_file_row(dir2_node, file_path, parent)

        self.status_label.config(
            text=f"Scan complete in {self._format_duration(elapsed)}! Found {len(duplicates)} duplicate group(s). "
                 "Double-click a file (or select it and press Space) to mark it for deletion."
        )
        self._set_result_buttons(tk.NORMAL)

    def _on_scan_progress(self, stage, processed, total):
        """Called on the worker thread (throttled by the core)."""
        elapsed = time.time() - self.scan_start_time
        if total and processed > 0:
            remaining = elapsed / processed * max(total - processed, 0)
            text = (f"{stage}: {processed}/{total} possible duplicates checked. "
                    f"Elapsed {self._format_duration(elapsed)}. ETA {self._format_duration(remaining)}.")
            percent = processed * 100.0 / total
        else:
            text = f"{stage}: {total} possible duplicates to check. Elapsed {self._format_duration(elapsed)}."
            percent = 0.0
        self.ui.call(self._show_progress, text, percent)

    def _show_progress(self, text, percent):
        if self.scan_button.instate(["disabled"]):
            if str(self.progress_bar.cget("mode")) != "determinate":
                self.progress_bar.stop()
                self.progress_bar.config(mode='determinate')
            self.progress_var.set(percent)
            self.runtime_label.config(text=text)
            self.status_label.config(text="Comparing files...")

    def _format_duration(self, seconds):
        if seconds is None:
            return "Unknown"
        seconds = int(seconds)
        minutes, sec = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours}h {minutes}m {sec}s"
        if minutes:
            return f"{minutes}m {sec}s"
        return f"{sec}s"

    def toggle_checkbox(self, event=None):
        """Mark or unmark the selected file rows for deletion."""
        for item in self.tree.selection():
            file_path = self.item_paths.get(item)
            if file_path is None:
                continue
            if file_path in self.selected_files:
                self.selected_files.discard(file_path)
                checked = False
            else:
                self.selected_files.add(file_path)
                checked = True
            self.tree.item(item, text=self._file_row_text(file_path, checked))
        return "break"

    def _set_result_buttons(self, state):
        self.delete_button.config(state=state)
        self.keep_newest_button.config(state=state)

    def select_all_but_newest(self):
        """Check every file except the most recently modified copy in each group."""
        to_delete = select_all_but_newest(self.groups)
        self.selected_files = set(to_delete)
        for item, file_path in self.item_paths.items():
            self.tree.item(item, text=self._file_row_text(file_path, file_path in self.selected_files))
        self.status_label.config(
            text=f"Selected {len(to_delete)} older cop{'y' if len(to_delete) == 1 else 'ies'}; "
                 "the newest file in each group is kept. Review, then click Move Selected to Recycle Bin."
        )

    def delete_selected_files(self):
        """Delete selected files with confirmation."""
        if not self.selected_files:
            messagebox.showwarning("No Selection", "Please select files by double-clicking them (or pressing Space), or click Select All But Newest.")
            return

        unsafe = unsafe_deletion_groups(self.groups, self.selected_files)
        if unsafe:
            names = "\n".join(self.tree.item(g, "text") for g in unsafe[:10])
            messagebox.showerror(
                "Keep at least one copy",
                "Every copy is selected in these group(s), so you would lose the file entirely:\n\n"
                f"{names}\n\nUnselect at least one file in each group.",
            )
            return

        files = sorted(self.selected_files)
        shown = "\n".join(files[:20])
        if len(files) > 20:
            shown += f"\n... and {len(files) - 20} more"
        confirm = messagebox.askyesno(
            "Confirm Move to Recycle Bin",
            f"Move these {len(files)} file(s) to the Recycle Bin?\n\n{shown}\n\n"
            "You can restore them from the Recycle Bin if needed."
        )
        if not confirm:
            return

        self.scan_button.config(state=tk.DISABLED)
        self._set_result_buttons(tk.DISABLED)
        self.progress_bar.config(mode='determinate')
        self.progress_var.set(0)
        self.status_label.config(text=f"Moving {len(files)} file(s) to the Recycle Bin...")
        threading.Thread(target=self._perform_delete, args=(files,), daemon=True).start()

    def _perform_delete(self, files):
        """Runs on a worker thread: no direct widget access here."""
        deleted = set()
        failed_files = []
        for i, file_path in enumerate(files, 1):
            if not os.path.exists(file_path):
                failed_files.append(f"{file_path} (not found)")
            else:
                try:
                    move_to_recycle_bin(file_path)
                    deleted.add(file_path)
                except Exception as e:  # never fall back to a permanent delete
                    failed_files.append(f"{file_path} ({e})")
            self.ui.call(self.progress_var.set, i * 100.0 / len(files))
        self.ui.call(self._delete_finished, deleted, failed_files)

    def _delete_finished(self, deleted, failed_files):
        self.progress_var.set(0)
        self.scan_button.config(state=tk.NORMAL)
        self._set_result_buttons(tk.NORMAL)
        self.selected_files.clear()
        self.refresh_tree_display(deleted)
        self.status_label.config(text=f"Moved {len(deleted)} file(s) to the Recycle Bin.")

        message = f"Done!\n\nMoved to the Recycle Bin: {len(deleted)} file(s)"
        if failed_files:
            message += f"\nCould not move: {len(failed_files)} file(s):\n"
            message += "\n".join(failed_files[:20])
        messagebox.showinfo("Move to Recycle Bin Complete", message)

    def refresh_tree_display(self, deleted=()):
        """Remove deleted files from the tree and uncheck everything else."""
        for item, file_path in list(self.item_paths.items()):
            if file_path in deleted:
                self.tree.delete(item)
                group_id = self.item_groups.pop(item)
                del self.item_paths[item]
                if group_id in self.groups and file_path in self.groups[group_id]:
                    self.groups[group_id].remove(file_path)
            else:
                self.tree.item(item, text=self._file_row_text(file_path))
        # Drop groups that no longer contain a duplicate.
        for group_id, paths in list(self.groups.items()):
            if len(paths) < 2:
                for item in [i for i, g in self.item_groups.items() if g == group_id]:
                    self.item_groups.pop(item, None)
                    self.item_paths.pop(item, None)
                self.tree.delete(group_id)
                del self.groups[group_id]
        if not self.groups:
            self._set_result_buttons(tk.DISABLED)


def main():
    root = tk.Tk()
    app = DuplicateFinderGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
