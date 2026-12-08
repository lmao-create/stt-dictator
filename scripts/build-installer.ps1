$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

if (-not (Test-Path "dist\STT Dictator\STT Dictator.exe")) {
    Write-Host "Build the application first with .\scripts\build.ps1" -ForegroundColor Yellow
    exit 1
}

$Makensis = Join-Path $Root ".tools\nsis-dist\nsis-3.11\makensis.exe"
if (-not (Test-Path $Makensis)) {
    $Tools = Join-Path $Root ".tools"
    $Archive = Join-Path $Tools "nsis-3.11.zip"
    New-Item -ItemType Directory -Force -Path $Tools | Out-Null
    Write-Host "Downloading project-local NSIS 3.11..."
    Invoke-WebRequest -Uri "https://github.com/tauri-apps/binary-releases/releases/download/nsis-3.11/nsis-3.11.zip" -OutFile $Archive
    Expand-Archive -Path $Archive -DestinationPath (Join-Path $Tools "nsis-dist") -Force
}

& $Makensis /V4 "packaging\installer.nsi"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$Installer = Get-Item "dist\STT-Dictator-Setup.exe"
$Hash = Get-FileHash $Installer.FullName -Algorithm SHA256
Write-Host "`nInstaller: $($Installer.FullName)" -ForegroundColor Green
Write-Host "Size: $([math]::Round($Installer.Length / 1MB, 1)) MB"
Write-Host "SHA256: $($Hash.Hash)"
