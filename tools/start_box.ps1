# KARDON BOX — программная редакция без обязательной оболочки Tauri.
# Запускает тот же backend KARDON и отдаёт веб-интерфейс по локальному адресу.
# Пример: pwsh -File tools\start_box.ps1 -Port 8780
param(
  [string]$HostAddress = "127.0.0.1",
  [int]$Port = 8780,
  [string]$DataDir = ""
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$env:KARDON_BOX = "1"
if ($DataDir) {
  $resolved = [System.IO.Path]::GetFullPath($DataDir)
  New-Item -ItemType Directory -Force $resolved | Out-Null
  $env:KARDON_DATA_DIR = $resolved
  $env:KARDON_RESULTS_DB = Join-Path $resolved "results.db"
}
$venvPython = Join-Path $root ".venv\Scripts\python.exe"
$bundledSidecar = Join-Path $root "resources\kardon-server\kardon-server.exe"
$nestedSidecar = Join-Path $root "resources\resources\kardon-server\kardon-server.exe"
if (Test-Path $bundledSidecar) {
  & $bundledSidecar --host $HostAddress --port $Port --log-level warning
} elseif (Test-Path $nestedSidecar) {
  & $nestedSidecar --host $HostAddress --port $Port --log-level warning
} elseif (Test-Path $venvPython) {
  & $venvPython -m kardon.api --host $HostAddress --port $Port
} else {
  throw "Не найден backend KARDON: ожидается .venv или resources\kardon-server."
}
