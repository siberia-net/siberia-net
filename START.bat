@echo off
setlocal EnableExtensions
cd /d "%~dp0"

where py >nul 2>&1
if not errorlevel 1 (
  py -3 start.py %*
  goto done
)
where python >nul 2>&1
if not errorlevel 1 (
  python start.py %*
  goto done
)

echo Python 3.10+ not found. Installing the local toolchain...
powershell -NoProfile -ExecutionPolicy Bypass -File "tools\setup.ps1" -Web -UserMode
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" start.py %*
) else (
  echo Setup failed. Install Python 3.10+ from python.org and run START.bat again.
  pause
  exit /b 1
)

:done
set "kardonExit=%ERRORLEVEL%"
if not "%kardonExit%"=="0" (
  echo.
  echo KARDON did not start. Check the message above.
  pause
)
exit /b %kardonExit%
