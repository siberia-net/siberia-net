$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
  $python = (Get-Command python -ErrorAction SilentlyContinue).Source
}
if (-not $python) { throw "Python is not available" }
Push-Location $root
try {
  $ocrModel = Join-Path $root "models\ocr\cyrillic_rec.onnx"
  if (-not (Test-Path $ocrModel)) {
    & $python (Join-Path $root "tools\fetch_ocr_models.py")
  }
  $agroData = @()
  foreach ($modelName in @("plantvillage-mobilenetv3", "plantdoc-mobilenetv3-clean")) {
    $agroModel = Join-Path $root "models\agro\$modelName"
    if (Test-Path (Join-Path $agroModel "model.onnx")) {
      $agroData += @("--add-data", "$agroModel;models/agro/$modelName")
    }
  }
  & $python -m PyInstaller --noconfirm --clean --onedir --name kardon-server `
    --paths $root `
    --collect-all onnxruntime `
    --collect-all cryptography `
    --collect-all wasmtime `
    --collect-all rapidocr_onnxruntime `
    --collect-all sqlite_vec `
    --collect-all laspy `
    --collect-all lazrs `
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
    --add-data "$root\models\registry.json;models" `
    --add-data "$root\models\ocr;models/ocr" `
    @agroData `
    --add-data "$root\native\bin;native/bin" `
    --distpath "$root\desktop\dist" --workpath "$root\desktop\build" --specpath "$root\desktop" `
    "$root\desktop\sidecar_entry.py"
} finally {
  Pop-Location
}
$source = Join-Path $root "desktop\dist\kardon-server"
$target = Join-Path $PSScriptRoot "src-tauri\resources"
New-Item -ItemType Directory -Force -Path $target | Out-Null
if (Test-Path (Join-Path $target "kardon-server")) { Remove-Item -Recurse -Force (Join-Path $target "kardon-server") }
Copy-Item -Recurse -Force $source (Join-Path $target "kardon-server")

# Проверяем, что в sidecar попали все собранные ассеты. Иначе UI откроется
# пустым, если static менялся во время работы PyInstaller.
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
# Видео не обрабатывается: ffmpeg-библиотека OpenCV только увеличивает установщик.
Get-ChildItem (Join-Path $target "kardon-server") -Recurse -Filter "opencv_videoio_ffmpeg*.dll" -ErrorAction SilentlyContinue |
  Remove-Item -Force -ErrorAction SilentlyContinue
Write-Output "Sidecar copied to $target\kardon-server ($($bundled.Count) assets, plugins present)"
