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
$version = (& $python -c "import sys; sys.path.insert(0, r'$Root'); from kardon.version import __version__; print(__version__)").Trim()
$nsisDir = Join-Path $Root 'desktop\src-tauri\target\release\bundle\nsis'
$expected = Join-Path $nsisDir "KARDON_${version}_x64-setup.exe"
$tauriLog = Join-Path $work 'tauri-build.log'
$buildStarted = Get-Date
$tauriExit = 1
$tauriOutput = @()
Push-Location desktop
try {
    if (-not (Test-Path 'node_modules')) {
        npm ci
        if ($LASTEXITCODE -ne 0) { Fail 'npm ci в desktop' }
    }
    Write-Host '   Выполняем npx tauri build (журнал: tauri-build.log)…' -ForegroundColor DarkGray
    & npx tauri build *> $tauriLog
    $tauriExit = $LASTEXITCODE
} finally { Pop-Location }
$tauriOutput = Get-Content -LiteralPath $tauriLog -ErrorAction SilentlyContinue
if ($tauriOutput) { $tauriOutput | Select-Object -Last 12 | ForEach-Object { Write-Host "   $_" -ForegroundColor DarkGray } }

# Only the exact versioned installer created during this run is accepted.
# A failed Tauri/NSIS run must never silently pick up an older setup executable.
$signingOnly = ($tauriOutput -join "`n") -match '(?i)(no private key|TAURI_SIGNING_PRIVATE_KEY)'
if ($tauriExit -ne 0 -and -not $signingOnly) {
    Fail "tauri build завершился с ошибкой (код $tauriExit); см. $tauriLog"
}
if (-not (Test-Path -LiteralPath $expected)) {
    Fail "tauri build не создал установщик ожидаемой версии: $expected (код $tauriExit)"
}
$installerInfo = Get-Item -LiteralPath $expected
if ($installerInfo.LastWriteTime -lt $buildStarted.AddSeconds(-2)) {
    Fail "установщик $expected не обновлён текущей сборкой (сборка начата $buildStarted, файл $($installerInfo.LastWriteTime))"
}
$installer = $expected
if ($tauriExit -ne 0) {
    if ($signingOnly) {
        Write-Host '   Tauri завершился без приватного ключа updater; установщик текущей версии собран и проверен по времени.' -ForegroundColor Yellow
    } else {
        Fail "tauri build завершился с ошибкой (код $tauriExit)"
    }
}

# Основной пользовательский артефакт — full-setup текущей версии.
$fullInstaller = Join-Path $nsisDir "KARDON_${version}_x64-full-setup.exe"
if (Test-Path -LiteralPath $fullInstaller) { Remove-Item -LiteralPath $fullInstaller -Force }
Copy-Item -LiteralPath $installer -Destination $fullInstaller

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
