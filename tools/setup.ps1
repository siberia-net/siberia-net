param(
    [switch]$UserMode,
    [switch]$Gpu,
    [switch]$Objects,
    [switch]$Memory,
    [switch]$Dev,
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
$req = "requirements\requirements.txt"

Write-Host "== Окружение ==" -ForegroundColor Cyan
if (-not (Test-Path $python)) { uv venv --python 3.14 $venv }
uv pip install --python $python -r $req

if ($Gpu) {
    Write-Host "== GPU runtime ==" -ForegroundColor Cyan
    uv pip uninstall --python $python onnxruntime 2>$null
    uv pip install --python $python -r requirements\requirements-gpu.txt
}
if ($Objects) { uv pip install --python $python -r requirements\requirements-objects.txt }
if ($Memory) { uv pip install --python $python -r requirements\requirements-memory.txt }
if ($Dev) { uv pip install --python $python -r requirements\requirements-dev.txt }

if (-not $SkipModels) {
    Write-Host "== Модели ==" -ForegroundColor Cyan
    & $python tools\fetch_model.py --all
    if ($Objects) {
        & $python ml\export_fire_smoke.py
        & $python ml\export_yolos_onnx.py
    }
    if ($Segmentation) {
        Write-Host "== Сегментация растительности (~1.3 ГБ) ==" -ForegroundColor Cyan
        & $python ml\fetch_segmentation_model.py
    }
    $required = @(
        "models\vit_fire_smoke.onnx",
        "models\yolos_tiny.onnx",
        "models\fire_smoke_retinanet.onnx"
    )
    foreach ($f in $required) {
        if (-not (Test-Path $f) -and -not $UserMode) {
            Write-Host "Missing weight: $f (run setup with -Objects to export)" -ForegroundColor Yellow
        }
    }
}

Write-Host "== Демо-кадры и каталоги ==" -ForegroundColor Cyan
& $python tools\make_samples.py
foreach ($d in @("data\uploads", "data\annotated", "data\masks", "data\reports")) {
    New-Item -ItemType Directory -Force $d | Out-Null
}

if ($Dev -and -not $SkipTests) {
    & $python -m pytest -q
}

$streamlit = Join-Path $venv "Scripts\streamlit.exe"
Write-Host ""
Write-Host "Готово. Запуск: START.bat" -ForegroundColor Green
Write-Host "Альтернатива: $streamlit run app\ui\app.py" -ForegroundColor DarkGray
