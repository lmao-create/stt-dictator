$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = Join-Path $Root ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $Python)) {
    Write-Host "Run scripts\install.ps1 first." -ForegroundColor Yellow
    exit 1
}
Start-Process -FilePath $Python -ArgumentList "`"$Root\run.pyw`"", "--minimized" -WorkingDirectory $Root
