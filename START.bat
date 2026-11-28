@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "GPUENV="
if exist ".venv-gpu\Scripts\python.exe" (
  ".venv-gpu\Scripts\python.exe" -c "import onnxruntime; onnxruntime.get_available_providers()" >nul 2>&1
  if not errorlevel 1 set "GPUENV=1"
)
set "VENV=.venv"
if defined GPUENV set "VENV=.venv-gpu"

if not exist "%VENV%\Scripts\python.exe" goto setup
"%VENV%\Scripts\python.exe" -c "import fastapi, uvicorn, multipart, onnxruntime, numpy, PIL, fpdf" >nul 2>&1
if errorlevel 1 goto setup
goto check_models

:setup
echo First start: preparing the analyzer environment...
if defined GPUENV (
  powershell -NoProfile -ExecutionPolicy Bypass -File "tools\setup.ps1" -Web -Gpu -UserMode
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -File "tools\setup.ps1" -Web -UserMode
)
if errorlevel 1 (
  echo Setup failed. Check the internet connection and run START.bat again.
  pause
  exit /b 1
)
set "VENV=.venv"
if defined GPUENV set "VENV=.venv-gpu"
if not exist "%VENV%\Scripts\python.exe" (
  echo Python environment was not created.
  pause
  exit /b 1
)

:check_models
if not exist "models\pyro_rexnet1_0x.onnx" goto fetch_models
if not exist "models\vit_fire_smoke.onnx" goto fetch_models
if not exist "models\fire_smoke_retinanet.onnx" goto fetch_models
goto run

:fetch_models
echo Checking allowed model weights...
"%VENV%\Scripts\python.exe" tools\fetch_model.py --model pyronear/rexnet1_0x
if not exist "models\vit_fire_smoke.onnx" echo Warning: vit_fire_smoke.onnx is missing.
if not exist "models\fire_smoke_retinanet.onnx" echo Warning: fire_smoke_retinanet.onnx is missing.

:run
if not exist "web\static\index.html" (
  echo Frontend build is missing. Use the release ZIP or run npm run build in frontend.
  pause
  exit /b 1
)

echo Starting KARDON Living Matter...
start "" http://127.0.0.1:8000
"%VENV%\Scripts\python.exe" -m uvicorn web.server:app --host 127.0.0.1 --port 8000
