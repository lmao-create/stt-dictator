param(
    [ValidateSet("small", "medium")]
    [string]$Model = "small"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Models = Join-Path $Root "models"
New-Item -ItemType Directory -Force -Path $Models | Out-Null
$Destination = Join-Path $Models "ggml-$Model.bin"
if (Test-Path $Destination) {
    Write-Host "Already exists: $Destination"
    exit 0
}
$Uri = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-$Model.bin"
Write-Host "Downloading $Model model to $Destination (large file)..."
Invoke-WebRequest -Uri $Uri -OutFile "$Destination.download"
Move-Item "$Destination.download" $Destination
Write-Host "Model installed: $Destination" -ForegroundColor Green
