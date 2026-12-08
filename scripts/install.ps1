$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

if (-not (Test-Path ".venv")) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& ".\.venv\Scripts\python.exe" -m pip install -e .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if (-not (Test-Path "config.toml")) {
    Copy-Item "config.example.toml" "config.toml"
}
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
}
Write-Host "`nSTT Dictator installed. Add whisper.cpp/model files or cloud keys, then run .\run.ps1" -ForegroundColor Green
