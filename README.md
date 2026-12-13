# File Wizard

A Tkinter-based file management toolkit that includes:

- **Duplicate Finder**: finds identical files in one folder (including subfolders), or files that exist in both of two folders, and lets you move the extra copies to the Recycle Bin (nothing is deleted permanently). "Select All But Newest" checks every copy except the most recently modified one in each group, and the app always refuses to remove every copy of a file.
- **File Organizer**: finds files that share a name but have different extensions (for example `bracket.nc`, `bracket.min` and `bracket.sldprt`) and copies each set into its own folder. Files are copied, never moved, and a same-named file is never overwritten.

In both result lists, double-click a row (or select it and press Space) to check it.

## How duplicate scanning works

Each folder is listed once. Only files whose size matches another file's are read at all. Those get a quick hash of their first 64 KB, and only files that still match are fully hashed (SHA-256), so large folders with few duplicates scan quickly.

## Layout

- `src/file_wizard/`: package source code
- `tests/`: unit tests
- `requirements.txt`: development dependencies

## Run

1. Install dependencies:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

2. Run the app:

```powershell
python -m file_wizard
```

## Standalone desktop app

1. Build the standalone executable:

```powershell
scripts\build-standalone.ps1
```

2. Create the Windows installer (requires Inno Setup):

```powershell
scripts\build-installer.ps1
```

The installer script expects the built executable at `dist\FileWizard.exe` and will compile `installer\FileWizardInstaller.iss` into an installer package.

## Tests

```powershell
python -m pytest
```

The core tests don't need tkinter. `tests/test_gui_smoke.py` drives the real windows and is skipped automatically where tkinter or a display isn't available.
