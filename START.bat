@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\streamlit.exe" (
  echo First start: preparing local environment...
  powershell -NoProfile -ExecutionPolicy Bypass -File "tools\setup.ps1" -UserMode
  if errorlevel 1 (
    echo.
    echo Setup failed. Check your internet connection and run START.bat again.
    pause
    exit /b 1
  )
)
set "VENV=.venv"
if exist ".venv-gpu\Scripts\streamlit.exe" set "VENV=.venv-gpu"
echo Starting SIBERIA / NET...
start "" http://127.0.0.1:8501
"%VENV%\Scripts\streamlit.exe" run app\ui\app.py --server.port 8501 --server.headless true --browser.gatherUsageStats false
