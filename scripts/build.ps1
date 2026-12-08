$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root
if (-not (Test-Path ".venv")) {
    & ".\scripts\install.ps1"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& ".\.venv\Scripts\python.exe" -m pip install -e ".[dev]"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& ".\.venv\Scripts\python.exe" -m pytest
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& ".\.venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean "packaging\stt-dictator.spec"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "`nBuilt dist\STT Dictator\STT Dictator.exe" -ForegroundColor Green
