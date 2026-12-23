# Start the PayPermit demo: build the React frontend, serve it from FastAPI, open the browser.
param(
  [int]$Port = 0,
  [switch]$NoBrowser,
  [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
  throw "Missing .venv. Create it with: python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
}

if (-not (Test-Path "web\node_modules")) {
  Write-Host "Installing web dependencies..."
  npm --prefix web install
}

if (-not $SkipBuild) {
  Write-Host "Building frontend..."
  npm --prefix web run build
}

function Test-Port([int]$p) {
  $conn = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
  return -not $conn
}

$candidates = @()
if ($Port -gt 0) { $candidates += $Port }
$candidates += @(8000, 8017, 8020, 8030) | Select-Object -Unique

$chosen = $null
foreach ($candidate in $candidates) {
  if (Test-Port $candidate) {
    $chosen = $candidate
    break
  }
}

if (-not $chosen) {
  throw "No free port found among 8000, 8017, 8020, 8030. Pass -Port <number>."
}

$serverArgs = @("-m", "uvicorn", "paypermit.api:app", "--host", "127.0.0.1", "--port", $chosen)
$server = Start-Process -FilePath $python -ArgumentList $serverArgs -WorkingDirectory $root -PassThru

$ready = $false
for ($i = 0; $i -lt 60; $i++) {
  Start-Sleep -Milliseconds 250
  try {
    $resp = Invoke-WebRequest "http://127.0.0.1:$chosen/api/health" -UseBasicParsing -TimeoutSec 1
    if ($resp.Content -match '"ok"\s*:\s*true') {
      $ready = $true
      break
    }
  } catch {
  }
}

if (-not $ready) {
  Stop-Process -Id $server.Id -ErrorAction SilentlyContinue
  throw "The API did not become ready on port $chosen."
}

Write-Host "PayPermit is running at http://127.0.0.1:$chosen"
if (-not $NoBrowser) {
  Start-Process "http://127.0.0.1:$chosen"
}
Write-Host "Leave this window open. Ctrl+C stops the demo."

try {
  Wait-Process -Id $server.Id
} finally {
  Stop-Process -Id $server.Id -ErrorAction SilentlyContinue
}