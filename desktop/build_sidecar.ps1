$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Run from the repository with .venv present" }
Push-Location $root
try {
  & $python -m PyInstaller --noconfirm --clean --onedir --name kardon-server `
    --paths $root --paths (Join-Path $root "app") `
    --collect-all onnxruntime `
    --collect-all cryptography `
    --exclude-module torch `
    --exclude-module torchvision `
    --exclude-module matplotlib `
    --exclude-module pandas `
    --exclude-module sympy `
    --exclude-module numba `
    --exclude-module cv2 `
    --exclude-module pyarrow `
    --add-data "$root\app;app" `
    --add-data "$root\web;web" `
    --add-data "$root\swarm;swarm" `
    --add-data "$root\models\registry.json;models" `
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
# пустым, если web/static менялся во время работы PyInstaller.
$assetsSource = Get-ChildItem (Join-Path $root "web\static\assets") -File -ErrorAction SilentlyContinue
$bundledDir = Join-Path $source "_internal\web\static\assets"
if (-not (Test-Path $bundledDir)) { $bundledDir = Join-Path $source "web\static\assets" }
$bundled = Get-ChildItem $bundledDir -File -ErrorAction SilentlyContinue
if ($assetsSource.Count -gt 0 -and $bundled.Count -lt $assetsSource.Count) {
  throw "Sidecar assets incomplete: $($bundled.Count) of $($assetsSource.Count). Rebuild without modifying web/static."
}
Write-Output "Sidecar copied to $target\kardon-server ($($bundled.Count) assets)"
