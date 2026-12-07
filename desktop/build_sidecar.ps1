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
Write-Output "Sidecar copied to $target\kardon-server"
