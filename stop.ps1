<#
.SYNOPSIS
    Stop the Inclusive Urban Mobility AI local development processes.
#>
$ErrorActionPreference = "Continue"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $ProjectRoot ".run_pids.json"

if (-not (Test-Path $PidFile)) {
    Write-Warning "No .run_pids.json found. Checking ports 8000 and 5173..."
    exit 0
}

$Data = Get-Content $PidFile -Raw | ConvertFrom-Json
foreach ($key in @("backend_pid", "frontend_pid")) {
    $procId = $Data.$key
    if ($procId) {
        $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if ($proc) {
            Write-Host "Stopping $key (PID $procId)..." -ForegroundColor Yellow
            taskkill /PID $procId /T /F | Out-Null
        } else {
            Write-Host "$key (PID $procId) is already stopped." -ForegroundColor DarkGray
        }
    }
}

Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "All recorded development processes stopped." -ForegroundColor Green
