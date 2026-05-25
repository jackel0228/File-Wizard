import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import threading
import os
from .core import scan_directory_for_file_sets, organize_file_sets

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
        
        # Stop event for canceling scans
        self.stop_event = threading.Event()
        
        # Bind checkbox clicks
        self.tree.bind('<space>', self.toggle_checkbox)
    
    def browse_source_dir(self):
        directory = filedialog.askdirectory(title="Select Source Directory")
        if directory:
            self.source_dir_var.set(directory)
    
    def browse_output_dir(self):
        directory = filedialog.askdirectory(title="Select Output Directory")
        if directory:
            self.output_dir_var.set(directory)
    
    def update_status(self, message):
        self.status_label.config(text=message)
        self.root.update_idletasks()
    
    def clear_results(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.selected_sets.clear()
        self.file_sets.clear()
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
            ext_str = self.extension_var.get().strip()
            if ext_str:
                # Parse extension string (e.g., ".ppf, .min, .nc, .sldprt")
                target_extensions = [ext.strip() if ext.startswith('.') else f".{ext}" 
                                   for ext in ext_str.split(',')]
        
        # Get exclusion filter settings
        exclude_str = self.exclude_extension_var.get().strip()
        if exclude_str:
            # Parse exclusion extension string
            exclude_extensions = [ext.strip() if ext.startswith('.') else f".{ext}" 
                                for ext in exclude_str.split(',')]
        
        # Disable scan button and start progress
        self.stop_event.clear()
        self.scan_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.progress_bar.start()
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.selected_sets.clear()
        self.update_status("Scanning for file sets...")
        
        # Run scan in separate thread (recursive=True is always on)
        thread = threading.Thread(target=self._perform_scan, args=(source_dir, target_extensions, exclude_extensions, self.stop_event))
        thread.daemon = True
        thread.start()
    
    def _perform_scan(self, source_dir, target_extensions=None, exclude_extensions=None, stop_event=None):
        try:
            # Always use recursive=True for consistency with Duplicate Finder
            self.file_sets = scan_directory_for_file_sets(source_dir, target_extensions, exclude_extensions, recursive=True, stop_event=stop_event)
            
            # Check if scan was stopped
            if stop_event and stop_event.is_set():
                self.update_status("Scan cancelled by user.")
                self.progress_bar.stop()
                self.scan_button.config(state=tk.NORMAL)
                self.stop_button.config(state=tk.DISABLED)
                return
            
            if self.file_sets:
                for i, (base_name, file_paths) in enumerate(self.file_sets.items(), 1):
                    # Check for stop event again
                    if stop_event and stop_event.is_set():
                        self.update_status("Scan cancelled by user.")
                        self.progress_bar.stop()
                        self.scan_button.config(state=tk.NORMAL)
                        self.stop_button.config(state=tk.DISABLED)
                        return
                    
                    # Create parent node
                    parent = self.tree.insert("", "end", text=f"Set {i}: {base_name}", open=True)
                    
                    # Add files in this set
                    for file_path in sorted(file_paths):
                        try:
                            size = os.path.getsize(file_path)
                            size_kb = size / 1024
                            size_str = f"{size_kb:.1f} KB" if size_kb < 1024 else f"{size_kb/1024:.1f} MB"
                            file_name = os.path.basename(file_path)
                            
                            # Get directory and truncate if needed
                            directory = os.path.dirname(file_path)
                            # Truncate long paths to ~50 chars with ellipsis
                            if len(directory) > 50:
                                truncated_dir = "..." + directory[-47:]
                            else:
                                truncated_dir = directory
                            
                            display_text = f"☐ {file_name}\n    📁 {truncated_dir} ({size_str})"
                        except:
                            file_name = os.path.basename(file_path)
                            display_text = f"☐ {file_name}"
                        
                        self.tree.insert(parent, "end", text=display_text, tags=("file",))
                
                self.update_status(f"Found {len(self.file_sets)} file set(s). Click set names and press Space to select.")
                self.organize_button.config(state=tk.NORMAL)
            else:
                self.tree.insert("", "end", text="No matching file sets found.")
                self.update_status("No file sets found.")
                self.organize_button.config(state=tk.DISABLED)
        
        except Exception as e:
            self.tree.insert("", "end", text=f"Error: {str(e)}")
            self.update_status(f"Error: {str(e)}")
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
        
        finally:
            self.progress_bar.stop()
            self.scan_button.config(state=tk.NORMAL)
            self.stop_button.config(state=tk.DISABLED)
    
    def toggle_checkbox(self, event):
        """Toggle checkbox state when space is pressed."""
        selection = self.tree.selection()
        if not selection:
            return
        
        item = selection[0]
        current_text = self.tree.item(item, "text")
        
        # Check if it's a set header (no checkbox symbol)
        if not current_text.startswith("☐") and not current_text.startswith("☑"):
            # This is a parent set node - extract the set name
            if current_text.startswith("Set "):
                # Parse the set name from "Set N: basename"
                parts = current_text.split(": ", 1)
                if len(parts) == 2:
                    set_name = parts[1]
                    
                    if set_name in self.selected_sets:
                        self.selected_sets.remove(set_name)
                        new_text = current_text.replace("☑", "☐")
                        if "☑" not in current_text:
                            new_text = f"☐ {current_text}"
                    else:
                        self.selected_sets.add(set_name)
                        new_text = f"☑ {current_text}"
                    
                    self.tree.item(item, text=new_text)
    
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
            messagebox.showwarning("No Selection", "Please select file sets to organize by clicking them and pressing Space.")
            return
        
        # Build the sets to organize
        sets_to_organize = {name: paths for name, paths in self.file_sets.items() if name in self.selected_sets}
        
        # Show confirmation
        file_list = "\n".join(sorted(sets_to_organize.keys()))
        confirm = messagebox.askyesno(
            "Confirm Organization",
            f"Create folders and copy {len(sets_to_organize)} file set(s)?\n\n{file_list}\n\nDestination: {output_dir}"
        )
        
        if not confirm:
            return
        
        # Organize
        self.organize_button.config(state=tk.DISABLED)
        self.progress_bar.start()
        self.update_status("Organizing file sets...")
        
        thread = threading.Thread(target=self._perform_organize, args=(sets_to_organize, output_dir))
        thread.daemon = True
        thread.start()
    
    def _perform_organize(self, sets_to_organize, output_dir):
        try:
            results = organize_file_sets(sets_to_organize, output_dir)
            
            # Count successes and failures
            successes = sum(1 for success, _ in results.values() if success)
            failures = sum(1 for success, _ in results.values() if not success)
            
            # Build message
            message = f"Organization complete!\n\nSuccessful: {successes}\nFailed: {failures}"
            
            if failures > 0:
                message += "\n\nFailed sets:\n"
                for name, (success, msg) in results.items():
                    if not success:
                        message += f"- {name}: {msg}\n"
            
            messagebox.showinfo("Organization Complete", message)
            self.update_status("Organization complete!")
            self.selected_sets.clear()
            
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred during organization: {str(e)}")
            self.update_status(f"Error: {str(e)}")
        
        finally:
            self.progress_bar.stop()
            self.organize_button.config(state=tk.NORMAL)

def main():
    root = tk.Tk()
    app = FileOrganizerGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
