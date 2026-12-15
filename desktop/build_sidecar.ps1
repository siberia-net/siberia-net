$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
  $python = (Get-Command python -ErrorAction SilentlyContinue).Source
}
if (-not $python) { throw "Python is not available" }
Push-Location $root
try {
  # Full self-contained model pack: stage manifest + every runtime model file
  # once.  PyInstaller receives a single models/ directory (no duplicate
  # copies of weights), and the staged pack is verified before packaging.
  $stage = Join-Path $root "desktop\build\models-pack"
  & $python (Join-Path $root "tools\build_model_pack.py") --stage $stage
  if ($LASTEXITCODE -ne 0) { throw "Model pack staging/verification failed" }

  & $python -m PyInstaller --noconfirm --clean --onedir --name kardon-server `
    --paths $root `
    --collect-all onnxruntime `
    --collect-all cryptography `
    --collect-all wasmtime `
    --collect-all rapidocr_onnxruntime `
    --collect-all sqlite_vec `
    --collect-all laspy `
    --collect-all lazrs `
    --collect-all psycopg `
    --collect-all psycopg_binary `
    --collect-all openpyxl `
    --exclude-module torch `
    --exclude-module torchvision `
    --exclude-module matplotlib `
    --exclude-module pandas `
    --exclude-module sympy `
    --exclude-module numba `
    --exclude-module pyarrow `
    --exclude-module polars `
    --exclude-module scipy `
    --exclude-module sklearn `
    --exclude-module transformers `
    --exclude-module streamlit `
    --exclude-module altair `
    --exclude-module plotly `
    --add-data "$root\kardon;kardon" `
    --add-data "$root\static;static" `
    --add-data "$root\research;research" `
    --add-data "$root\plugins;plugins" `
    --add-data "$root\platform_demo;platform_demo" `
    --add-data "$stage;models" `
    --add-data "$root\native\bin;native/bin" `
    --distpath "$root\desktop\dist" --workpath "$root\desktop\build" --specpath "$root\desktop" `
    "$root\desktop\sidecar_entry.py"
  if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }
} finally {
  Pop-Location
}
$source = Join-Path $root "desktop\dist\kardon-server"
$target = Join-Path $PSScriptRoot "src-tauri\resources"
New-Item -ItemType Directory -Force -Path $target | Out-Null
if (Test-Path (Join-Path $target "kardon-server")) { Remove-Item -Recurse -Force (Join-Path $target "kardon-server") }
Copy-Item -Recurse -Force $source (Join-Path $target "kardon-server")

# Verify the copied sidecar contains the complete model pack.
$sidecarModels = Join-Path $target "kardon-server\_internal\models"
& $python (Join-Path $root "tools\build_model_pack.py") --verify $sidecarModels
if ($LASTEXITCODE -ne 0) { throw "Sidecar model pack verification failed" }

# Verify the embedded KARDON 3.0 platform demo assets.
$sidecarDemo = Join-Path $target "kardon-server\_internal\platform_demo"
$requiredDemo = @(
  "plants\plant_field_tomato_early_blight.jpg",
  "docs\akt_obsledovaniya_pole.pdf",
  "terrain\field_surface_educational.ply",
  "satellite\landsat_kansas_crops.jpg"
)
foreach ($rel in $requiredDemo) {
  if (-not (Test-Path (Join-Path $sidecarDemo $rel))) {
    throw "Sidecar platform_demo asset missing: $rel"
  }
}
Write-Output "Platform demo assets copied to $sidecarDemo ($((Get-ChildItem $sidecarDemo -Recurse -File).Count) files)"

# Проверяем, что в sidecar попали актуальные ассеты. Иногда UI пересобран
# позже, если static менялся во время работы PyInstaller.
$assetsSource = Get-ChildItem (Join-Path $root "static\assets") -File -ErrorAction SilentlyContinue
$bundledDir = Join-Path $source "_internal\static\assets"
if (-not (Test-Path $bundledDir)) { $bundledDir = Join-Path $source "static\assets" }
$bundled = Get-ChildItem $bundledDir -File -ErrorAction SilentlyContinue
if ($assetsSource.Count -gt 0 -and $bundled.Count -lt $assetsSource.Count) {
  throw "Sidecar assets incomplete: $($bundled.Count) of $($assetsSource.Count). Rebuild without modifying static."
}
$staticBundled = Join-Path $source "_internal\static"
if (-not (Test-Path $staticBundled)) { $staticBundled = Join-Path $source "static" }
foreach ($required in @("index.html", "manifest.webmanifest", "sw.js")) {
  if (-not (Test-Path (Join-Path $staticBundled $required))) {
    throw "Sidecar is missing static/$required"
  }
}
$pluginBundled = Join-Path $source "_internal\plugins"
if (-not (Test-Path $pluginBundled)) { $pluginBundled = Join-Path $source "plugins" }
if (-not (Test-Path $pluginBundled)) {
  throw "Sidecar is missing the plugins directory"
}
# Видео-заглушка OpenCV (ffmpeg) весит десятки мегабайт и не нужна для анализа отдельных снимков.
Get-ChildItem (Join-Path $target "kardon-server") -Recurse -Filter "opencv_videoio_ffmpeg*.dll" -ErrorAction SilentlyContinue |
  Remove-Item -Force -ErrorAction SilentlyContinue
Write-Output "Sidecar copied to $target\kardon-server ($($bundled.Count) assets, full model pack verified, plugins present)"
