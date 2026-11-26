# Reproduction setup for Windows (PowerShell).
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

Write-Host "== Python env ==" -ForegroundColor Cyan
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    uv venv --python 3.14 .venv
}
uv pip install --python .venv\Scripts\python.exe -r requirements.txt

Write-Host "== Ollama embedding model ==" -ForegroundColor Cyan
$tags = (Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 5).models.name
if ($tags -notcontains "qwen3-embedding:0.6b") {
    ollama pull qwen3-embedding:0.6b
}

Write-Host "== Model weights (Apache-2.0 ONNX) ==" -ForegroundColor Cyan
.venv\Scripts\python.exe scripts\fetch_model.py --all

Write-Host "== Memory schema + index ==" -ForegroundColor Cyan
.venv\Scripts\python.exe -m memory.cli init
.venv\Scripts\python.exe -m memory.cli index

Write-Host "== Synthetic fixtures ==" -ForegroundColor Cyan
.venv\Scripts\python.exe scripts\make_samples.py

Write-Host "== Checks ==" -ForegroundColor Cyan
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe scripts\e2e_memory.py
.venv\Scripts\python.exe scripts\mcp_smoke.py

Write-Host "Done. Start UI: .venv\Scripts\streamlit.exe run ui\app.py" -ForegroundColor Green
