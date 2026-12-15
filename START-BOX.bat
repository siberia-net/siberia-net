@echo off
rem KARDON BOX software edition: same backend, web interface, no Tauri window required.
pwsh -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\start_box.ps1" %*
