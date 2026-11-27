@echo off
setlocal
cd /d "%~dp0.."
if not exist "development_tools\local\usage" mkdir "development_tools\local\usage"
where opencode >nul 2>nul
if errorlevel 1 (
  echo OpenCode not found in PATH.
  echo Install it from https://opencode.ai and run START_DEV.bat again.
  pause
  exit /b 1
)
echo Starting OpenCode in %CD%
opencode
