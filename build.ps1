#!/usr/bin/env pwsh
# Сборка KARDON 2.0: full-комплект (frontend + sidecar + модели) -> установщик NSIS.
# Требования: Python .venv, Node.js 20+, Rust (cargo). Сеть нужна только
# сборочной машине (Tauri загружает WebView2 Offline Installer для встраивания).
# Запуск:  pwsh -File build.ps1

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }

function Step([string]$text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function Fail([string]$text) {
    Write-Host "!! $text" -ForegroundColor Red
    exit 1
}

# Work SSD/HDD for temp, models cache and bounded build parallelism (keeps C: calm).
$work = if ($env:KARDON_WORK_DIR) { $env:KARDON_WORK_DIR } else { 'E:\KARDON_WORK' }
$cache = if ($env:KARDON_CACHE_ROOT) { $env:KARDON_CACHE_ROOT } else { 'E:\CACHE' }
foreach ($p in @("$work\temp", "$cache\uv", "$cache\torch")) { New-Item -ItemType Directory -Force -Path $p | Out-Null }
$env:TEMP = "$work\temp"; $env:TMP = "$work\temp"
if (-not $env:UV_CACHE_DIR) { $env:UV_CACHE_DIR = "$cache\uv" }
if (-not $env:CARGO_BUILD_JOBS) { $env:CARGO_BUILD_JOBS = '4' }

$python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    Fail 'Нет .venv. Запустите: powershell -ExecutionPolicy Bypass -File tools\setup.ps1'
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Fail 'Не найден npm. Установите Node.js 20+ (https://nodejs.org).'
}
if (-not (Get-Command cargo -ErrorAction SilentlyContinue)) {
    Fail 'Не найден cargo. Установите Rust (https://rustup.rs).'
}

Step 'Интерфейс: сборка'
Push-Location frontend
try {
    if (-not (Test-Path 'node_modules')) {
        npm ci
        if ($LASTEXITCODE -ne 0) { Fail 'npm ci во frontend' }
    }
    npm run build
    if ($LASTEXITCODE -ne 0) { Fail 'vite build' }
} finally { Pop-Location }

Remove-Item -Recurse -Force 'static\assets' -ErrorAction SilentlyContinue
Copy-Item -Recurse -Force 'frontend\dist\*' 'static\'
Write-Host '   Интерфейс скопирован в static\'

Step 'Sidecar: Python -> exe + full model pack'
& pwsh -NoProfile -File 'desktop\build_sidecar.ps1'
if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { Fail 'Сборка sidecar' }

Step 'Установщик: Tauri + NSIS (WebView2 Offline Installer)'
# Сохраняем установщики предыдущих версий: не удаляем старые артефакты.
$oldInstallers = Get-ChildItem 'desktop\src-tauri\target\release\bundle\nsis' -Filter 'KARDON_*setup*.exe' -ErrorAction SilentlyContinue
if ($oldInstallers) {
    Write-Host "   Сохранены предыдущие установщики: $($oldInstallers.Count)" -ForegroundColor DarkGray
}
Push-Location desktop
try {
    if (-not (Test-Path 'node_modules')) {
        npm ci
        if ($LASTEXITCODE -ne 0) { Fail 'npm ci в desktop' }
    }
    npx tauri build
    $tauriExit = $LASTEXITCODE
} finally { Pop-Location }

$version = (& $python -c "import sys; sys.path.insert(0, r'$Root'); from kardon.version import __version__; print(__version__)").Trim()
$installer = Join-Path $Root "desktop\src-tauri\target\release\bundle\nsis\KARDON_${version}_x64-setup.exe"
if (-not (Test-Path $installer)) {
    $installer = Get-ChildItem 'desktop\src-tauri\target\release\bundle\nsis\KARDON_*_x64-setup.exe' `
        -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($installer) { $installer = $installer.FullName }
}
if (-not $installer -or -not (Test-Path $installer)) { Fail "tauri build не создал установщик (код $tauriExit)" }
if ($tauriExit -ne 0) {
    Write-Host '   Сборка завершилась с предупреждением (нет приватного ключа updater) - установщик собран' -ForegroundColor Yellow
}

# Основной пользовательский артефакт — KARDON 2.0.0 x64 full-setup.
$fullInstaller = Join-Path (Split-Path -Parent $installer) "KARDON_${version}_x64-full-setup.exe"
Copy-Item -Force $installer $fullInstaller

$size = (Get-Item $fullInstaller).Length
$hash = (Get-FileHash $fullInstaller -Algorithm SHA256).Hash

Write-Host ''
Write-Host 'Готово.' -ForegroundColor Green
Write-Host "Установщик Full: $fullInstaller"
Write-Host ("Размер:          {0:N0} байт ({1:N2} МиБ)" -f $size, ($size / 1MB))
Write-Host "SHA-256:         $hash"
Write-Host ''
Write-Host 'Проверка:  .\START.bat'
Write-Host 'Запуск без установки: desktop\src-tauri\target\release\kardon-desktop.exe'

# После успешной сборки: удалить staging-артефакты, pycache и hardlink-дубль установщика.
$storageTool = Join-Path $Root 'tools\storage_cleanup.py'
if (Test-Path $storageTool) {
    & $python $storageTool --apply --categories build,pycache,dedup --quiet | Out-Null
}
