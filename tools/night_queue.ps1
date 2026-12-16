param(
  [string[]]$Steps = @('index', 'ml_eval', 'tests', 'report', 'perf', 'frontend_build', 'desktop_build', 'ui_check'),
  [switch]$Force,
  [switch]$SkipBuild,
  [int]$Retries = 1
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

# -File passes "-Steps a,b" as one string; split it into steps.
$Steps = @(
  $Steps | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ }
)

$LogDir = Join-Path $Root 'logs\night'
New-Item -ItemType Directory -Force $LogDir | Out-Null
$Date = Get-Date -Format 'yyyy-MM-dd'
$Log = Join-Path $LogDir "$Date.log"
$Checkpoint = Join-Path $LogDir 'checkpoint.json'
$LockPath = Join-Path $LogDir 'queue.lock'

$Python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) { $Python = (Get-Command python).Source }
$Npm = (Get-Command npm.cmd -ErrorAction SilentlyContinue).Source
if (-not $Npm) { $Npm = (Get-Command npm -ErrorAction SilentlyContinue).Source }
$Pwsh = (Get-Command pwsh.exe -ErrorAction SilentlyContinue).Source
if (-not $Pwsh) { $Pwsh = 'powershell.exe' }

function Write-Log([string]$Message) {
  $line = "$(Get-Date -Format 'HH:mm:ss') $Message"
  Write-Host $line
  Add-Content -Path $Log -Value $line -Encoding UTF8
}

function Get-WindowEnd {
  $now = Get-Date
  if ($now.Hour -lt 9) { return $now.Date.AddHours(9) }
  return $now.Date.AddDays(1).AddHours(9)
}

function Test-InWindow {
  $hour = (Get-Date).Hour
  return ($hour -ge 22 -or $hour -lt 9)
}

$windowEnd = Get-WindowEnd
if (-not $Force -and -not (Test-InWindow)) {
  Write-Log "OUTSIDE WINDOW: run skipped (window ends $($windowEnd.ToString('s')))"
  exit 0
}

# One active queue: create a fresh lock or clean a stale one.
$lock = $null
try {
  $lock = [System.IO.File]::Open($LockPath, 'CreateNew', 'Write', 'None')
} catch {
  $stale = $false
  if (Test-Path $LockPath) {
    $age = (Get-Date) - (Get-Item $LockPath).LastWriteTime
    $content = Get-Content $LockPath -Raw -ErrorAction SilentlyContinue
    $ownerPid = 0
    if ($content -match 'pid=(\d+)') { $ownerPid = [int]$Matches[1] }
    $alive = $ownerPid -and (Get-Process -Id $ownerPid -ErrorAction SilentlyContinue)
    $stale = (-not $alive) -and ($age.TotalHours -gt 1)
  }
  if ($stale) {
    Remove-Item $LockPath -Force -ErrorAction SilentlyContinue
    $lock = [System.IO.File]::Open($LockPath, 'CreateNew', 'Write', 'None')
  } else {
    Write-Log 'SKIP: another night queue is running'
    exit 0
  }
}

$results = @()
$buildRan = $false

function Save-Checkpoint([string]$Status, [string]$Current) {
  $commit = ''
  $branch = ''
  try { $commit = (& git rev-parse --short HEAD 2>$null) } catch {}
  try { $branch = (& git branch --show-current 2>$null) } catch {}
  $payload = [ordered]@{
    updated     = (Get-Date).ToString('o')
    window_end  = $windowEnd.ToString('o')
    status      = $Status
    current     = $Current
    commit      = "$commit".Trim()
    branch      = "$branch".Trim()
    steps       = $results
  }
  $payload | ConvertTo-Json -Depth 6 | Set-Content -Path $Checkpoint -Encoding UTF8
}

