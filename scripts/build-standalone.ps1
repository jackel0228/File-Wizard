Param(
    [string]$VenvPath = ".\.venv",
    [switch]$Clean
)

# The scripts live in scripts\, so the project root is one level up.
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot

try {
    $python = Join-Path $VenvPath "Scripts\python.exe"
    if (-not (Test-Path $python)) {
        Write-Host "Local venv python not found, falling back to system python."
        $python = "python"
    }

    Write-Host "Using Python: $python"

    & $python -m pip install --upgrade pip pyinstaller
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to install build dependencies."
    }

    if ($Clean) {
        Write-Host "Cleaning previous build artifacts..."
        Remove-Item -Recurse -Force dist build __pycache__ file_wizard.spec -ErrorAction SilentlyContinue
    }

    Write-Host "Building standalone executable..."
    & $python -m PyInstaller --noconfirm --onefile --windowed --name "FileWizard" --paths "src" run_file_wizard.py
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller build failed."
    }

    Write-Host "Standalone executable created: dist\FileWizard.exe" -ForegroundColor Green
} finally {
    Pop-Location
}
