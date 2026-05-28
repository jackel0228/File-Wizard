# File Wizard

A Tkinter-based file management toolkit that includes:

- Duplicate file finder
- File organizer for grouped files with the same base name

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
