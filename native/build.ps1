$ErrorActionPreference = "Stop"
$vcvars = "C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
if (-not (Test-Path $vcvars)) {
  $vcvars = (Get-ChildItem "C:\Program Files*\Microsoft Visual Studio\*\BuildTools\VC\Auxiliary\Build\vcvars64.bat" -ErrorAction SilentlyContinue | Select-Object -First 1).FullName
}
if (-not $vcvars) { throw "vcvars64.bat not found; install MSVC Build Tools" }
$root = Split-Path -Parent $PSScriptRoot
$bin = Join-Path $PSScriptRoot "bin"
New-Item -ItemType Directory -Force -Path $bin | Out-Null
cmd /c "`"$vcvars`" && cl /nologo /LD /O2 /EHsc /std:c++17 `"$PSScriptRoot\kardon_metrics.cpp`" /Fe:`"$bin\kardon_metrics.dll`" /Fo:`"$bin\kardon_metrics.obj`""
if ($LASTEXITCODE -ne 0) { throw "C++ build failed" }
Write-Output "Built $bin\kardon_metrics.dll"
