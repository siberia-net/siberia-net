#!/usr/bin/env pwsh
# Сборка KARDON одной командой: интерфейс → sidecar → установщик.
# Требования: Python .venv, Node.js 20+, Rust (cargo).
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

$python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    Fail 'Нет .venv. Сначала: powershell -ExecutionPolicy Bypass -File tools\setup.ps1'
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
Write-Host '   интерфейс скопирован в static\'

Step 'Sidecar: Python → exe'
& pwsh -NoProfile -File 'desktop\build_sidecar.ps1'
if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { Fail 'сборка sidecar' }

Step 'Установщик: Tauri + NSIS'
Get-ChildItem 'desktop\src-tauri\target\release\bundle\nsis\KARDON_*_x64-setup.exe' `
    -ErrorAction SilentlyContinue | Remove-Item -Force
Push-Location desktop
try {
    if (-not (Test-Path 'node_modules')) {
        npm ci
        if ($LASTEXITCODE -ne 0) { Fail 'npm ci в desktop' }
    }
    npx tauri build
    $tauriExit = $LASTEXITCODE
} finally { Pop-Location }

$installer = Get-ChildItem 'desktop\src-tauri\target\release\bundle\nsis\KARDON_*_x64-setup.exe' `
    -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $installer) { Fail "tauri build не создал установщик (код $tauriExit)" }
if ($tauriExit -ne 0) {
    Write-Host '   подпись обновления не создана (нет приватного ключа) — установщик собран' -ForegroundColor Yellow
}

$size = (Get-Item $installer.FullName).Length
$hash = (Get-FileHash $installer.FullName -Algorithm SHA256).Hash

Write-Host ''
Write-Host 'Готово.' -ForegroundColor Green
Write-Host "Установщик: $($installer.FullName)"
Write-Host ("Размер:     {0:N0} байт ({1:N2} МиБ)" -f $size, ($size / 1MB))
Write-Host "SHA-256:    $hash"
Write-Host ''
Write-Host 'Проверить:  .\START.bat'
Write-Host 'Запуск без установки: desktop\src-tauri\target\release\kardon-desktop.exe'
