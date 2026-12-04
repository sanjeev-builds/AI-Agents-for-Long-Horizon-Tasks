<#
.SYNOPSIS
    Starts AAFLHT — Agent World (FastAPI backend + React/Phaser frontend) on Windows.
.DESCRIPTION
    Checks Python, Node.js, port availability (8000, 5173), and local Ollama status
    without modifying system-wide configuration, killing unrelated processes, or
    downloading models automatically.
.PARAMETER Offline
    Starts the application clearly labeled for Offline / Controlled Demonstration mode
    even if local Ollama is not running.
#>
param(
    [switch]$Offline
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  AAFLHT — Agent World (Evidence-Gated Agentic AI Platform)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# 1. Prerequisite checks
foreach ($cmd in @('python', 'node', 'npm')) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Error "Required command '$cmd' not found on PATH. Please install it before running AAFLHT."
        exit 1
    }
}
Write-Host "[OK] Python: $(python --version 2>&1)" -ForegroundColor Green
Write-Host "[OK] Node  : $(node --version 2>&1) | npm $(npm --version 2>&1)" -ForegroundColor Green

# 2. Port conflict check (8000 & 5173)
foreach ($port in @(8000, 5173)) {
    $inUse = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($inUse) {
        Write-Error "Port $port is already in use by PID $($inUse[0].OwningProcess). Stop that process or free port $port and retry."
        exit 1
    }
}
Write-Host "[OK] Ports 8000 (API) and 5173 (Frontend) are available." -ForegroundColor Green

# 3. Truthful Ollama preflight check (does not download models)
try {
    $tags = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3
    $models = @($tags.models | ForEach-Object { $_.name })
    if ($models -contains "qwen2.5:7b") {
        Write-Host "[OK] Local Ollama reachable with qwen2.5:7b available." -ForegroundColor Green
    } else {
        Write-Host "[WARN] Ollama reachable, but 'qwen2.5:7b' is not installed (found: $($models -join ', '))." -ForegroundColor Yellow
        if (-not $Offline) {
            Write-Host "       Run 'ollama pull qwen2.5:7b' for Live mode, or pass -Offline for controlled demos." -ForegroundColor Yellow
        }
    }
} catch {
    if ($Offline) {
        Write-Host "[INFO] Starting in Offline / Controlled Demo mode (Ollama not required)." -ForegroundColor Yellow
    } else {
        Write-Host "[WARN] Local Ollama not reachable at http://127.0.0.1:11434. Live mode will report unavailable; offline demos still work." -ForegroundColor Yellow
    }
}

# 4. Verify frontend dependencies exist
if (-not (Test-Path (Join-Path $Root "frontend\node_modules"))) {
    Write-Host "[INFO] Installing frontend dependencies in frontend/..." -ForegroundColor Cyan
    Push-Location (Join-Path $Root "frontend")
    npm install --no-audit --no-fund
    Pop-Location
}

# 5. Launch FastAPI backend & Vite dev server in dedicated windows
$env:PYTHONPATH = "src;."
Write-Host "`nStarting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath "python" -ArgumentList @("-B", "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", "8000") -WorkingDirectory $Root -PassThru

Write-Host "Starting React/Phaser frontend on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
$frontendProc = Start-Process -FilePath "npm.cmd" -ArgumentList @("run", "dev") -WorkingDirectory (Join-Path $Root "frontend") -PassThru

Write-Host "`n============================================================" -ForegroundColor Green
Write-Host "  AAFLHT — Agent World is running!" -ForegroundColor Green
Write-Host "  Frontend UI : http://127.0.0.1:5173" -ForegroundColor White
Write-Host "  FastAPI Docs: http://127.0.0.1:8000/docs" -ForegroundColor White
Write-Host "  Backend PID : $($backendProc.Id) | Frontend PID: $($frontendProc.Id)" -ForegroundColor Gray
Write-Host "============================================================" -ForegroundColor Green
