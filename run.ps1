<#
.SYNOPSIS
    Launch the Inclusive Urban Mobility AI backend (FastAPI) and frontend (Vite) on Windows.
#>
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host "=== Inclusive Urban Mobility AI — Local Launcher ===" -ForegroundColor Cyan

# 1. Verify required tools
foreach ($cmd in @("python", "node", "npm")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Error "Required tool '$cmd' was not found in PATH. Please install it first."
        exit 1
    }
}

# 2. Ensure Python virtual environment & backend packages
$VenvPython = Join-Path $ProjectRoot "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating Python virtual environment in backend\.venv..." -ForegroundColor Yellow
    python -m venv (Join-Path $ProjectRoot "backend\.venv")
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to create Python virtual environment."
        exit 1
    }
    Write-Host "Installing backend Python dependencies..." -ForegroundColor Yellow
    & $VenvPython -m pip install -r (Join-Path $ProjectRoot "backend\requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to install Python dependencies."
        exit 1
    }
}

# 3. Ensure frontend node_modules
$NodeModules = Join-Path $ProjectRoot "frontend\node_modules"
if (-not (Test-Path $NodeModules)) {
    Write-Host "Installing frontend npm dependencies..." -ForegroundColor Yellow
    npm --prefix (Join-Path $ProjectRoot "frontend") install
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to install frontend npm dependencies."
        exit 1
    }
}

# 4. Ensure GIS datasets and simulated multi-route demo network are seeded into SQLite (idempotent)
$RawStops = Join-Path $ProjectRoot "backend\data\raw\bus_stops.geojson"
$DbFile = Join-Path $ProjectRoot "backend\data\mobility.db"
if ((Test-Path $RawStops) -and (-not (Test-Path $DbFile))) {
    Write-Host "Initializing SQLite database and importing verified GIS datasets..." -ForegroundColor Yellow
    & $VenvPython (Join-Path $ProjectRoot "scripts\import_gis_data.py")
    if ($LASTEXITCODE -ne 0) {
        Write-Error "GIS data import failed."
        exit 1
    }
}
$SeedDemo = Join-Path $ProjectRoot "scripts\seed_demo_network.py"
if (Test-Path $SeedDemo) {
    Write-Host "Synchronizing simulated multi-route demo network (idempotent)..." -ForegroundColor Yellow
    & $VenvPython $SeedDemo
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Simulated demo network synchronization failed."
        exit 1
    }
}

# 5. Warn if .env is missing (non-fatal: manual journey planner works without Gemini)
if (-not (Test-Path (Join-Path $ProjectRoot ".env"))) {
    Write-Warning "Local .env file not found. Copy .env.example to .env and add GEMINI_API_KEY to enable Gemini AI."
}

# 5. Start FastAPI backend
Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
$BackendOut = Join-Path $ProjectRoot "backend_server.log"
$BackendErr = Join-Path $ProjectRoot "backend_server.err.log"
$BackendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
    -WorkingDirectory (Join-Path $ProjectRoot "backend") `
    -RedirectStandardOutput $BackendOut `
    -RedirectStandardError $BackendErr `
    -PassThru

# 6. Start Vite frontend
Write-Host "Starting React/Vite frontend on http://127.0.0.1:5173 ..." -ForegroundColor Green
$FrontendOut = Join-Path $ProjectRoot "frontend_server.log"
$FrontendErr = Join-Path $ProjectRoot "frontend_server.err.log"
$FrontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory (Join-Path $ProjectRoot "frontend") `
    -RedirectStandardOutput $FrontendOut `
    -RedirectStandardError $FrontendErr `
    -PassThru

# Save PIDs for stop.ps1
$PidData = @{
    backend_pid  = $BackendProc.Id
    frontend_pid = $FrontendProc.Id
    started_at   = (Get-Date).ToString("o")
} | ConvertTo-Json
Set-Content -Path (Join-Path $ProjectRoot ".run_pids.json") -Value $PidData -Encoding UTF8

Start-Sleep -Seconds 3

if ($BackendProc.HasExited) {
    Write-Error "Backend failed to start! Check backend_server.err.log:"
    Get-Content $BackendErr -Tail 30
    exit 1
}
if ($FrontendProc.HasExited) {
    Write-Error "Frontend failed to start! Check frontend_server.err.log:"
    Get-Content $FrontendErr -Tail 30
    exit 1
}

Write-Host ""
Write-Host "Application started successfully!" -ForegroundColor Green
Write-Host "  Frontend UI : http://127.0.0.1:5173" -ForegroundColor Cyan
Write-Host "  Backend API : http://127.0.0.1:8000/api/health" -ForegroundColor Cyan
Write-Host "  Swagger Docs: http://127.0.0.1:8000/docs" -ForegroundColor Cyan
Write-Host ""
Write-Host "Run .\stop.ps1 to stop both servers cleanly." -ForegroundColor Yellow
