#!/usr/bin/env pwsh
# Запуск KARDON.
#   1) установленное приложение, 2) собранный exe, 3) backend из репозитория.
# Запуск:  .\START.bat   или   pwsh -File start.ps1

param(
    [int]$Port = 8000,
    [switch]$Server,
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$candidates = @(
    (Join-Path $Root 'desktop\src-tauri\target\release\kardon-desktop.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\KARDON\KARDON.exe'),
    (Join-Path $env:ProgramFiles 'KARDON\KARDON.exe')
)

if (-not $Server) {
    foreach ($exe in $candidates) {
        if (Test-Path $exe) {
            Write-Host "Запускаем приложение: $exe" -ForegroundColor Green
            Start-Process -FilePath $exe
            exit 0
        }
    }
}

$python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    Write-Host 'Приложение не установлено, а .venv нет.' -ForegroundColor Red
    Write-Host 'Соберите установщик:  pwsh -File build.ps1'
    Write-Host 'Или установите окружение:  powershell -ExecutionPolicy Bypass -File tools\setup.ps1'
    exit 1
}
if (-not (Test-Path (Join-Path $Root 'static\index.html'))) {
    Write-Host 'Интерфейс не собран (нет static\index.html).' -ForegroundColor Red
    Write-Host 'Соберите:  pwsh -File build.ps1'
    exit 1
}

$url = "http://127.0.0.1:$Port/agro"
Write-Host "Запускаем backend: $url" -ForegroundColor Green
Write-Host 'Остановить: Ctrl+C'
if (-not $NoBrowser) {
    Start-Process $url
}
& $python -m kardon.api --port $Port
