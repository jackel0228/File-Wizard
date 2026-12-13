import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import threading
import os

from ..common import UiDispatcher, format_size, parse_extensions
from .core import scan_directory_for_file_sets, organize_file_sets

UNCHECKED = "\u2610"
CHECKED = "\u2611"

class FileOrganizerGUI:
    def __init__(self, root):
        self.root = root
        
        # Only set window properties if this is a standalone window
        if isinstance(root, tk.Tk):
            self.root.title("File Organizer")
            self.root.geometry("900x700")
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
        main_frame.rowconfigure(9, weight=1)  # Give weight to tree view row
        
        # Source Directory section
        ttk.Label(main_frame, text="Source Directory (where to find files):", font=("Arial", 10, "bold")).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 5))
        
        self.source_dir_var = tk.StringVar()
        ttk.Entry(main_frame, textvariable=self.source_dir_var, width=80).grid(row=1, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        ttk.Button(main_frame, text="Browse", command=self.browse_source_dir).grid(row=1, column=1, sticky=tk.W)
        
        # Output Directory section
        ttk.Label(main_frame, text="Output Directory (where to create organized folders):", font=("Arial", 10, "bold")).grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=(10, 5))
        
        self.output_dir_var = tk.StringVar()
        ttk.Entry(main_frame, textvariable=self.output_dir_var, width=80).grid(row=3, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        ttk.Button(main_frame, text="Browse", command=self.browse_output_dir).grid(row=3, column=1, sticky=tk.W)
        
        # Buttons frame
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        self.scan_button = ttk.Button(button_frame, text="Scan for File Sets", command=self.scan_for_file_sets)
        self.scan_button.pack(side=tk.LEFT, padx=5)
        
        self.stop_button = ttk.Button(button_frame, text="Stop", command=self.stop_scan, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=5)
        
        self.organize_button = ttk.Button(button_frame, text="Organize Selected Sets", command=self.organize_selected_sets, state=tk.DISABLED)
        self.organize_button.pack(side=tk.LEFT, padx=5)
        
        self.clear_button = ttk.Button(button_frame, text="Clear Results", command=self.clear_results)
        self.clear_button.pack(side=tk.LEFT, padx=5)
        
        # Extension filter frame - on its own row below buttons
        filter_frame = ttk.LabelFrame(main_frame, text="File Type Filters (optional)", padding="5")
        filter_frame.grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        # Include filter
        self.filter_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(filter_frame, text="Only search for CAD files", variable=self.filter_var).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(filter_frame, text="Include: ").pack(side=tk.LEFT, padx=(0, 5))
        self.extension_var = tk.StringVar(value=".ppf, .min, .nc, .sldprt")
        ttk.Entry(filter_frame, textvariable=self.extension_var, width=35).pack(side=tk.LEFT, padx=(0, 5))
        
        # Exclude filter
        ttk.Label(filter_frame, text="Exclude: ").pack(side=tk.LEFT, padx=(10, 5))
        self.exclude_extension_var = tk.StringVar(value="")
        ttk.Entry(filter_frame, textvariable=self.exclude_extension_var, width=35).pack(side=tk.LEFT, padx=(0, 5))
        
        # Progress bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(main_frame, variable=self.progress_var, maximum=100, mode='indeterminate')
        self.progress_bar.grid(row=6, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(5, 0))
        
        # Status label
        self.status_label = ttk.Label(main_frame, text="", foreground="blue", font=("Arial", 9))
        self.status_label.grid(row=7, column=0, columnspan=2, sticky=tk.W, pady=(5, 0))
        
        # Results section
        ttk.Label(main_frame, text="File Sets Found (check boxes to select for organization):", font=("Arial", 10, "bold")).grid(row=8, column=0, columnspan=3, sticky=(tk.W, tk.N), pady=(10, 5))
        
        # Treeview for results
        self.tree = ttk.Treeview(main_frame, height=20)
        self.tree.grid(row=9, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        
        # Add scrollbar to treeview
        scrollbar = ttk.Scrollbar(main_frame, orient=tk.VERTICAL, command=self.tree.yview)
        scrollbar.grid(row=9, column=1, sticky=(tk.N, tk.S))
        self.tree.configure(yscroll=scrollbar.set)
        
        # Track selected file sets
        self.selected_sets = set()
        self.file_sets = {}
        self.item_sets = {}  # tree item id of a set header -> set name

        # Worker threads hand UI updates to the main thread through this.
        self.ui = UiDispatcher(main_frame)
        
        # Stop event for canceling scans
        self.stop_event = threading.Event()
        
        # Bind checkbox clicks
        self.tree.bind('<space>', self.toggle_checkbox)
        self.tree.bind('<Double-1>', self.toggle_checkbox)
    
    def browse_source_dir(self):
        directory = filedialog.askdirectory(title="Select Source Directory")
        if directory:
            self.source_dir_var.set(directory)
    
    def browse_output_dir(self):
        directory = filedialog.askdirectory(title="Select Output Directory")
        if directory:
            self.output_dir_var.set(directory)
    
    def update_status(self, message):
        """Set the status line. Safe to call from any thread."""
        if threading.current_thread() is threading.main_thread():
            self.status_label.config(text=message)
        else:
            self.ui.call(self.status_label.config, text=message)
    
    def clear_results(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.selected_sets.clear()
        self.file_sets.clear()
        self.item_sets.clear()
        self.status_label.config(text="")
        self.scan_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        self.organize_button.config(state=tk.DISABLED)
    
    def stop_scan(self):
        """Stop the ongoing scan."""
        self.stop_event.set()
        self.stop_button.config(state=tk.DISABLED)
        self.update_status("Stopping scan...")
    
    def scan_for_file_sets(self):
        source_dir = self.source_dir_var.get().strip()
        
        if not source_dir:
            messagebox.showerror("Error", "Please select a source directory.")
            return
        
        if not os.path.isdir(source_dir):
            messagebox.showerror("Error", f"Invalid source directory: {source_dir}")
            return
        
        # Get filter settings
        use_filter = self.filter_var.get()
        target_extensions = None
        exclude_extensions = None
        
        if use_filter:
            # e.g. ".ppf, .min, .nc, .sldprt" -> [".ppf", ".min", ".nc", ".sldprt"]
            target_extensions = parse_extensions(self.extension_var.get())
        exclude_extensions = parse_extensions(self.exclude_extension_var.get())
        
        # Disable scan button and start progress
        self.stop_event.clear()
        self.scan_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.progress_bar.start()
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.selected_sets.clear()
        self.item_sets.clear()
        self.file_sets = {}
        self.organize_button.config(state=tk.DISABLED)
        self.update_status("Scanning for file sets...")
        
        # Run scan in separate thread (recursive=True is always on)
        thread = threading.Thread(target=self._perform_scan, args=(source_dir, target_extensions, exclude_extensions, self.stop_event))
        thread.daemon = True
        thread.start()
    
    def _perform_scan(self, source_dir, target_extensions=None, exclude_extensions=None, stop_event=None):
        """Runs on a worker thread: no direct widget access here."""
        try:
            file_sets = scan_directory_for_file_sets(source_dir, target_extensions, exclude_extensions, recursive=True, stop_event=stop_event)
        except Exception as e:
            self.ui.call(self._scan_failed, e)
            return
        if stop_event and stop_event.is_set():
            self.ui.call(self._scan_finished, None)
        else:
            self.ui.call(self._scan_finished, file_sets)

    def _finish_scan_controls(self):
        self.progress_bar.stop()
        self.scan_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)

    def _scan_failed(self, error):
        self._finish_scan_controls()
        self.tree.insert("", "end", text=f"Error: {error}")
        self.status_label.config(text=f"Error: {error}")
        messagebox.showerror("Error", f"An error occurred: {error}")

    def _set_row_text(self, index, set_name, checked):
        box = CHECKED if checked else UNCHECKED
        return f"{box} Set {index}: {set_name} ({len(self.file_sets[set_name])} files)"

    def _scan_finished(self, file_sets):
        """Main thread: show the results of a finished scan."""
        self._finish_scan_controls()
        if file_sets is None:
            self.status_label.config(text="Scan cancelled by user.")
            return

        self.file_sets = file_sets
        if not file_sets:
            self.tree.insert("", "end", text="No matching file sets found.")
            self.status_label.config(text="No file sets found.")
            self.organize_button.config(state=tk.DISABLED)
            return

        for i, (set_name, file_paths) in enumerate(sorted(file_sets.items(), key=lambda kv: kv[0].lower()), 1):
            parent = self.tree.insert("", "end", text=self._set_row_text(i, set_name, False), open=True)
            self.item_sets[parent] = (i, set_name)
            for file_path in file_paths:
                file_name = os.path.basename(file_path)
                directory = os.path.dirname(file_path)
                truncated_dir = "..." + directory[-47:] if len(directory) > 50 else directory
                try:
                    size_str = format_size(os.path.getsize(file_path))
                    display_text = f"{file_name}    \U0001F4C1 {truncated_dir} ({size_str})"
                except OSError:
                    display_text = f"{file_name}    \U0001F4C1 {truncated_dir}"
                self.tree.insert(parent, "end", text=display_text, tags=("file",))

        self.status_label.config(
            text=f"Found {len(file_sets)} file set(s). Double-click a set name (or select it and press Space) to select it."
        )
        self.organize_button.config(state=tk.NORMAL)

    def toggle_checkbox(self, event=None):
        """Select or unselect the highlighted set(s). Clicking a file row toggles its set."""
        for item in self.tree.selection():
            header = item if item in self.item_sets else self.tree.parent(item)
            if header not in self.item_sets:
                continue
            index, set_name = self.item_sets[header]
            if set_name in self.selected_sets:
                self.selected_sets.discard(set_name)
                checked = False
            else:
                self.selected_sets.add(set_name)
                checked = True
            self.tree.item(header, text=self._set_row_text(index, set_name, checked))
        return "break"

    def organize_selected_sets(self):
        """Organize selected file sets."""
        output_dir = self.output_dir_var.get().strip()

        if not output_dir:
            messagebox.showerror("Error", "Please select an output directory.")
            return

        if not os.path.isdir(output_dir):
            messagebox.showerror("Error", f"Invalid output directory: {output_dir}")
            return

        if not self.selected_sets:
            messagebox.showwarning("No Selection", "Please select file sets to organize by double-clicking them (or pressing Space).")
            return

        sets_to_organize = {name: paths for name, paths in self.file_sets.items() if name in self.selected_sets}

        names = sorted(sets_to_organize.keys())
        shown = "\n".join(names[:20])
        if len(names) > 20:
            shown += f"\n... and {len(names) - 20} more"
        confirm = messagebox.askyesno(
            "Confirm Organization",
            f"Create folders and copy {len(sets_to_organize)} file set(s)?\n\n{shown}\n\nDestination: {output_dir}"
        )
        if not confirm:
            return

        self.organize_button.config(state=tk.DISABLED)
        self.progress_bar.start()
        self.update_status("Organizing file sets...")

        thread = threading.Thread(target=self._perform_organize, args=(sets_to_organize, output_dir), daemon=True)
        thread.start()

    def _perform_organize(self, sets_to_organize, output_dir):
        """Runs on a worker thread: no direct widget access here."""
        try:
            results = organize_file_sets(sets_to_organize, output_dir)
        except Exception as e:
            self.ui.call(self._organize_finished, None, e)
            return
        self.ui.call(self._organize_finished, results, None)

    def _organize_finished(self, results, error):
        self.progress_bar.stop()
        self.organize_button.config(state=tk.NORMAL)
        if error is not None:
            self.status_label.config(text=f"Error: {error}")
            messagebox.showerror("Error", f"An error occurred during organization: {error}")
            return

        successes = sum(1 for success, _ in results.values() if success)
        failures = len(results) - successes
        message = f"Organization complete!\n\nSuccessful: {successes}\nFailed: {failures}"
        notes = [f"- {name}: {msg}" for name, (success, msg) in results.items() if not success or "renamed" in msg]
        if notes:
            message += "\n\nDetails:\n" + "\n".join(notes[:20])
        self.status_label.config(text="Organization complete!")
        messagebox.showinfo("Organization Complete", message)

        # Unselect everything that was organized.
        self.selected_sets.clear()
        for header, (index, set_name) in self.item_sets.items():
            self.tree.item(header, text=self._set_row_text(index, set_name, False))


def main():
    root = tk.Tk()
    app = FileOrganizerGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
