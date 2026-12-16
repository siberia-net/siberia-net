# KARDON development environment: keep active temp/caches off the system SSD.
# Dot-source in a shell: . .\tools\activate_dev.ps1
$Root = Split-Path -Parent $PSScriptRoot
$work = if ($env:KARDON_WORK_DIR) { $env:KARDON_WORK_DIR } else { 'E:\KARDON_WORK' }
$cache = if ($env:KARDON_CACHE_ROOT) { $env:KARDON_CACHE_ROOT } else { 'E:\CACHE' }
foreach ($p in @("$work\temp", "$cache\uv", "$cache\huggingface", "$cache\torch")) {
    New-Item -ItemType Directory -Force -Path $p | Out-Null
}
$env:TEMP = "$work\temp"
$env:TMP = "$work\temp"
$env:TMPDIR = "$work\temp"
$env:UV_CACHE_DIR = "$cache\uv"
$env:HF_HOME = "$cache\huggingface"
$env:TORCH_HOME = "$cache\torch"
if (-not $env:PLAYWRIGHT_BROWSERS_PATH) { $env:PLAYWRIGHT_BROWSERS_PATH = "$cache\ms-playwright" }
if (-not $env:CARGO_BUILD_JOBS) { $env:CARGO_BUILD_JOBS = '4' }
if (-not $env:KARDON_ARCHIVE_ROOT) { $env:KARDON_ARCHIVE_ROOT = 'D:\ARCHIVE' }
$env:PYTHONPATH = $Root
Write-Host "KARDON dev env: TEMP=$env:TEMP UV=$env:UV_CACHE_DIR HF=$env:HF_HOME"
