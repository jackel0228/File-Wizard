Param(
	[string]$RequirementsFile = "requirements.txt"
)

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
	Write-Error "Python is not installed or not on PATH."
	exit 1
}

try {
	python -m pip install --upgrade pip
	python -m pip install -r $RequirementsFile
	Write-Host "Dependencies installed successfully." -ForegroundColor Green
} catch {
	Write-Error "Failed to install dependencies: $_"
	exit 1
}
