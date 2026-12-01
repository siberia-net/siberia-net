@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "PY=python"
where py >nul 2>&1
if not errorlevel 1 set "PY=py -3"

%PY% start.py %*
if errorlevel 1 (
  echo.
  echo KARDON did not start. Check Python 3.10+ and the message above.
  pause
)
