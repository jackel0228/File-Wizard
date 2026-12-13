Param(
    [string]$InnoSetupPath = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
)

# The scripts live in scripts\, so the project root is one level up.
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot

try {
    $installerScript = Join-Path $projectRoot "installer\FileWizardInstaller.iss"
    $exePath = Join-Path $projectRoot "dist\FileWizard.exe"

    if (-not (Test-Path $exePath)) {
        Write-Error "Executable not found. Run scripts\build-standalone.ps1 first."
        exit 1
    }

    if (-not (Test-Path $InnoSetupPath)) {
        Write-Error "Inno Setup compiler not found at $InnoSetupPath. Please install Inno Setup or set -InnoSetupPath."
        exit 1
    }

    Write-Host "Building installer using Inno Setup: $InnoSetupPath"
    & $InnoSetupPath $installerScript
    if ($LASTEXITCODE -ne 0) {
        throw "Installer build failed."
    }

    Write-Host "Installer created successfully." -ForegroundColor Green
} finally {
    Pop-Location
}
