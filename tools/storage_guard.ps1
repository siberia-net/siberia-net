# KARDON QUANTUM storage maintenance wrapper (dry-run unless --Apply).
param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'KARDON .venv Python not found' }
$tool = Join-Path $root 'tools\storage_cleanup.py'
$argsList = @($tool, '--inventory', '--auto-low-space', '--quiet')
if ($Apply) { $argsList += '--maintain' }
& $python @argsList
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
