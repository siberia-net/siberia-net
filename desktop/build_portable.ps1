# Собирает переносимую версию KARDON из готовых release-артефактов.
# Пользовательские данные portable-версии лежат рядом с exe в папке data.
param(
  [string]$Version = "1.3.0"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$release = Join-Path $PSScriptRoot "src-tauri\target\release"
$exe = Join-Path $release "kardon-desktop.exe"
$sidecar = Join-Path $PSScriptRoot "src-tauri\resources\kardon-server"
if (-not (Test-Path $exe)) { throw "Сначала соберите release: npm run build в desktop" }
if (-not (Test-Path $sidecar)) { throw "Не найден sidecar: $sidecar" }

$name = "KARDON-Portable-$Version"
$outRoot = Join-Path $root "dist"
$target = Join-Path $outRoot $name
if (Test-Path $target) { Remove-Item -Recurse -Force $target }
New-Item -ItemType Directory -Force $target | Out-Null
New-Item -ItemType Directory -Force (Join-Path $target "resources") | Out-Null
New-Item -ItemType Directory -Force (Join-Path $target "models") | Out-Null

Copy-Item $exe $target
Copy-Item $sidecar (Join-Path $target "resources\kardon-server") -Recurse
$native = Join-Path $root "native\bin"
if (Test-Path $native) {
  New-Item -ItemType Directory -Force (Join-Path $target "resources\native\bin") | Out-Null
  Copy-Item (Join-Path $native "*") (Join-Path $target "resources\native\bin") -Recurse
}
Copy-Item (Join-Path $root "models\registry.json") (Join-Path $target "models\registry.json")
Copy-Item (Join-Path $root "docs\PORTABLE.md") (Join-Path $target "README-PORTABLE.txt")
New-Item -ItemType File -Path (Join-Path $target "portable.flag") | Out-Null
New-Item -ItemType Directory -Force (Join-Path $target "data") | Out-Null

$zip = Join-Path $outRoot "$name.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path (Join-Path $target "*") -DestinationPath $zip -CompressionLevel Optimal
$hash = (Get-FileHash $zip -Algorithm SHA256).Hash
$size = [math]::Round((Get-Item $zip).Length / 1MB, 2)
Write-Output "Portable: $zip"
Write-Output "Size: $size MiB"
Write-Output "SHA-256: $hash"
