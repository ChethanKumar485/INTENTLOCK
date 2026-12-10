$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\..\backend"
Write-Host "Starting IntentLock FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
