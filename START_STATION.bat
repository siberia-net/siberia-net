@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "VENV=.venv"
if exist ".venv-gpu\Scripts\streamlit.exe" set "VENV=.venv-gpu"

if not exist "%VENV%\Scripts\streamlit.exe" (
  echo First start: preparing the full station environment...
  powershell -NoProfile -ExecutionPolicy Bypass -File "tools\setup.ps1" -UserMode
  if errorlevel 1 (
    echo Setup failed. Check the internet connection and run START_STATION.bat again.
    pause
    exit /b 1
  )
)

if exist "requirements\requirements-swarm.txt" (
  "%VENV%\Scripts\python.exe" -c "import scipy, shapely, sklearn" >nul 2>&1
  if errorlevel 1 (
    echo Installing station simulation dependencies...
    powershell -NoProfile -Command "uv pip install --python '%VENV%\Scripts\python.exe' -r requirements\requirements-swarm.txt"
  )
)

echo Starting KARDON station with missions and swarm simulation...
start "" http://127.0.0.1:8501
"%VENV%\Scripts\streamlit.exe" run app\ui\app.py --server.port 8501 --server.headless true --browser.gatherUsageStats false
