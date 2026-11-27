# SIBERIA / NET launcher (PowerShell). Usage: .\start.ps1 [-Gpu]
param([switch]$Gpu)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$venv = if ($Gpu) { ".venv-gpu" } else { ".venv" }
$streamlit = Join-Path $venv "Scripts\streamlit.exe"
if (-not (Test-Path $streamlit)) {
    Write-Host "Окружение $venv не найдено. Сначала: powershell -ExecutionPolicy Bypass -File scripts\setup.ps1" -ForegroundColor Red
    exit 1
}
& $streamlit run ui\app.py