function Invoke-External {
  param(
    [string]$Name,
    [string]$File,
    [string[]]$Arguments,
    [int]$TimeoutSec,
    [string]$WorkDir = $Root,
    [int[]]$AcceptExit = @(0),
    [int]$Attempts = 0
  )
  $attempt = 0
  while ($true) {
    $attempt++
    $out = Join-Path $LogDir "$Date-$Name.out.log"
    $err = Join-Path $LogDir "$Date-$Name.err.log"
    Write-Log "START $Name attempt=$attempt"
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    $process = Start-Process -FilePath $File -ArgumentList $Arguments -WorkingDirectory $WorkDir `
      -NoNewWindow -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
    $exited = $process.WaitForExit($TimeoutSec * 1000)
    if (-not $exited) {
      try { $process.Kill() } catch {}
      $watch.Stop()
      Write-Log "TIMEOUT $Name after $TimeoutSec s"
      if ($attempt -le $Attempts -and (Get-Date) -lt $windowEnd) { continue }
      throw "timeout: $Name"
    }
    $watch.Stop()
    $code = $process.ExitCode
    if ($AcceptExit -notcontains $code) {
      Write-Log "FAIL $Name exit=$code $([math]::Round($watch.Elapsed.TotalSeconds,1))s"
      if ($attempt -le $Attempts -and (Get-Date) -lt $windowEnd) {
        Start-Sleep -Seconds 5
        continue
      }
      throw "exit $code : $Name"
    }
    Write-Log "OK $Name exit=$code $([math]::Round($watch.Elapsed.TotalSeconds,1))s"
    return
  }
}

function Invoke-FrontendBuild {
  Invoke-External 'frontend_build' $Npm @('run', 'build') 1800 (Join-Path $Root 'frontend') @(0) $Retries
  Remove-Item -Recurse -Force (Join-Path $Root 'static\assets') -ErrorAction SilentlyContinue
  Copy-Item -Recurse -Force (Join-Path $Root 'frontend\dist\*') (Join-Path $Root 'static\')
  Write-Log 'frontend assets copied to static'
}

function Invoke-DesktopBuild {
  $started = Get-Date
  Invoke-External 'desktop_sidecar' $Pwsh @('-NoProfile', '-File', (Join-Path $Root 'desktop\build_sidecar.ps1')) 2400 $Root @(0) 0
  Invoke-External 'desktop_bundle' $Npm @('run', 'build') 2700 (Join-Path $Root 'desktop') @(0, 1) 0
  $conf = Get-Content (Join-Path $Root 'desktop\src-tauri\tauri.conf.json') -Raw -Encoding UTF8 | ConvertFrom-Json
  $version = [string]$conf.version
  $bundleDir = Join-Path $Root 'desktop\src-tauri\target\release\bundle\nsis'
  $installer = Join-Path $bundleDir "KARDON_${version}_x64-setup.exe"
  if (-not (Test-Path $installer)) {
    $latest = Get-ChildItem $bundleDir -Filter 'KARDON_*_x64-setup.exe' -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($latest) { $installer = $latest.FullName }
  }
  if (-not (Test-Path $installer)) { throw "installer missing after build for version $version" }
  $fullInstaller = Join-Path $bundleDir "KARDON_${version}_x64-full-setup.exe"
  if ($installer -ne $fullInstaller) {
    if (Test-Path $fullInstaller) { Remove-Item -LiteralPath $fullInstaller -Force }
    try {
      New-Item -ItemType HardLink -Path $fullInstaller -Target $installer -ErrorAction Stop | Out-Null
    } catch {
      Copy-Item -LiteralPath $installer -Destination $fullInstaller -Force
    }
    $installer = $fullInstaller
  }
  if ((Get-Item $installer).LastWriteTime -lt $started) { throw 'installer was not refreshed' }
  Write-Log "desktop bundle: $([math]::Round((Get-Item $installer).Length / 1MB, 2)) MiB"
}

$StepMap = [ordered]@{
  index = {
    try {
      $null = Invoke-WebRequest -UseBasicParsing http://127.0.0.1:11434/api/tags -TimeoutSec 3
    } catch {
      Write-Log 'SKIP index: Ollama offline, embeddings/RAG index not refreshed'
      return
    }
    Invoke-External 'index' $Python @(
      'tools\memory.py', 'index', '--paths', 'app', 'docs', 'ml', 'tools',
      'web', 'tests', 'progress', 'frontend/src'
    ) 900 $Root @(0) 0
  }
  ml_eval = {
    $data = Join-Path $Root 'data\agro\plantdoc\PlantDoc-Dataset-master'
    if (-not (Test-Path $data)) { Write-Log 'SKIP ml_eval: PlantDoc dataset missing'; return }
    Invoke-External 'ml_eval' $Python @(
      'ml\training\evaluate_plantdoc.py', '--data', $data
    ) 1800 $Root @(0) $Retries
  }
  tests = {
    Invoke-External 'tests' $Python @(
      '-m', 'pytest', 'tests/test_agro_api.py', 'tests/test_agro_vision.py',
      'tests/test_agro_planner.py', '-q', '-o', 'addopts='
    ) 1200 $Root @(0) $Retries
  }
  report = {
    Invoke-External 'report' $Python @('tools\night_report.py') 600 $Root @(0) $Retries
  }
  perf = {
    Invoke-External 'perf' $Python @('tools\night_perf.py') 600 $Root @(0) $Retries
  }
  frontend_build = {
    Invoke-FrontendBuild
    $script:buildRan = $true
  }
  desktop_build = {
    if (-not (Test-Path (Join-Path $Root 'frontend\dist\index.html'))) {
      Write-Log 'SKIP desktop_build: frontend build missing'
      return
    }
    Invoke-DesktopBuild
    $script:buildRan = $true
  }
  ui_check = {
    Invoke-External 'ui_check' $Python @('tools\night_ui_check.py') 600 $Root @(0) $Retries
  }
  train = {
    Invoke-External 'train' $Python @(
      'ml\training\finetune_plantdoc.py', '--epochs', '12',
      '--out', 'models\agro\plantdoc-mobilenetv3-v2'
    ) 7200 $Root @(0) 0
    $source = Join-Path $Root 'models\agro\plantdoc-mobilenetv3-v2\metrics.json'
    if (Test-Path $source) {
      Copy-Item $source (Join-Path $Root 'ml\training\results\plantdoc-finetuned-v2.json') -Force
    }
  }
}

Write-Log "QUEUE START force=$Force skip_build=$SkipBuild window_end=$($windowEnd.ToString('s'))"
Save-Checkpoint 'running' 'start'

try {
  foreach ($name in $StepMap.Keys) {
    if ($Steps -notcontains $name) { continue }
    if ($SkipBuild -and ($name -in @('frontend_build', 'desktop_build'))) { continue }
    if ((Get-Date) -ge $windowEnd) {
      Write-Log 'WINDOW CLOSED: stopping queue'
      break
    }
    $remaining = [math]::Round(($windowEnd - (Get-Date)).TotalMinutes, 1)
    Write-Log "NEXT $name remaining_min=$remaining"
    Save-Checkpoint 'running' $name
    $started = Get-Date
    try {
      & $StepMap[$name]
      $seconds = [math]::Round(((Get-Date) - $started).TotalSeconds, 1)
      $results += [ordered]@{ name = $name; status = 'ok'; seconds = $seconds }
      Write-Log "DONE $name ${seconds}s"
    } catch {
      $seconds = [math]::Round(((Get-Date) - $started).TotalSeconds, 1)
      $results += [ordered]@{ name = $name; status = 'error'; seconds = $seconds; error = "$_" }
      Write-Log "ERROR $name : $_"
    }
    Save-Checkpoint 'running' $name
  }
  Save-Checkpoint 'done' ''
  Write-Log 'QUEUE DONE'
} finally {
  if ($buildRan) {
    try {
      & git checkout -- static 2>$null
      & git clean -fdq static 2>$null
      Write-Log 'static restored from git'
    } catch {
      Write-Log "WARN: static restore failed: $_"
    }
  }
  $lock.Close()
  Remove-Item $LockPath -Force -ErrorAction SilentlyContinue
  Write-Log 'QUEUE EXIT'
}
