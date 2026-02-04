# Start Social Leaf Backend (PowerShell)
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $ScriptDir

if (Test-Path ".\venv\Scripts\uvicorn.exe") {
    Write-Host "Starting Backend with Virtual Environment..." -ForegroundColor Green
    .\venv\Scripts\uvicorn backend.app.main:app --reload --port 8000
} else {
    Write-Host "Error: Virtual environment not found. Please run 'backend-setup' first." -ForegroundColor Red
}
