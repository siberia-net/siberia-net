param(
    [switch]$UserMode,
    [switch]$Gpu,
    [switch]$Objects,
    [switch]$Memory,
    [switch]$Dev,
    [switch]$Web,
    [switch]$Segmentation,
    [switch]$SkipModels,
    [switch]$SkipTests
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Ensure-Uv {
    if (Get-Command uv -ErrorAction SilentlyContinue) { return }
    Write-Host "Подготовка установщика..." -ForegroundColor Cyan
    Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        throw "Не удалось подготовить установщик. Проверьте интернет и повторите запуск."
    }
}

Ensure-Uv
$venv = if ($Gpu) { ".venv-gpu" } else { ".venv" }
$python = Join-Path $venv "Scripts\python.exe"
$req = if ($Web) { "requirements\requirements-analyzer.txt" } else { "requirements\requirements.txt" }

Write-Host "== Окружение ==" -ForegroundColor Cyan
if (-not (Test-Path $python)) { uv venv --python 3.14 $venv }
uv pip install --python $python -r $req

if ($Gpu) {
    Write-Host "== GPU runtime ==" -ForegroundColor Cyan
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    uv pip uninstall --python $python onnxruntime *> $null
    $ErrorActionPreference = $previous
    uv pip install --python $python -r requirements\requirements-gpu.txt
}
if ($Objects) { uv pip install --python $python -r requirements\requirements-objects.txt }
if ($Memory) { uv pip install --python $python -r requirements\requirements-memory.txt }
if ($Dev) { uv pip install --python $python -r requirements\requirements-dev.txt }

if (-not $SkipModels) {
    Write-Host "== Модели ==" -ForegroundColor Cyan
    if ($Web) {
        & $python tools\fetch_model.py --model pyronear/rexnet1_0x
    } else {
        & $python tools\fetch_model.py --all
    }
    if ($Objects) {
        & $python ml\fire_smoke\export_fire_smoke.py
        & $python ml\fire_smoke\export_yolos_onnx.py
    }
    if ($Segmentation) {
        Write-Host "== Сегментация растительности (~1.3 ГБ) ==" -ForegroundColor Cyan
        & $python ml\fire_smoke\fetch_segmentation_model.py
    }
    $required = if ($Web) {
        @(
            "models\pyro_rexnet1_0x.onnx",
            "models\vit_fire_smoke.onnx",
            "models\fire_smoke_retinanet.onnx"
        )
    } else {
        @(
            "models\vit_fire_smoke.onnx",
            "models\yolos_tiny.onnx",
            "models\fire_smoke_retinanet.onnx"
        )
    }
    foreach ($f in $required) {
        if (-not (Test-Path $f) -and -not $UserMode) {
            Write-Host "Missing weight: $f" -ForegroundColor Yellow
        }
    }
}

Write-Host "== Демо-кадры и каталоги ==" -ForegroundColor Cyan
if (-not $Web) { & $python tools\make_samples.py }
foreach ($d in @("data\uploads", "data\annotated", "data\masks", "data\reports")) {
    New-Item -ItemType Directory -Force $d | Out-Null
}

if ($Dev -and -not $SkipTests) {
    & $python -m pytest -q
}

$streamlit = Join-Path $venv "Scripts\streamlit.exe"
Write-Host ""
if ($Web) {
    Write-Host "Готово. Запуск: START.bat (Living Matter)" -ForegroundColor Green
    Write-Host "Напрямую: python -m kardon.api --host 127.0.0.1 --port 8000" -ForegroundColor DarkGray
} else {
    Write-Host "Готово. Запуск: START_STATION.bat (Streamlit)" -ForegroundColor Green
    Write-Host "Напрямую: python -m kardon.api" -ForegroundColor DarkGray
}
