import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from tkinter import ttk
import threading
import os
import time
from .core import scan_directory, find_duplicates, count_files
from pathlib import Path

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
        
        self.delete_button = ttk.Button(button_frame, text="Delete Selected Files", command=self.delete_selected_files, state=tk.DISABLED)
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
        
        # Dictionary to track selected files
        self.selected_files = set()
        
        # Stop event for canceling scans
        self.stop_event = threading.Event()
        
        # Bind checkbox clicks
        self.tree.bind('<space>', self.toggle_checkbox)
        
    def browse_dir1(self):
        directory = filedialog.askdirectory(title="Select First Directory")
        if directory:
            self.dir1_var.set(directory)
    
    def browse_dir2(self):
        directory = filedialog.askdirectory(title="Select Second Directory")
        if directory:
            self.dir2_var.set(directory)
    
    def update_status(self, message):
        self.status_label.config(text=message)
        self.root.update_idletasks()
    
    def clear_results(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.selected_files.clear()
        self.status_label.config(text="")
        self.scan_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        self.delete_button.config(state=tk.DISABLED)
    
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
        
        # Reset stop event
        self.stop_event.clear()
        
        # Disable scan button and start progress
        self.scan_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.progress_bar.start()
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.selected_files.clear()
        self.update_status("Scanning directories...")
        self.runtime_label.config(text="Estimating runtime...")
        
        # Run scan in separate thread to avoid freezing UI
        skip_empty = self.skip_empty_var.get()
        include_subfolders = self.include_subfolders_var.get()
        exclude_ext = self.exclude_extension_var.get().strip()
        thread = threading.Thread(target=self._perform_scan, args=(dir1, dir2, skip_empty, include_subfolders, exclude_ext))
        thread.daemon = True
        thread.start()
    
    def _perform_scan(self, dir1, dir2, skip_empty=True, include_subfolders=True, exclude_ext=""):
        try:
            # Parse exclude extensions
            exclude_extensions = None
            if exclude_ext:
                exclude_extensions = [ext.strip() for ext in exclude_ext.split(',') if ext.strip()]
                # Ensure extensions start with a dot
                exclude_extensions = [ext if ext.startswith('.') else f".{ext}" for ext in exclude_extensions]
            
            self.update_status("Scanning first directory...")
            min_size = 1 if skip_empty else 0
            self.scan_start_time = time.time()
            self.dir1_total = count_files(
                dir1,
                min_file_size=min_size,
                exclude_extensions=exclude_extensions,
                stop_event=self.stop_event,
                include_subfolders=include_subfolders,
            )
            index1 = scan_directory(
                dir1,
                min_file_size=min_size,
                exclude_extensions=exclude_extensions,
                stop_event=self.stop_event,
                progress_callback=lambda processed, total: self._on_scan_progress(processed, total, "First directory"),
                include_subfolders=include_subfolders,
            )
            
            if self.stop_event.is_set():
                self.update_status("Scan cancelled by user.")
                return
            
            self.update_status("Scanning second directory...")
            self.scan_start_time = time.time()
            self.dir2_total = count_files(
                dir2,
                min_file_size=min_size,
                exclude_extensions=exclude_extensions,
                stop_event=self.stop_event,
                include_subfolders=include_subfolders,
            )
            index2 = scan_directory(
                dir2,
                min_file_size=min_size,
                exclude_extensions=exclude_extensions,
                stop_event=self.stop_event,
                progress_callback=lambda processed, total: self._on_scan_progress(processed, total, "Second directory"),
                include_subfolders=include_subfolders,
            )
            
            if self.stop_event.is_set():
                self.update_status("Scan cancelled by user.")
                return
            
            self.update_status("Comparing files...")
            duplicates = find_duplicates(index1, index2, dir1, dir2)
            
            self.selected_files.clear()
            
            if duplicates:
                for i, (file_hash, locations) in enumerate(duplicates.items(), 1):
                    # Create parent node for each duplicate group
                    parent = self.tree.insert("", "end", text=f"Duplicate {i} - Hash: {file_hash[:16]}...", open=True)
                    
                    if locations.get("is_same_dir"):
                        # Same directory: show all duplicate files together
                        for file_path in locations['files']:
                            try:
                                size = os.path.getsize(file_path)
                                size_kb = size / 1024
                                size_str = f"{size_kb:.1f} KB" if size_kb < 1024 else f"{size_kb/1024:.1f} MB"
                                display_text = f"☐ {file_path} ({size_str})"
                            except:
                                display_text = f"☐ {file_path}"
                            self.tree.insert(parent, "end", text=display_text, tags=("file",))
                    else:
                        # Different directories: show files by directory
                        dir1_node = self.tree.insert(parent, "end", text=f"First Directory ({len(locations['scan1'])} file(s))", open=True)
                        for file_path in locations['scan1']:
                            try:
                                size = os.path.getsize(file_path)
                                size_kb = size / 1024
                                size_str = f"{size_kb:.1f} KB" if size_kb < 1024 else f"{size_kb/1024:.1f} MB"
                                display_text = f"☐ {file_path} ({size_str})"
                            except:
                                display_text = f"☐ {file_path}"
                            self.tree.insert(dir1_node, "end", text=display_text, tags=("file",))
                        
                        # Add second directory files
                        dir2_node = self.tree.insert(parent, "end", text=f"Second Directory ({len(locations['scan2'])} file(s))", open=True)
                        for file_path in locations['scan2']:
                            try:
                                size = os.path.getsize(file_path)
                                size_kb = size / 1024
                                size_str = f"{size_kb:.1f} KB" if size_kb < 1024 else f"{size_kb/1024:.1f} MB"
                                display_text = f"☐ {file_path} ({size_str})"
                            except:
                                display_text = f"☐ {file_path}"
                            self.tree.insert(dir2_node, "end", text=display_text, tags=("file",))
                
                self.update_status(f"Scan complete! Found {len(duplicates)} duplicate file(s). Click files and press Space to select.")
                self.delete_button.config(state=tk.NORMAL)
            else:
                self.tree.insert("", "end", text="No duplicates found.")
                self.update_status("Scan complete! No duplicates found.")
                self.delete_button.config(state=tk.DISABLED)
        
        except Exception as e:
            self.tree.insert("", "end", text=f"Error: {str(e)}")
            self.update_status(f"Error: {str(e)}")
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
        
        finally:
            self.progress_bar.stop()
            self.scan_button.config(state=tk.NORMAL)
            self.runtime_label.config(text="")
    
    def _on_scan_progress(self, processed, total, stage):
        elapsed = time.time() - self.scan_start_time
        if total and total > 0 and processed > 0:
            average = elapsed / processed
            remaining = average * max(total - processed, 0)
            eta_text = self._format_duration(remaining)
            self.root.after(0, lambda: self.runtime_label.config(
                text=f"{stage}: {processed}/{total} files. Elapsed {self._format_duration(elapsed)}. ETA {eta_text}."
            ))
        else:
            self.root.after(0, lambda: self.runtime_label.config(
                text=f"{stage}: {processed} files processed. Elapsed {self._format_duration(elapsed)}."
            ))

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

    def toggle_checkbox(self, event):
        """Toggle checkbox state when space is pressed on a file item."""
        selection = self.tree.selection()
        if not selection:
            return
        
        item = selection[0]
        current_text = self.tree.item(item, "text")
        
        # Only toggle if it's a file item (contains checkbox)
        if current_text.startswith("☐") or current_text.startswith("☑"):
            file_path = current_text[2:]  # Remove checkbox symbol
            
            if file_path in self.selected_files:
                # Unselect
                self.selected_files.remove(file_path)
                new_text = f"☐ {file_path}"
            else:
                # Select
                self.selected_files.add(file_path)
                new_text = f"☑ {file_path}"
            
            self.tree.item(item, text=new_text)
    
    def delete_selected_files(self):
        """Delete selected files with confirmation."""
        if not self.selected_files:
            messagebox.showwarning("No Selection", "Please select files to delete by clicking them and pressing Space.")
            return
        
        # Show confirmation dialog
        file_list = "\n".join(sorted(self.selected_files))
        confirm = messagebox.askyesno(
            "Confirm Deletion",
            f"Are you sure you want to delete these {len(self.selected_files)} file(s)?\n\n{file_list}\n\nThis action cannot be undone."
        )
        
        if not confirm:
            return
        
        deleted_count = 0
        failed_count = 0
        failed_files = []
        
        for file_path in self.selected_files:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                    deleted_count += 1
                else:
                    failed_count += 1
                    failed_files.append(f"{file_path} (not found)")
            except Exception as e:
                failed_count += 1
                failed_files.append(f"{file_path} ({str(e)})")
        
        # Clear selection and refresh display
        self.selected_files.clear()
        self.refresh_tree_display()
        
        # Show result message
        message = f"Deletion complete!\n\nSuccessfully deleted: {deleted_count} file(s)"
        if failed_count > 0:
            message += f"\nFailed to delete: {failed_count} file(s):\n"
            message += "\n".join(failed_files)
        
        messagebox.showinfo("Deletion Complete", message)
    
    def refresh_tree_display(self):
        """Refresh the tree display to remove unchecked boxes."""
        for item in self.tree.get_children():
            self.update_tree_item(item)
    
    def update_tree_item(self, item):
        """Recursively update tree items to remove unselected files."""
        text = self.tree.item(item, "text")
        
        # If it's a file item that's unselected and has ☐, update display
        if text.startswith("☐"):
            # Keep as is for visibility
            pass
        
        # Recursively update children
        for child in self.tree.get_children(item):
            self.update_tree_item(child)

def main():
    root = tk.Tk()
    app = DuplicateFinderGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
