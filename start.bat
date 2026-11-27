@echo off
rem SIBERIA / NET launcher (Windows). Usage: start.bat [gpu]
setlocal
cd /d "%~dp0"
set "VENV=.venv"
if /I "%~1"=="gpu" set "VENV=.venv-gpu"
if not exist "%VENV%\Scripts\streamlit.exe" (
  echo Environment %VENV% not found. Run setup first:
  echo   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
  exit /b 1
)
"%VENV%\Scripts\streamlit.exe" run ui\app.py
