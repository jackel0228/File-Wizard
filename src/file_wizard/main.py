import tkinter as tk
from tkinter import ttk
import os

from .duplicate_finder.gui import DuplicateFinderGUI
from .file_organizer.gui import FileOrganizerGUI

class UnifiedToolApp:
    def __init__(self, root):
        self.root = root
        self.root.title("File Management Tools Suite")
        self.root.geometry("950x750")
        self.root.minsize(900, 650)
        self.root.resizable(True, True)
        
        # Create notebook (tabbed interface)
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Tab 1: Duplicate Finder
        duplicate_tab = ttk.Frame(self.notebook)
        self.notebook.add(duplicate_tab, text="Duplicate Finder")
        self.duplicate_app = DuplicateFinderGUI(duplicate_tab)
        
        # Tab 2: File Organizer
        organizer_tab = ttk.Frame(self.notebook)
        self.notebook.add(organizer_tab, text="File Organizer")
        self.file_organizer_app = FileOrganizerGUI(organizer_tab)
        
        # Status bar at bottom
        status_frame = ttk.Frame(root)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM, padx=5, pady=5)
        
        ttk.Label(status_frame, text="File Wizard - Select a tool from the tabs above", 
                 foreground="gray").pack(side=tk.LEFT)

def main():
    root = tk.Tk()
    app = UnifiedToolApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
