# SIBERIA / NET — установка (Windows, PowerShell).
# По умолчанию ставит продукт + раздел «Объекты» (torch CPU нужен только для
# разового экспорта YOLOS в ONNX; после экспорта продукт работает на onnxruntime).
#
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Gpu
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Minimal -SkipModels
#
param(
    [switch]$Gpu,
    [switch]$Minimal,
    [switch]$WithMemory,
    [switch]$WithDev,
    [switch]$WithSegmentation,
    [switch]$SkipModels,
    [switch]$SkipTests
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "uv не найден. Установите: https://docs.astral.sh/uv/getting-started/installation/" -ForegroundColor Red
    exit 1
}

$venv = if ($Gpu) { ".venv-gpu" } else { ".venv" }
$python = Join-Path $venv "Scripts\python.exe"

Write-Host "== Python environment ($venv) ==" -ForegroundColor Cyan
if (-not (Test-Path $python)) {
    uv venv --python 3.14 $venv
}
uv pip install --python $python -r requirements.txt

if ($Gpu) {
    Write-Host "== GPU runtime: onnxruntime-gpu (CUDA 13, cuDNN) ==" -ForegroundColor Cyan
    uv pip uninstall --python $python onnxruntime
    uv pip install --python $python -r requirements-gpu.txt
}

if (-not $Minimal) {
    Write-Host "== Objects/export extras (torch CPU + transformers) ==" -ForegroundColor Cyan
    uv pip install --python $python -r requirements-objects.txt
}

if ($WithMemory) {
    Write-Host "== Developer memory (optional) ==" -ForegroundColor Cyan
    uv pip install --python $python -r requirements-memory.txt
    & $python -m memory.cli init
}

if ($WithDev) {
    Write-Host "== Dev/test extras ==" -ForegroundColor Cyan
    uv pip install --python $python -r requirements-dev.txt
}

if (-not $SkipModels) {
    Write-Host "== ONNX weights (PyroVision, Apache-2.0) ==" -ForegroundColor Cyan
    & $python scripts\fetch_model.py --all
    if (-not $Minimal) {
        Write-Host "== Export ViT fire/smoke and YOLOS to ONNX ==" -ForegroundColor Cyan
        & $python scripts\export_fire_smoke.py
        & $python scripts\export_yolos_onnx.py
    }
    if ($WithSegmentation) {
        Write-Host "== Semantic vegetation segmentation (DPT-Large, ~1.2 GB) ==" -ForegroundColor Cyan
        & $python scripts\fetch_segmentation_model.py
    }
}

Write-Host "== Demo fixtures ==" -ForegroundColor Cyan
& $python scripts\make_samples.py

if ($WithDev -and -not $SkipTests) {
    Write-Host "== Tests ==" -ForegroundColor Cyan
    & $python -m pytest -q
}

$streamlit = Join-Path $venv "Scripts\streamlit.exe"
Write-Host ""
Write-Host "Готово. Запуск: $streamlit run ui\app.py" -ForegroundColor Green
Write-Host "GPU-режим: повторный запуск с -Gpu создаёт отдельное окружение $venv" -ForegroundColor DarkGray
